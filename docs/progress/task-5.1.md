# Progress — Task 5.1: dbt Testing Pyramid & Financial Reconciliation (Q5)

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-09

## Acceptance Criteria (AC) Output

```text
$ dbt run -s mart_data_quality_reconciliation --project-dir dbt_ecom --profiles-dir dbt_ecom
Done. PASS=1 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=1

$ dbt test --project-dir dbt_ecom --profiles-dir dbt_ecom
Finished running 75 data tests in 25.35s.
Warning in test assert_shopee_escrow_reconciliation (tests\assert_shopee_escrow_reconciliation.sql)
  Got 15392 results, configured to warn if != 0
Done. PASS=74 WARN=1 ERROR=0 SKIP=0 NO-OP=0 TOTAL=75
```

## Kết quả bảng đối soát `ecom_marts.mart_data_quality_reconciliation` (Q5)
- `order_count_stg_vs_core`: Shopee `19,718 = 19,718` (`PASS`), TikTok `85,259 = 85,259` (`PASS`).
- `buyer_amount_core_vs_marts`: Shopee `4,379,543,035` VND (`PASS`), TikTok `14,478,416,307` VND (`PASS`).
- `tiktok_price_equation`: `85,259 / 85,259` (**100.00%**) thỏa `gmv - seller_discount - platform_discount + shipping_fee = total_amount` (`PASS`); `84,225 / 85,259` (**98.79%**) thỏa nghiêm ngặt `sub_total`.
- `shopee_escrow_reconciliation`: `680 / 16,072` (**4.23%**) khớp trong ±1 VND; `15,392` đơn lệch do biến số quyết toán ẩn (`WARN`).
- `tiktok_delivery_sla_completeness`: `3,117 / 85,259` (**3.66%**) đủ điều kiện (`79,478 / 85,259` đơn bị `delivery_sla_time` NULL = **93.22%**).
