SELECT
    order_month,
    channel_code,
    channel_name,
    shop_name,
    has_platform_fee_data,
    total_orders,
    non_cancelled_orders,
    buyer_total_amount,
    buyer_total_amount_non_cancelled,
    gmv_non_cancelled,
    net_merchandise_value_non_cancelled,
    commission_fee,
    service_fee,
    transaction_fee,
    total_platform_fees,
    net_payout_amount,
    take_rate
FROM `ecom_marts.mart_fee_breakdown`
ORDER BY order_month, channel_code, shop_name
