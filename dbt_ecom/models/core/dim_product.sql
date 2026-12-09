/*
  Model: dim_product
  Grain (R5): 1 row = 1 unique product SKU per channel (product_sk).
*/

select
    to_hex(
        sha256(
            concat(
                channel_code, '|',
                coalesce(product_id, 'UNKNOWN'), '|',
                coalesce(sku_id, 'UNKNOWN')
            )
        )
    ) as product_sk,
    channel_code,
    coalesce(product_id, 'UNKNOWN') as product_id,
    coalesce(sku_id, 'UNKNOWN') as sku_id,
    any_value(product_name) as product_name,
    any_value(item_sku) as item_sku,
    any_value(sku_name) as sku_name
from {{ ref('int_order_items_unified') }}
group by 1, 2, 3, 4
