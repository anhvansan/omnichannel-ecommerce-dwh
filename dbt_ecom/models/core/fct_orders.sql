/*
  Model: fct_orders
  Grain (R5): 1 row = 1 unique order across Shopee and TikTok (order_sk).
  Anti-Fan-Out Rule (ADR-002 / ADR-003):
    - Contains order-level money metrics (taken ONCE per order) and order-level
      aggregates of item quantities/amounts.
    - All revenue, fee, discount, SLA, and cancel/return metrics MUST be computed here.
  Incremental Strategy (ADR-005):
    - Uses merge on immutable order_sk, filtering on order_updated_at with a 3-day
      lookback window (TIMESTAMP_SUB) to handle out-of-order arrivals safely.
    - Intentionally omits incremental_predicates on order_created_date so MERGE
      can update older partitions (e.g., Q4/2025 orders updated in 2026).
*/

{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='order_sk',
        partition_by={'field': 'order_created_date', 'data_type': 'date'},
        cluster_by=['channel_code', 'unified_order_status']
    )
}}

select
    order_sk,
    channel_code,
    to_hex(sha256(concat(channel_code, '|', coalesce(shop_id, shop_name)))) as shop_sk,
    to_hex(sha256(concat(channel_code, '|', shipping_carrier))) as carrier_sk,
    order_created_date,
    shop_id,
    shop_name,
    raw_order_id,
    raw_order_status,
    unified_order_status,
    currency,
    payment_method,
    shipping_carrier,
    cancel_reason,
    cancel_by,

    -- Item-level aggregates at order grain
    item_line_count,
    total_quantity,
    total_returned_quantity,
    items_original_amount,

    -- Order-level money metrics (NUMERIC)
    gmv,
    buyer_total_amount,
    net_merchandise_value,
    commission_fee,
    service_fee,
    transaction_fee,
    total_platform_fees,
    net_payout_amount,
    product_seller_discount,
    voucher_or_ship_seller_discount,
    total_seller_discount,
    product_platform_discount,
    voucher_or_ship_platform_discount,
    total_platform_discount,
    shipping_fee,

    -- Timestamps & SLA
    order_created_at,
    order_updated_at,
    paid_at,
    shipped_at,
    delivered_at,
    completed_at,
    cancelled_at,
    ship_sla_due_at,
    delivery_sla_due_at,
    is_ship_sla_breached,
    is_delivery_sla_breached
from {{ ref('int_orders_unified') }}

{% if is_incremental() %}
where order_updated_at >= timestamp_sub(
    (select coalesce(max(order_updated_at), timestamp('1970-01-01')) from {{ this }}),
    interval 3 day
)
{% endif %}
