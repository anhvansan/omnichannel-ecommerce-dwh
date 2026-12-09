# Progress — Task 3.2: Core Star Schema & Incremental Merge

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-09

## Acceptance Criteria (AC) Output

```text
$ dbt build -s core --project-dir dbt_ecom --profiles-dir dbt_ecom
Finished running 2 incremental models, 5 table models, 28 data tests in 90.56s.
Done. PASS=35 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=35

$ dbt run -s fct_orders fct_order_items --project-dir dbt_ecom --profiles-dir dbt_ecom
1 of 2 OK created sql incremental model ecom_core.fct_order_items .............. [MERGE (3.0 rows, 56.3 MiB processed) in 5.60s]
2 of 2 OK created sql incremental model ecom_core.fct_orders ................... [MERGE (2.0 rows, 60.7 MiB processed) in 26.02s]
Done. PASS=2 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=2
```

## Kiểm chứng BigQuery Partitioning & Số dòng
- `ecom_core.fct_orders`: `num_rows=104977`, `partition_type=DAY`, `partition_field=order_created_date`, `clustering=['channel_code', 'unified_order_status']`
- `ecom_core.fct_order_items`: `num_rows=127217`, `partition_type=DAY`, `partition_field=order_created_date`, `clustering=['channel_code', 'product_sk']`
- Các bảng Dimension: `dim_channel` (2), `dim_shop` (20), `dim_carrier` (23), `dim_product` (721), `dim_date` (457 ngày: `2025-10-01` – `2026-12-31`, bao phủ 289 đơn tạo Q4/2025 cập nhật trong 2026).

## Deliverables
- [dbt_ecom/models/core/fct_orders.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/fct_orders.sql), [fct_order_items.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/fct_order_items.sql)
- [dim_channel.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_channel.sql), [dim_shop.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_shop.sql), [dim_carrier.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_carrier.sql), [dim_product.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_product.sql), [dim_date.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_date.sql)
- [docs/adr/003-star-schema-and-fanout-prevention.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/003-star-schema-and-fanout-prevention.md), [docs/adr/005-incremental-merge-late-arriving.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/005-incremental-merge-late-arriving.md)
