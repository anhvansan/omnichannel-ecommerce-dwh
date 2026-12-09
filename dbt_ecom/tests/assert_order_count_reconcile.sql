{{ config(severity='error') }}

/*
  Singular Test: assert_order_count_reconcile (Q5 / SLO)
  Goal: Verify 100% order count match between staging (distinct order_sk)
        and Core fct_orders per channel (diff MUST equal 0).
*/

with staging_counts as (

    select
        'shopee' as channel_code,
        count(distinct order_sk) as stg_orders
    from {{ ref('stg_shopee_orders') }}

    union all

    select
        'tiktok' as channel_code,
        count(distinct order_sk) as stg_orders
    from {{ ref('stg_tiktok_orders') }}

),

core_counts as (

    select
        channel_code,
        count(*) as core_orders
    from {{ ref('fct_orders') }}
    group by channel_code

)

select
    s.channel_code,
    s.stg_orders,
    coalesce(c.core_orders, 0) as core_orders,
    s.stg_orders - coalesce(c.core_orders, 0) as order_diff
from staging_counts as s
left join core_counts as c
    on s.channel_code = c.channel_code
where s.stg_orders != coalesce(c.core_orders, 0)
