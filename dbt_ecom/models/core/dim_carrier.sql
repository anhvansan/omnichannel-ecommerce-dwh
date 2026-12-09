/*
  Model: dim_carrier
  Grain (R5): 1 row = 1 shipping carrier per channel (carrier_sk).
*/

select
    to_hex(sha256(concat(channel_code, '|', shipping_carrier))) as carrier_sk,
    channel_code,
    shipping_carrier
from {{ ref('int_orders_unified') }}
group by 1, 2, 3
