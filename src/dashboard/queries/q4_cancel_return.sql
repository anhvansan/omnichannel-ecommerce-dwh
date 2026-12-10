SELECT
    order_month,
    channel_code,
    channel_name,
    shop_name,
    unified_order_status,
    cancel_reason_clean,
    cancel_by_clean,
    order_count,
    cancelled_orders,
    returning_orders,
    cancel_or_return_orders,
    gmv,
    buyer_total_amount,
    gmv_lost
FROM `ecom_marts.mart_cancel_return`
ORDER BY order_month, channel_code, shop_name
