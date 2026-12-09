/*
  Model: mart_cancel_return (Q4)
  Grain (R5): 1 row = 1 order_month x channel_code x shop_name x unified_order_status
                     x cancel_reason_clean x cancel_by_clean.
  Purpose:
    - Analyze cancel rate, return rate, lost GMV, and top cancellation reasons across channels.
*/

select
    date_trunc(f.order_created_date, month) as order_month,
    f.channel_code,
    c.channel_name,
    coalesce(s.shop_name, f.shop_name) as shop_name,
    f.unified_order_status,
    coalesce(nullif(trim(f.cancel_reason), ''), 'Unknown / Not Provided') as cancel_reason_clean,
    coalesce(nullif(trim(f.cancel_by), ''), 'Unknown / Not Provided') as cancel_by_clean,

    count(*) as order_count,
    countif(f.unified_order_status = 'cancelled') as cancelled_orders,
    countif(f.unified_order_status = 'returning') as returning_orders,
    countif(f.unified_order_status in ('cancelled', 'returning')) as cancel_or_return_orders,

    sum(f.gmv) as gmv,
    sum(f.buyer_total_amount) as buyer_total_amount,
    sum(
        case
            when f.unified_order_status in ('cancelled', 'returning') then f.gmv
            else cast(0 as numeric)
        end
    ) as gmv_lost

from {{ ref('fct_orders') }} as f
inner join {{ ref('dim_channel') }} as c
    on f.channel_code = c.channel_code
inner join {{ ref('dim_shop') }} as s
    on f.shop_sk = s.shop_sk
group by 1, 2, 3, 4, 5, 6, 7
