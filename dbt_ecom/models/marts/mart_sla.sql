/*
  Model: mart_sla (Q3)
  Grain (R5): 1 row = 1 order_month x channel_code x shipping_carrier.
  Purpose:
    - Measure ship SLA breach rate, delivery SLA breach rate (TikTok),
      and average hours from order creation to shipment by channel & carrier.
*/

select
    date_trunc(f.order_created_date, month) as order_month,
    f.channel_code,
    c.channel_name,
    cr.shipping_carrier,

    count(*) as total_orders,
    countif(f.is_ship_sla_breached is not null) as ship_sla_eligible_orders,
    countif(f.is_ship_sla_breached = true) as ship_sla_breached_orders,
    safe_divide(
        countif(f.is_ship_sla_breached = true),
        countif(f.is_ship_sla_breached is not null)
    ) as sla_breach_rate,

    countif(f.is_delivery_sla_breached is not null) as delivery_sla_eligible_orders,
    countif(f.is_delivery_sla_breached = true) as delivery_sla_breached_orders,
    safe_divide(
        countif(f.is_delivery_sla_breached = true),
        countif(f.is_delivery_sla_breached is not null)
    ) as delivery_sla_breach_rate,

    round(
        avg(
            case
                when f.shipped_at is not null and f.shipped_at >= f.order_created_at
                    then timestamp_diff(f.shipped_at, f.order_created_at, minute) / 60.0
            end
        ),
        2
    ) as avg_hours_to_ship

from {{ ref('fct_orders') }} as f
inner join {{ ref('dim_channel') }} as c
    on f.channel_code = c.channel_code
inner join {{ ref('dim_carrier') }} as cr
    on f.carrier_sk = cr.carrier_sk
group by 1, 2, 3, 4
