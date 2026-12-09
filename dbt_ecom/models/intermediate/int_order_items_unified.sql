/*
  Model: int_order_items_unified
  Grain (R5): 1 row = 1 order item across Shopee and TikTok (order_item_sk).
  Purpose:
    - Union item-level columns from stg_shopee_orders and stg_tiktok_orders.
    - Keep item-level money columns strictly at item grain (no order-level duplication here).
*/

with shopee_items as (

    select
        order_item_sk,
        order_sk,
        'shopee' as channel_code,
        shop_id,
        shop_name,
        create_time as order_created_at,
        coalesce(update_time, synced_at, create_time) as order_updated_at,
        coalesce(item_id, item_sku) as product_id,
        item_name as product_name,
        coalesce(model_id, model_sku, item_sku) as sku_id,
        item_sku,
        model_name as sku_name,
        quantity,
        returned_quantity,
        original_price as item_original_price,
        coalesce(model_discounted_price, original_price) as item_sale_price,
        cast(null as numeric) as item_seller_discount,
        cast(null as numeric) as item_platform_discount,
        cancel_reason as item_cancel_reason
    from {{ ref('stg_shopee_orders') }}

),

tiktok_items as (

    select
        order_item_sk,
        order_sk,
        'tiktok' as channel_code,
        shop_name as shop_id,
        shop_name,
        created_time as order_created_at,
        updated_time as order_updated_at,
        product_id,
        product_name,
        sku_id,
        coalesce(seller_sku, sku_id) as item_sku,
        sku_name,
        quantity,
        cast(null as int64) as returned_quantity,
        item_original_price,
        item_sale_price,
        item_seller_disc as item_seller_discount,
        item_platform_disc as item_platform_discount,
        item_cancel_reason
    from {{ ref('stg_tiktok_orders') }}

)

select * from shopee_items
union all
select * from tiktok_items
