SELECT
    order_month,
    channel_code,
    channel_name,
    shop_name,
    total_orders,
    buyer_total_amount,
    gmv,
    product_seller_discount,
    voucher_or_ship_seller_discount,
    total_seller_discount,
    product_platform_discount,
    voucher_or_ship_platform_discount,
    total_platform_discount,
    total_discount,
    seller_funding_share,
    platform_funding_share
FROM `ecom_marts.mart_discount_funding`
ORDER BY order_month, channel_code, shop_name
