# Progress — Task 3.1: Intermediate Layer & Conformed Status Mapping

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-08

## Acceptance Criteria (AC) Output

```text
$ dbt seed --project-dir dbt_ecom --profiles-dir dbt_ecom
1 of 1 OK loaded seed file ecom_intermediate.status_mapping .................... [INSERT 15 in 3.75s]
Done. PASS=1 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=1

$ dbt build -s intermediate --project-dir dbt_ecom --profiles-dir dbt_ecom
1 of 14 OK created sql view model ecom_intermediate.int_order_items_unified .... [CREATE VIEW (0 processed) in 2.49s]
2 of 14 OK created sql view model ecom_intermediate.int_orders_unified ......... [CREATE VIEW (0 processed) in 2.49s]
... (12/12 data tests PASS: unique, not_null, accepted_values, relationships)
Done. PASS=14 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=14
```

## Kiểm chứng số dòng & Mapping trạng thái trên BigQuery
- `ecom_intermediate.int_orders_unified`:
  - `total_orders = 104,977` · `distinct_orders = 104,977` (`COUNT(*) = COUNT(DISTINCT order_sk)` khớp 100%)
  - `shopee_orders = 19,718` · `tiktok_orders = 85,259`
  - `unmapped_status_orders = 0` (toàn bộ 8 trạng thái Shopee + 7 trạng thái TikTok đều map đủ về 7 `unified_order_status`)
- `ecom_intermediate.int_order_items_unified`:
  - `total_items = 127,217` · `distinct_items = 127,217` · `distinct_orders = 104,977`
