/*
  Model: dim_date
  Grain (R5): 1 row = 1 calendar date from 2025-10-01 to 2026-12-31
  (covers late-arriving orders created in Q4 2025 whose updates landed in 2026).
*/

with dates as (

    select date_day
    from unnest(generate_date_array(date '2025-10-01', date '2026-12-31')) as date_day

)

select
    date_day,
    extract(year from date_day) as year,
    extract(quarter from date_day) as quarter,
    extract(month from date_day) as month,
    format_date('%B', date_day) as month_name,
    extract(isoweek from date_day) as week_of_year,
    extract(dayofweek from date_day) as day_of_week,
    format_date('%A', date_day) as day_name,
    extract(dayofweek from date_day) in (1, 7) as is_weekend
from dates
