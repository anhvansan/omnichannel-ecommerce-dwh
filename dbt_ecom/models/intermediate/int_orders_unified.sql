/*
  Model: int_orders_unified
  Grain (R5): 1 row = 1 unique order across Shopee and TikTok (order_sk).
  Entity Resolution & Anti-Fan-Out Rules (ADR-002):
    - Resolves the 2 remaining Shopee collisions & 3 remaining TikTok collisions using ROW_NUMBER().
    - Order-level money columns are taken ONCE from the representative order row (never summed).
    - Item-level quantities/amounts are aggregated via SUM()/COUNT() per order_sk.
    - TikTok platform fee & net_payout_amount columns remain NULL (R1: never coerce NULL to 0).
*/

with shopee_item_agg as (

    select
        order_sk,
        count(*) as item_line_count,
        sum(quantity) as total_quantity,
        sum(coalesce(returned_quantity, 0)) as total_returned_quantity,
        sum(original_price * quantity) as items_original_amount
    from {{ ref('stg_shopee_orders') }}
    group by order_sk

),

shopee_rep as (

    select *
    from {{ ref('stg_shopee_orders') }}
    qualify row_number() over (
        partition by order_sk
        order by
            case when is_primary_row then 0 else 1 end,
            synced_at desc,
            pk_id asc
    ) = 1

),

shopee_orders as (

    select
        r.order_sk,
        'shopee' as channel_code,
        r.shop_id,
        r.shop_name,
        r.order_sn as raw_order_id,
        r.order_status as raw_order_status,
        r.currency,
        r.payment_method,
        coalesce(r.shipping_carrier, 'UNKNOWN') as shipping_carrier,
        coalesce(r.cancel_reason, r.buyer_cancel_reason) as cancel_reason,
        r.cancel_by,

        -- Item aggregates
        a.item_line_count,
        a.total_quantity,
        a.total_returned_quantity,
        a.items_original_amount,

        -- Order-level money metrics (NUMERIC — taken ONCE)
        r.total_order_value as gmv,
        r.buyer_total_amount,
        r.buyer_total_amount as net_merchandise_value,
        r.commission_fee,
        r.service_fee,
        r.transaction_fee,
        (r.commission_fee + r.service_fee + r.transaction_fee) as total_platform_fees,
        r.escrow_amount as net_payout_amount,
        r.seller_discount as product_seller_discount,
        r.voucher_from_seller as voucher_or_ship_seller_discount,
        (r.seller_discount + r.voucher_from_seller) as total_seller_discount,
        r.shopee_discount as product_platform_discount,
        r.voucher_from_shopee as voucher_or_ship_platform_discount,
        (r.shopee_discount + r.voucher_from_shopee) as total_platform_discount,
        r.actual_shipping_fee as shipping_fee,

        -- Timestamps & SLA
        r.create_time as order_created_at,
        date(r.create_time) as order_created_date,
        coalesce(r.update_time, r.synced_at, r.create_time) as order_updated_at,
        r.pay_time as paid_at,
        r.shipped_time as shipped_at,
        r.completed_time as delivered_at,
        r.completed_time as completed_at,
        r.cancel_time as cancelled_at,
        r.ship_by_date as ship_sla_due_at,
        cast(null as timestamp) as delivery_sla_due_at,
        case
            when r.order_status = 'CANCELLED'
                or r.shipped_time is null
                or r.ship_by_date is null
                then null
            else r.shipped_time > r.ship_by_date
        end as is_ship_sla_breached,
        cast(null as bool) as is_delivery_sla_breached

    from shopee_rep as r
    inner join shopee_item_agg as a
        on r.order_sk = a.order_sk

),

tiktok_item_agg as (

    select
        order_sk,
        count(*) as item_line_count,
        sum(quantity) as total_quantity,
        cast(0 as int64) as total_returned_quantity,
        sum(item_original_price * quantity) as items_original_amount,
        max(item_cancel_reason) as any_item_cancel_reason
    from {{ ref('stg_tiktok_orders') }}
    group by order_sk

),

tiktok_rep as (

    select *
    from {{ ref('stg_tiktok_orders') }}
    qualify row_number() over (
        partition by order_sk
        order by
            row_idx asc,
            updated_time desc,
            pk_id asc
    ) = 1

),

tiktok_orders as (

    select
        r.order_sk,
        'tiktok' as channel_code,
        r.shop_name as shop_id,
        r.shop_name,
        r.order_id as raw_order_id,
        r.order_status as raw_order_status,
        r.currency,
        r.payment_method,
        coalesce(r.shipping_provider, 'UNKNOWN') as shipping_carrier,
        a.any_item_cancel_reason as cancel_reason,
        cast(null as string) as cancel_by,

        -- Item aggregates
        a.item_line_count,
        a.total_quantity,
        a.total_returned_quantity,
        a.items_original_amount,

        -- Order-level money metrics (TikTok fees MUST remain NULL per R1)
        r.order_original_price as gmv,
        r.total_amount as buyer_total_amount,
        r.sub_total as net_merchandise_value,
        cast(null as numeric) as commission_fee,
        cast(null as numeric) as service_fee,
        cast(null as numeric) as transaction_fee,
        cast(null as numeric) as total_platform_fees,
        cast(null as numeric) as net_payout_amount,
        r.seller_discount as product_seller_discount,
        r.shipping_seller_discount as voucher_or_ship_seller_discount,
        (r.seller_discount + r.shipping_seller_discount) as total_seller_discount,
        r.platform_discount as product_platform_discount,
        r.shipping_platform_discount as voucher_or_ship_platform_discount,
        (r.platform_discount + r.shipping_platform_discount) as total_platform_discount,
        r.shipping_fee,

        -- Timestamps & SLA
        r.created_time as order_created_at,
        date(r.created_time) as order_created_date,
        r.updated_time as order_updated_at,
        r.paid_time as paid_at,
        coalesce(r.rts_time, r.shipped_time) as shipped_at,
        r.delivered_time as delivered_at,
        r.completed_time as completed_at,
        r.cancelled_time as cancelled_at,
        coalesce(r.rts_sla_time, r.tts_sla_time) as ship_sla_due_at,
        r.delivery_sla_time as delivery_sla_due_at,
        case
            when r.order_status = 'CANCELLED'
                or coalesce(r.rts_time, r.shipped_time) is null
                or coalesce(r.rts_sla_time, r.tts_sla_time) is null
                then null
            else coalesce(r.rts_time, r.shipped_time)
                > coalesce(r.rts_sla_time, r.tts_sla_time)
        end as is_ship_sla_breached,
        case
            when r.order_status = 'CANCELLED'
                or r.delivered_time is null
                or r.delivery_sla_time is null
                then null
            else r.delivered_time > r.delivery_sla_time
        end as is_delivery_sla_breached

    from tiktok_rep as r
    inner join tiktok_item_agg as a
        on r.order_sk = a.order_sk

),

unioned as (

    select * from shopee_orders
    union all
    select * from tiktok_orders

)

select
    u.*,
    sm.unified_order_status
from unioned as u
left join {{ ref('status_mapping') }} as sm
    on u.channel_code = sm.channel_code
    and u.raw_order_status = sm.raw_order_status
