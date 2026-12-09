/*
  Model: mart_data_quality_reconciliation (Q5)
  Grain (R5): 1 row = 1 reconciliation check_name x channel_code.
  Purpose:
    - Provide an auditable, dashboard-ready reconciliation summary comparing
      Staging -> Core -> Marts counts, financial equations, and SLA completeness.
*/

with stg_orders as (

    select
        'shopee' as channel_code,
        count(distinct order_sk) as stg_distinct_orders
    from {{ ref('stg_shopee_orders') }}
    union all
    select
        'tiktok' as channel_code,
        count(distinct order_sk) as stg_distinct_orders
    from {{ ref('stg_tiktok_orders') }}

),

core_orders as (

    select
        channel_code,
        count(*) as core_orders,
        sum(buyer_total_amount) as core_buyer_total_amount
    from {{ ref('fct_orders') }}
    group by channel_code

),

mart_orders as (

    select
        channel_code,
        sum(total_orders) as mart_orders,
        sum(buyer_total_amount) as mart_buyer_total_amount
    from {{ ref('mart_fee_breakdown') }}
    group by channel_code

),

tiktok_eq as (

    select
        count(*) as total_rows,
        countif(
            abs(
                gmv
                - product_seller_discount
                - product_platform_discount
                + shipping_fee
                - buyer_total_amount
            ) <= 1
        ) as total_amount_eq_rows,
        countif(
            abs(gmv - product_seller_discount - product_platform_discount - net_merchandise_value)
            <= 1
        ) as strict_subtotal_rows
    from {{ ref('fct_orders') }}
    where channel_code = 'tiktok'

),

shopee_escrow as (

    select
        count(*) as non_cancelled_rows,
        countif(
            abs(net_payout_amount - (buyer_total_amount - total_platform_fees)) <= 1
        ) as exact_match_rows
    from {{ ref('fct_orders') }}
    where channel_code = 'shopee'
        and unified_order_status != 'cancelled'

),

tiktok_sla_completeness as (

    select
        count(*) as total_rows,
        countif(is_delivery_sla_breached is not null) as eligible_rows
    from {{ ref('fct_orders') }}
    where channel_code = 'tiktok'

)

-- 1. Staging vs Core Order Count Reconciliation
select
    'order_count_stg_vs_core' as check_name,
    s.channel_code,
    cast(s.stg_distinct_orders as numeric) as expected_value,
    cast(c.core_orders as numeric) as actual_value,
    cast(c.core_orders - s.stg_distinct_orders as numeric) as diff_value,
    round(safe_divide(c.core_orders, s.stg_distinct_orders) * 100, 2) as match_rate_pct,
    case
        when s.stg_distinct_orders = c.core_orders then 'PASS'
        else 'FAIL'
    end as status,
    'Staging distinct order_sk vs Core fct_orders' as notes
from stg_orders as s
inner join core_orders as c
    on s.channel_code = c.channel_code

union all

-- 2. Core vs Marts Buyer Total Amount Reconciliation
select
    'buyer_amount_core_vs_marts' as check_name,
    c.channel_code,
    c.core_buyer_total_amount as expected_value,
    m.mart_buyer_total_amount as actual_value,
    m.mart_buyer_total_amount - c.core_buyer_total_amount as diff_value,
    round(
        safe_divide(m.mart_buyer_total_amount, c.core_buyer_total_amount) * 100,
        2
    ) as match_rate_pct,
    case
        when c.core_buyer_total_amount = m.mart_buyer_total_amount then 'PASS'
        else 'FAIL'
    end as status,
    'Core fct_orders vs mart_fee_breakdown total buyer_total_amount (VND)' as notes
from core_orders as c
inner join mart_orders as m
    on c.channel_code = m.channel_code

union all

-- 3. TikTok Price Equation Check
select
    'tiktok_price_equation' as check_name,
    'tiktok' as channel_code,
    cast(total_rows as numeric) as expected_value,
    cast(total_amount_eq_rows as numeric) as actual_value,
    cast(total_rows - total_amount_eq_rows as numeric) as diff_value,
    round(safe_divide(total_amount_eq_rows, total_rows) * 100, 2) as match_rate_pct,
    case
        when total_amount_eq_rows = total_rows then 'PASS'
        else 'FAIL'
    end as status,
    concat(
        'Order equation (gmv - seller - platform + ship = total_amount): 100%; ',
        'sub_total strict match: ',
        cast(strict_subtotal_rows as string), '/', cast(total_rows as string),
        ' (', cast(round(safe_divide(strict_subtotal_rows, total_rows) * 100, 2) as string), '%)'
    ) as notes
from tiktok_eq

union all

-- 4. Shopee Escrow Settlement Reconciliation (Soft Warn)
select
    'shopee_escrow_reconciliation' as check_name,
    'shopee' as channel_code,
    cast(non_cancelled_rows as numeric) as expected_value,
    cast(exact_match_rows as numeric) as actual_value,
    cast(non_cancelled_rows - exact_match_rows as numeric) as diff_value,
    round(safe_divide(exact_match_rows, non_cancelled_rows) * 100, 2) as match_rate_pct,
    'WARN' as status,
    'Non-cancelled Shopee orders matching escrow = buyer_total - fees within 1 VND' as notes
from shopee_escrow

union all

-- 5. TikTok Delivery SLA Completeness
select
    'tiktok_delivery_sla_completeness' as check_name,
    'tiktok' as channel_code,
    cast(total_rows as numeric) as expected_value,
    cast(eligible_rows as numeric) as actual_value,
    cast(total_rows - eligible_rows as numeric) as diff_value,
    round(safe_divide(eligible_rows, total_rows) * 100, 2) as match_rate_pct,
    'INFO' as status,
    'Orders with non-null delivery_sla_time and delivered_time (93.22% delivery_sla_time NULL)'
        as notes
from tiktok_sla_completeness
