/*
  Model: dim_shop
  Grain (R5): 1 row = 1 unique shop per channel (shop_sk).
*/

select
    to_hex(sha256(concat(channel_code, '|', coalesce(shop_id, shop_name)))) as shop_sk,
    channel_code,
    coalesce(shop_id, shop_name) as shop_id,
    any_value(shop_name) as shop_name
from {{ ref('int_orders_unified') }}
group by 1, 2, 3
