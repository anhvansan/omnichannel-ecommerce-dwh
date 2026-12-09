{{ config(severity='warn') }}

/*
  Singular Test: assert_shopee_escrow_reconciliation (Q5 / Soft Financial Audit)
  Goal: Flag non-cancelled Shopee orders where escrow_amount diverges from
        (buyer_total_amount - total_platform_fees) by > 1 VND due to hidden
        settlement factors (shipping subsidies, partial refunds, coin/voucher adjustments).
  Severity: warn (monitors match rate without breaking daily pipeline).
*/

select
    order_sk,
    raw_order_id,
    unified_order_status,
    buyer_total_amount,
    total_platform_fees,
    net_payout_amount as escrow_amount,
    net_payout_amount - (buyer_total_amount - total_platform_fees) as escrow_diff
from {{ ref('fct_orders') }}
where channel_code = 'shopee'
    and unified_order_status != 'cancelled'
    and abs(net_payout_amount - (buyer_total_amount - total_platform_fees)) > 1
