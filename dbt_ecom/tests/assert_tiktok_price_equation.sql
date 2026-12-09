{{ config(severity='error') }}

/*
  Singular Test: assert_tiktok_price_equation (Q5 / Hard Financial Integrity)
  Goal: Verify 100% of TikTok orders satisfy the order-level financial equation (within 1 VND):
    order_original_price (gmv) - seller_discount - platform_discount + shipping_fee = total_amount
  Note: 98.79% (84,225/85,259) also satisfy gmv - seller_discount - platform_discount = sub_total;
        the remaining 1.21% apply platform vouchers/coins after sub_total, so total_amount is 100% exact.
*/

select
    order_sk,
    raw_order_id,
    unified_order_status,
    gmv,
    product_seller_discount,
    product_platform_discount,
    shipping_fee,
    net_merchandise_value as sub_total,
    buyer_total_amount as total_amount,
    (gmv - product_seller_discount - product_platform_discount + shipping_fee - buyer_total_amount)
        as total_amount_diff
from {{ ref('fct_orders') }}
where channel_code = 'tiktok'
    and abs(
        gmv - product_seller_discount - product_platform_discount + shipping_fee - buyer_total_amount
    ) > 1
