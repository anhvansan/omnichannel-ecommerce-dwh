# Progress — Task 4.2: Operations Marts (`mart_sla` & `mart_cancel_return`)

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-09

## Acceptance Criteria (AC) Output

```text
$ dbt build -s marts --project-dir dbt_ecom --profiles-dir dbt_ecom
Finished running 4 table models, 17 data tests in 13.61s.
Done. PASS=21 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=21
```

## Số liệu Q3 & Q4 trên BigQuery
- **Q3 (`mart_sla`):**
  - Shopee: `ship_eligible = 15,871` · `ship_breached = 674` · `ship_breach_rate = 4.25%`
  - TikTok: `ship_eligible = 71,668` · `ship_breached = 58` · `ship_breach_rate = 0.08%` · `delivery_breach_rate = 0.00%`
- **Q4 (`mart_cancel_return`):**
  - Tổng đối soát: `104,977` đơn · `18,857,959,342` VND (**khớp 100% với `fct_orders`**)
  - Shopee: `cancelled = 3,646 / 19,718` (**18.49%**), `returning = 24` (**0.12%**) — khớp profiling ~18%
  - TikTok: `cancelled = 13,263 / 85,259` (**15.56%**), `returning = 0` (**0.00%**) — khớp profiling ~16%
