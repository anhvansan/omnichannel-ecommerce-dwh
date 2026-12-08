/*
  Model: stg_tiktok_orders
  Grain (R5): 1 row = 1 order item in the latest update batch of an order (order_sk + updated_time).
  Dedup & Sampling Strategy (ADR-002):
    - Does NOT filter `row_idx = 1` (avoids dropping ~6,206 sampled orders missing row_idx = 1).
    - Uses QUALIFY DENSE_RANK() OVER (PARTITION BY order_sk ORDER BY updated_time DESC) = 1
      to keep all items of the latest updated_time snapshot.
    - Safely parses nvarchar timestamp columns (`shipped_time`, `completed_time`, `auto_cancel_time`).
  NOTE FOR CORE LAYER (fct_orders):
    - Per ADR-002, 3 real hash collisions remain on TikTok order_sk (0.0035%).
    - When aggregating to order grain in fct_orders, Core MUST apply:
      ROW_NUMBER() OVER (
        PARTITION BY order_sk
        ORDER BY row_idx ASC, updated_time DESC, pk_id ASC
      ) = 1
      to guarantee strictly 1 row per order_sk without filtering `row_idx = 1`.
*/

with source_data as (

    select *
    from {{ source('ecom_raw', 'raw_tiktok_orders') }}

),

standardized as (

    select
        -- Surrogate & Natural Keys
        {{ generate_order_sk('tiktok', 'user_id', 'created_time', 'total_amount') }} as order_sk,
        cast(pkId as string) as pk_id,
        cast(user_id as string) as user_id,
        cast(order_id as string) as order_id,
        cast(package_id as string) as package_id,
        cast(tracking_number as string) as tracking_number,
        cast(row_idx as int64) as row_idx,

        -- Status & Type
        cast(order_status as string) as order_status,
        cast(order_type as string) as order_type,
        cast(package_status as string) as package_status,
        cast(item_status as string) as item_status,

        -- Timestamps (safe cast including nvarchar timestamps)
        {{ safe_parse_ts('createdAt') }} as created_at,
        {{ safe_parse_ts('updatedAt') }} as updated_at,
        {{ safe_parse_ts('created_time') }} as created_time,
        {{ safe_parse_ts('paid_time') }} as paid_time,
        {{ safe_parse_ts('rts_time') }} as rts_time,
        {{ safe_parse_ts('shipped_time') }} as shipped_time,
        {{ safe_parse_ts('delivered_time') }} as delivered_time,
        {{ safe_parse_ts('completed_time') }} as completed_time,
        {{ safe_parse_ts('cancelled_time') }} as cancelled_time,
        {{ safe_parse_ts('updated_time') }} as updated_time,
        {{ safe_parse_ts('rts_sla_time') }} as rts_sla_time,
        {{ safe_parse_ts('tts_sla_time') }} as tts_sla_time,
        {{ safe_parse_ts('delivery_sla_time') }} as delivery_sla_time,
        {{ safe_parse_ts('cancel_sla_time') }} as cancel_sla_time,
        {{ safe_parse_ts('auto_cancel_time') }} as auto_cancel_time,

        -- Fulfillment, Carrier & Payment
        cast(shop_name as string) as shop_name,
        cast(currency as string) as currency,
        cast(payment_method as string) as payment_method,
        cast(is_cod as string) as is_cod,
        cast(fulfillment_type as string) as fulfillment_type,
        cast(delivery_type as string) as delivery_type,
        cast(delivery_option as string) as delivery_option,
        cast(shipping_provider as string) as shipping_provider,
        cast(warehouse_id as string) as warehouse_id,

        -- Buyer & Recipient Attributes (masked)
        cast(buyer_uid as string) as buyer_uid,
        cast(buyer_name as string) as buyer_name,
        cast(buyer_message as string) as buyer_message,
        cast(recipient_name as string) as recipient_name,
        cast(recipient_phone as string) as recipient_phone,
        cast(full_address as string) as full_address,
        cast(postal_code as string) as postal_code,
        cast(region_state as string) as region_state,
        cast(city_town as string) as city_town,
        cast(district as string) as district,

        -- Item Attributes
        cast(product_id as string) as product_id,
        cast(product_name as string) as product_name,
        cast(sku_id as string) as sku_id,
        cast(sku_name as string) as sku_name,
        cast(seller_sku as string) as seller_sku,
        cast(sku_image as string) as sku_image,
        cast(quantity as int64) as quantity,
        cast(item_cancel_reason as string) as item_cancel_reason,

        -- Item-level Money Columns (NUMERIC — ADR-002)
        cast(item_sale_price as numeric) as item_sale_price,
        cast(item_original_price as numeric) as item_original_price,
        cast(item_platform_disc as numeric) as item_platform_disc,
        cast(item_seller_disc as numeric) as item_seller_disc,

        -- Order-level Money Columns (NUMERIC — DO NOT SUM across item rows!)
        cast(total_amount as numeric) as total_amount,
        cast(sub_total as numeric) as sub_total,
        cast(order_original_price as numeric) as order_original_price,
        cast(shipping_fee as numeric) as shipping_fee,
        cast(original_shipping_fee as numeric) as original_shipping_fee,
        cast(tax_amount as numeric) as tax_amount,
        cast(product_tax as numeric) as product_tax,
        cast(shipping_tax as numeric) as shipping_tax,
        cast(small_order_fee as numeric) as small_order_fee,
        cast(retail_delivery_fee as numeric) as retail_delivery_fee,
        cast(insurance_fee as numeric) as insurance_fee,
        cast(seller_discount as numeric) as seller_discount,
        cast(platform_discount as numeric) as platform_discount,
        cast(shipping_seller_discount as numeric) as shipping_seller_discount,
        cast(shipping_platform_discount as numeric) as shipping_platform_discount

    from source_data

),

deduped as (

    select
        *,
        to_hex(
            sha256(
                concat(
                    order_sk, '|',
                    cast(
                        row_number() over (
                            partition by order_sk
                            order by row_idx asc, pk_id asc, sku_id asc
                        ) as string
                    )
                )
            )
        ) as order_item_sk
    from standardized
    qualify dense_rank() over (
        partition by order_sk
        order by updated_time desc
    ) = 1

)

select * from deduped
