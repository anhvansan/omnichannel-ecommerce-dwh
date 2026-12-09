/*
  Model: mart_discount_funding (Q2)
  Grain (R5): 1 row = 1 order_month x channel_code x shop_name.
  Purpose:
    - Compare Seller-funded discounts (product + voucher/shipping) vs
      Platform-funded discounts across Shopee and TikTok Shop.
*/

select
    date_trunc(f.order_created_date, month) as order_month,
    f.channel_code,
    c.channel_name,
    coalesce(s.shop_name, f.shop_name) as shop_name,

    count(*) as total_orders,
    sum(f.buyer_total_amount) as buyer_total_amount,
    sum(f.gmv) as gmv,

    sum(f.product_seller_discount) as product_seller_discount,
    sum(f.voucher_or_ship_seller_discount) as voucher_or_ship_seller_discount,
    sum(f.total_seller_discount) as total_seller_discount,

    sum(f.product_platform_discount) as product_platform_discount,
    sum(f.voucher_or_ship_platform_discount) as voucher_or_ship_platform_discount,
    sum(f.total_platform_discount) as total_platform_discount,

    sum(f.total_seller_discount + f.total_platform_discount) as total_discount,

    safe_divide(
        sum(f.total_seller_discount),
        sum(f.total_seller_discount + f.total_platform_discount)
    ) as seller_funding_share,
    safe_divide(
        sum(f.total_platform_discount),
        sum(f.total_seller_discount + f.total_platform_discount)
    ) as platform_funding_share

from {{ ref('fct_orders') }} as f
inner join {{ ref('dim_channel') }} as c
    on f.channel_code = c.channel_code
inner join {{ ref('dim_shop') }} as s
    on f.shop_sk = s.shop_sk
group by 1, 2, 3, 4
