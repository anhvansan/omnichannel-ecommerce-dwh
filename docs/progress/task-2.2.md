# Progress — Task 2.2: Khởi tạo dbt-bigquery & Staging Models

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-08

## Acceptance Criteria (AC) Output

```text
$ dbt debug --project-dir dbt_ecom --profiles-dir dbt_ecom
Connection test: [OK connection ok]
All checks passed!

$ dbt build -s staging --project-dir dbt_ecom --profiles-dir dbt_ecom
Found 2 models, 10 data tests, 2 sources, 565 macros
1 of 12 OK created sql view model ecom_staging.stg_shopee_orders ............... [CREATE VIEW (0 processed) in 1.50s]
2 of 12 OK created sql view model ecom_staging.stg_tiktok_orders ............... [CREATE VIEW (0 processed) in 1.50s]
... (10/10 tests PASS: unique & not_null trên order_item_sk, not_null trên order_sk & timestamps)
Done. PASS=12 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=12
```

## Kiểm chứng số dòng & Multi-item Deduplication trên BigQuery
- `raw_shopee_orders`: **25,546** dòng ➔ `stg_shopee_orders`: **25,395** dòng (**19,718** `order_sk` distinct).
- `raw_tiktok_orders`: **102,000** dòng ➔ `stg_tiktok_orders`: **101,822** dòng (**85,259** `order_sk` distinct).
- Kiểm chứng đơn Shopee 3 món bị sync 2 lần (6 dòng raw ➔ **3 dòng** ở `stg_shopee_orders` nhờ `DENSE_RANK()`):
  - `order_sk = c8338f88b0193f04aa195d0e3cdf4d62e303510ac33b17d232eaa001df26a09f`: `raw_rows = 6`, `n_syncs = 2` ➔ `stg_rows = 3`.
  - `order_sk = 101912ff4040999d88d2431a67175b5eefd9d0de86028f6a7a4b1dcc810a2070`: `raw_rows = 6`, `n_syncs = 2` ➔ `stg_rows = 3`.
  - `order_sk = 7684e202f8aee5339aba72736c704556cef813727b3e1bddd79eca7fedf35e29`: `raw_rows = 6`, `n_syncs = 2` ➔ `stg_rows = 3`.
  - `order_sk = cb8da41ade3b87eb4fc2837d28dd4275e27a592d8365a430fcd480f6b42cbc17`: `raw_rows = 6`, `n_syncs = 2` ➔ `stg_rows = 3`.

## Lưu ý chuyển giao cho tầng Core (Epic 3)
- Còn **2 ca va chạm** trên `order_sk` của Shopee (0.010%) và **3 ca va chạm** trên `order_sk` của TikTok (0.0035%) đã ghi nhận trong ADR-002.
- Tầng Core (`fct_orders`) bắt buộc dùng `ROW_NUMBER()` để chọn đúng 1 dòng đại diện cho mỗi `order_sk`:
  - Shopee: `ROW_NUMBER() OVER (PARTITION BY order_sk ORDER BY CASE WHEN is_primary_row THEN 0 ELSE 1 END, synced_at DESC, pk_id ASC) = 1`
  - TikTok: `ROW_NUMBER() OVER (PARTITION BY order_sk ORDER BY row_idx ASC, updated_time DESC, pk_id ASC) = 1` (không lọc `row_idx = 1`).
