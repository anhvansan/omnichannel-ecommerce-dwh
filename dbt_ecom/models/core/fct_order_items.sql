/*
  Model: fct_order_items
  Grain (R5): 1 row = 1 order item across Shopee and TikTok (order_item_sk).
  Anti-Fan-Out Rule (ADR-002 / ADR-003):
    - Contains item-level SKU attributes, quantities, and item-level money metrics only.
    - Links to fct_orders via foreign key order_sk.
    - NEVER aggregate order-level money columns directly from this table.
  Incremental Strategy (ADR-005):
    - Uses merge on immutable order_item_sk, filtering on order_updated_at with a 3-day
      lookback window (TIMESTAMP_SUB) to handle out-of-order arrivals safely.
    - Intentionally omits incremental_predicates on order_created_date so MERGE
      can update older partitions (e.g., Q4/2025 orders updated in 2026).
*/

{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='order_item_sk',
        partition_by={'field': 'order_created_date', 'data_type': 'date'},
        cluster_by=['channel_code', 'product_sk']
    )
}}

select
    order_item_sk,
    order_sk,
    channel_code,
    to_hex(sha256(concat(channel_code, '|', coalesce(shop_id, shop_name)))) as shop_sk,
    to_hex(
        sha256(
            concat(
                channel_code, '|',
                coalesce(product_id, 'UNKNOWN'), '|',
                coalesce(sku_id, 'UNKNOWN')
            )
        )
    ) as product_sk,
    date(order_created_at) as order_created_date,
    shop_id,
    shop_name,
    product_id,
    product_name,
    sku_id,
    item_sku,
    sku_name,
    quantity,
    returned_quantity,
    item_original_price,
    item_sale_price,
    item_seller_discount,
    item_platform_discount,
    item_cancel_reason,
    order_created_at,
    order_updated_at
from {{ ref('int_order_items_unified') }}

{% if is_incremental() %}
where order_updated_at >= timestamp_sub(
    (select coalesce(max(order_updated_at), timestamp('1970-01-01')) from {{ this }}),
    interval 3 day
)
{% endif %}
