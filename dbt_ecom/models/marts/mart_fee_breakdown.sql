/*
  Model: mart_fee_breakdown (Q1)
  Grain (R5): 1 row = 1 order_month x channel_code x shop_name.
  Asymmetric Metrics Rule (R1 / ADR-004):
    - Shopee has full platform fees (commission, service, transaction) and escrow_amount.
    - TikTok lacks platform fee columns in source -> fees and net_payout_amount MUST remain NULL
      (NEVER coerce NULL to 0 to avoid distorting omnichannel take_rate).
    - buyer_total_amount (all orders) reconciles 100% with fct_orders.
*/

select
    date_trunc(f.order_created_date, month) as order_month,
    f.channel_code,
    c.channel_name,
    coalesce(s.shop_name, f.shop_name) as shop_name,
    c.has_platform_fee_data,

    count(*) as total_orders,
    countif(f.unified_order_status != 'cancelled') as non_cancelled_orders,

    -- All-order total for 100% reconciliation with fct_orders (Q5)
    sum(f.buyer_total_amount) as buyer_total_amount,

    -- Non-cancelled revenue metrics (Q1)
    sum(
        case
            when f.unified_order_status != 'cancelled' then f.buyer_total_amount
            else cast(0 as numeric)
        end
    ) as buyer_total_amount_non_cancelled,
    sum(
        case
            when f.unified_order_status != 'cancelled' then f.gmv
            else cast(0 as numeric)
        end
    ) as gmv_non_cancelled,
    sum(
        case
            when f.unified_order_status != 'cancelled' then f.net_merchandise_value
            else cast(0 as numeric)
        end
    ) as net_merchandise_value_non_cancelled,

    -- Platform fees & net payout (Shopee only; strictly NULL for TikTok)
    case
        when c.has_platform_fee_data then sum(
            case
                when f.unified_order_status != 'cancelled' then f.commission_fee
                else cast(0 as numeric)
            end
        )
        else cast(null as numeric)
    end as commission_fee,
    case
        when c.has_platform_fee_data then sum(
            case
                when f.unified_order_status != 'cancelled' then f.service_fee
                else cast(0 as numeric)
            end
        )
        else cast(null as numeric)
    end as service_fee,
    case
        when c.has_platform_fee_data then sum(
            case
                when f.unified_order_status != 'cancelled' then f.transaction_fee
                else cast(0 as numeric)
            end
        )
        else cast(null as numeric)
    end as transaction_fee,
    case
        when c.has_platform_fee_data then sum(
            case
                when f.unified_order_status != 'cancelled' then f.total_platform_fees
                else cast(0 as numeric)
            end
        )
        else cast(null as numeric)
    end as total_platform_fees,
    case
        when c.has_platform_fee_data then sum(
            case
                when f.unified_order_status != 'cancelled' then f.net_payout_amount
                else cast(0 as numeric)
            end
        )
        else cast(null as numeric)
    end as net_payout_amount,
    case
        when c.has_platform_fee_data then safe_divide(
            sum(
                case
                    when f.unified_order_status != 'cancelled' then f.total_platform_fees
                    else cast(0 as numeric)
                end
            ),
            sum(
                case
                    when f.unified_order_status != 'cancelled' then f.buyer_total_amount
                    else cast(0 as numeric)
                end
            )
        )
        else cast(null as numeric)
    end as take_rate

from {{ ref('fct_orders') }} as f
inner join {{ ref('dim_channel') }} as c
    on f.channel_code = c.channel_code
inner join {{ ref('dim_shop') }} as s
    on f.shop_sk = s.shop_sk
group by 1, 2, 3, 4, 5
