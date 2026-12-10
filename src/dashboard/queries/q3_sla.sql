SELECT
    order_month,
    channel_code,
    channel_name,
    shipping_carrier,
    total_orders,
    ship_sla_eligible_orders,
    ship_sla_breached_orders,
    sla_breach_rate,
    delivery_sla_eligible_orders,
    delivery_sla_breached_orders,
    delivery_sla_breach_rate,
    avg_hours_to_ship
FROM `ecom_marts.mart_sla`
ORDER BY order_month, channel_code, shipping_carrier
