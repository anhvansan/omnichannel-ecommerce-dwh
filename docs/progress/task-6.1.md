# Progress — Task 6.1: GitHub Actions Daily Pipeline & Lab L4 Incremental Merge

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-09

## Deliverables
- [.github/workflows/daily_pipeline.yml](file:///d:/omnichannel-ecommerce-dwh/.github/workflows/daily_pipeline.yml): cron hằng ngày (`0 2 * * *`) + `workflow_dispatch` (nhận `run_date` backfill & `mode`), 3 job tuần tự: `load_raw` ➔ `dbt_build` ➔ `dbt_test`.
- [docs/adr/007-github-actions-orchestration.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/007-github-actions-orchestration.md): giải thích quyết định chọn GitHub Actions thay Docker Airflow cho quy mô 127.5k dòng.

## Kết quả thí nghiệm Lab L4 (Simulated Late-Arriving Update + Incremental MERGE)

```text
BEFORE:
  order_sk = decd9e99cac9bbba28147876fc3697b63748e0e00a732f5be52d16fd76a05b13
  raw_order_status = READY_TO_SHIP | unified_order_status = to_ship
  order_created_date = 2026-09-06 | order_updated_at = 2026-09-06 15:09:58 UTC
  fct_orders COUNT(*) BEFORE = 104977

SIMULATED LATE-ARRIVING UPDATE:
  Chèn LAB_L4_SIMULATED_ROW (order_status = 'COMPLETED', synced_at/update_time = CURRENT_TIMESTAMP())
  $ dbt run -s fct_orders
  1 of 1 OK created sql incremental model ecom_core.fct_orders ... [MERGE (1.4k rows, 66.7 MiB processed) in 5.22s]
  Done. PASS=1 WARN=0 ERROR=0 TOTAL=1

AFTER MERGE:
  fct_orders COUNT(*) AFTER MERGE = 104977 (0 dòng trùng lặp!)
  order_sk = decd9e99cac9bbba28147876fc3697b63748e0e00a732f5be52d16fd76a05b13
  raw_order_status = COMPLETED | unified_order_status = completed
  order_updated_at = 2026-12-09 15:42:16 UTC
```

*(Sau khi kiểm chứng xong, đã xóa `LAB_L4_SIMULATED_ROW` khỏi `ecom_raw.raw_shopee_orders` và chạy `dbt run -s fct_orders --full-refresh` khôi phục nguyên trạng 25,546 dòng Shopee raw & 104,977 dòng `fct_orders`).*
