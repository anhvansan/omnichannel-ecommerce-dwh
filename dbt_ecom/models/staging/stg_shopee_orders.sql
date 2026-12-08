/*
  Model: stg_shopee_orders
  Grain (R5): 1 row = 1 order item in the latest sync batch of an order (order_sk + synced_at).
  Dedup Strategy (ADR-002):
    - Uses QUALIFY DENSE_RANK() OVER (PARTITION BY order_sk ORDER BY synced_at DESC) = 1
      to preserve ALL line items from the latest sync batch (avoiding ROW_NUMBER() dropping items).
  NOTE FOR CORE LAYER (fct_orders):
    - Per ADR-002, 2 real hash collisions remain on Shopee order_sk (0.010%).
    - When aggregating to order grain in fct_orders, Core MUST apply:
      ROW_NUMBER() OVER (
        PARTITION BY order_sk
        ORDER BY CASE WHEN is_primary_row THEN 0 ELSE 1 END, synced_at DESC, pk_id ASC
      ) = 1
      to guarantee strictly 1 row per order_sk.
*/

with source_data as (

    select *
    from {{ source('ecom_raw', 'raw_shopee_orders') }}

),

standardized as (

    select
        -- Surrogate & Natural Keys
        {{ generate_order_sk('shopee', 'user_id', 'create_time', 'buyer_total_amount') }} as order_sk,
        cast(pkId as string) as pk_id,
        cast(user_id as string) as user_id,
        cast(shop_id as string) as shop_id,
        cast(order_sn as string) as order_sn,
        cast(connection_id as string) as connection_id,
        cast(package_number as string) as package_number,
        cast(booking_sn as string) as booking_sn,

        -- Status & Flags
        cast(order_status as string) as order_status,
        cast(order_status_raw as string) as order_status_raw,
        cast(fulfillment_flag as string) as fulfillment_flag,
        (cast(is_primary_row as string) = '1') as is_primary_row,

        -- Timestamps (safe cast)
        {{ safe_parse_ts('create_time') }} as create_time,
        {{ safe_parse_ts('pay_time') }} as pay_time,
        {{ safe_parse_ts('shipped_time') }} as shipped_time,
        {{ safe_parse_ts('completed_time') }} as completed_time,
        {{ safe_parse_ts('cancel_time') }} as cancel_time,
        {{ safe_parse_ts('update_time') }} as update_time,
        {{ safe_parse_ts('ship_by_date') }} as ship_by_date,
        {{ safe_parse_ts('synced_at') }} as synced_at,
        cast(estimated_shipping_date as string) as estimated_shipping_date,

        -- Cancellation & Shipping Metadata
        cast(cancel_reason as string) as cancel_reason,
        cast(buyer_cancel_reason as string) as buyer_cancel_reason,
        cast(cancel_by as string) as cancel_by,
        cast(shipping_carrier as string) as shipping_carrier,
        cast(shipping_method as string) as shipping_method,
        cast(payment_method as string) as payment_method,
        cast(cod as string) as cod,

        -- Shop & Buyer / Recipient Attributes (masked)
        cast(shop_name as string) as shop_name,
        cast(region as string) as region,
        cast(currency as string) as currency,
        cast(buyer_user_id as string) as buyer_user_id,
        cast(buyer_username as string) as buyer_username,
        cast(buyer_remark as string) as buyer_remark,
        cast(recipient_name as string) as recipient_name,
        cast(phone as string) as phone,
        cast(full_address as string) as full_address,
        cast(state as string) as state,
        cast(city as string) as city,
        cast(district as string) as district,
        cast(recipient_town as string) as recipient_town,
        cast(country as string) as country,
        cast(zipcode as string) as zipcode,

        -- Item Attributes
        cast(item_id as string) as item_id,
        cast(item_name as string) as item_name,
        cast(item_sku as string) as item_sku,
        cast(model_id as string) as model_id,
        cast(model_name as string) as model_name,
        cast(model_sku as string) as model_sku,
        cast(quantity as int64) as quantity,
        cast(active_qty as int64) as active_qty,
        cast(cancel_requested_qty as int64) as cancel_requested_qty,
        cast(cancelled_qty as int64) as cancelled_qty,
        cast(return_requested_qty as int64) as return_requested_qty,
        cast(returned_quantity as int64) as returned_quantity,
        cast(item_weight as numeric) as item_weight,
        cast(total_weight as numeric) as total_weight,

        -- Item-level Money Columns (NUMERIC — ADR-002)
        cast(original_price as numeric) as original_price,
        cast(model_discounted_price as numeric) as model_discounted_price,

        -- Order-level Money Columns (NUMERIC — DO NOT SUM across item rows!)
        cast(total_order_value as numeric) as total_order_value,
        cast(buyer_total_amount as numeric) as buyer_total_amount,
        cast(seller_discount as numeric) as seller_discount,
        cast(shopee_discount as numeric) as shopee_discount,
        cast(voucher_from_seller as numeric) as voucher_from_seller,
        cast(voucher_from_shopee as numeric) as voucher_from_shopee,
        cast(commission_fee as numeric) as commission_fee,
        cast(service_fee as numeric) as service_fee,
        cast(transaction_fee as numeric) as transaction_fee,
        cast(escrow_amount as numeric) as escrow_amount,
        cast(actual_shipping_fee as numeric) as actual_shipping_fee,
        cast(estimated_shipping_fee as numeric) as estimated_shipping_fee,
        cast(return_shipping_fee as numeric) as return_shipping_fee,

        -- Extra Promo / Metadata
        cast(note as string) as note,
        cast(product_location_id as string) as product_location_id,
        cast(promotion_type as string) as promotion_type,
        cast(promotion_id as string) as promotion_id,
        cast(wholesale as string) as wholesale,
        cast(add_on_deal as string) as add_on_deal,
        cast(main_item as string) as main_item,
        cast(add_on_deal_id as string) as add_on_deal_id,
        cast(can_full_cancel_order as string) as can_full_cancel_order,
        cast(can_partial_cancel_order as string) as can_partial_cancel_order,
        cast(buyer_preference_for_partial_cancellation as int64)
            as buyer_preference_for_partial_cancellation,
        cast(advance_package as string) as advance_package,
        cast(raw_payload as string) as raw_payload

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
                            order by pk_id asc, item_sku asc, model_sku asc
                        ) as string
                    )
                )
            )
        ) as order_item_sk
    from standardized
    qualify dense_rank() over (
        partition by order_sk
        order by synced_at desc
    ) = 1

)

select * from deduped
