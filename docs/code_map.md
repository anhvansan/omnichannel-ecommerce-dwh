# Code Map — Omnichannel E-commerce DWH

> Tài liệu ánh xạ nhanh chức năng của từng file trong repository. Cập nhật sau mỗi Epic.

## Cấu hình & Hạ tầng gốc
- [.gitignore](file:///d:/omnichannel-ecommerce-dwh/.gitignore) — Chặn `.env`, `secrets/`, `*.parquet`, `*.csv`, `dbt_ecom/target/`.
- [.env.example](file:///d:/omnichannel-ecommerce-dwh/.env.example) — Mẫu biến môi trường SQL Server và GCP.
- [pyproject.toml](file:///d:/omnichannel-ecommerce-dwh/pyproject.toml) — Cấu hình dependencies và rules cho `ruff`, `pytest`, `sqlfluff` (`bigquery`).
- [scripts/check_connections.py](file:///d:/omnichannel-ecommerce-dwh/scripts/check_connections.py) — Kiểm tra kết nối tới SQL Server, GCS và BigQuery.
- [scripts/setup_gcp.ps1](file:///d:/omnichannel-ecommerce-dwh/scripts/setup_gcp.ps1) — Script tạo GCS Bucket và 5 BigQuery Datasets tại `asia-southeast1`.

## Epic 1 — Extract & Raw Load (`src/extract/`, `src/load/`)
- [src/extract/validator.py](file:///d:/omnichannel-ecommerce-dwh/src/extract/validator.py) — Kiểm tra trường bắt buộc, `safe_parse_timestamp`, tách dòng lỗi sang DLQ.
- [src/extract/gcs_writer.py](file:///d:/omnichannel-ecommerce-dwh/src/extract/gcs_writer.py) — Ánh xạ `INFORMATION_SCHEMA` sang `pyarrow.Schema`, ghi Parquet Snappy và upload idempotent lên GCS (`raw/`, `rejected/`, `ops/`).
- [src/extract/sqlserver_extractor.py](file:///d:/omnichannel-ecommerce-dwh/src/extract/sqlserver_extractor.py) — CLI trích xuất theo chunk (`--mode full` / `--mode incremental`) với watermark lọc theo ngày.
- [src/load/bq_loader.py](file:///d:/omnichannel-ecommerce-dwh/src/load/bq_loader.py) — CLI nạp GCS Parquet vào `ecom_raw` qua BigQuery Batch Load Job (`DAY` partition + clustering + idempotent load).
- [tests/unit/test_validator.py](file:///d:/omnichannel-ecommerce-dwh/tests/unit/test_validator.py) — Unit tests cho validator, safe timestamp parser và Parquet schema tường minh.

## Epic 2 — Staging & Entity Resolution (`dbt_ecom/`)
- [dbt_ecom/dbt_project.yml](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/dbt_project.yml) — Cấu hình dự án dbt (`staging`, `intermediate`, `core`, `marts`) và schema routing.
- [dbt_ecom/profiles.yml](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/profiles.yml) — Kết nối BigQuery (`asia-southeast1`) qua service-account JSON.
- [dbt_ecom/macros/generate_schema_name.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/macros/generate_schema_name.sql) — Giữ nguyên tên dataset chuẩn (`ecom_staging`, `ecom_core`...).
- [dbt_ecom/macros/generate_order_sk.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/macros/generate_order_sk.sql) — Macro sinh khóa đơn bất biến SHA256 theo ADR-002.
- [dbt_ecom/macros/safe_parse_ts.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/macros/safe_parse_ts.sql) — Macro ép kiểu timestamp an toàn (`SAFE_CAST` / `SAFE.PARSE_TIMESTAMP`).
- [dbt_ecom/models/staging/sources.yml](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/staging/sources.yml) — Khai báo nguồn `ecom_raw` và freshness config.
- [dbt_ecom/models/staging/stg_shopee_orders.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/staging/stg_shopee_orders.sql) — Staging Shopee: snake_case, `NUMERIC`, `order_sk`, `DENSE_RANK()` dedup theo `synced_at`.
- [dbt_ecom/models/staging/stg_tiktok_orders.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/staging/stg_tiktok_orders.sql) — Staging TikTok: snake_case, `NUMERIC`, `safe_parse_ts`, `DENSE_RANK()` dedup theo `updated_time` (không lọc `row_idx = 1`).
- [dbt_ecom/models/staging/schema.yml](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/staging/schema.yml) — Tài liệu Grain, ghi chú `ROW_NUMBER()` cho tầng Core và 10 data tests (`unique`, `not_null`).

## Epic 3 — Intermediate & Core (`dbt_ecom/seeds/`, `dbt_ecom/models/intermediate/`)
- [dbt_ecom/seeds/status_mapping.csv](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/seeds/status_mapping.csv) — Bảng seed ánh xạ 15 trạng thái gốc (8 Shopee + 7 TikTok) về 7 `unified_order_status`.
- [dbt_ecom/models/intermediate/int_order_items_unified.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/intermediate/int_order_items_unified.sql) — Hợp nhất dòng món Shopee + TikTok ở grain `order_item_sk`.
- [dbt_ecom/models/intermediate/int_orders_unified.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/intermediate/int_orders_unified.sql) — Gom về 1 dòng/đơn (`order_sk`) bằng `ROW_NUMBER()`, tổng hợp số lượng món, giữ nguyên `NULL` phí TikTok, map `unified_order_status` và tính SLA.
- [dbt_ecom/models/intermediate/schema.yml](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/intermediate/schema.yml) — Khai báo Grain và 12 data tests (`unique`, `not_null`, `accepted_values`, `relationships`).
- [dbt_ecom/models/core/dim_channel.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_channel.sql), [dim_shop.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_shop.sql), [dim_carrier.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_carrier.sql), [dim_product.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_product.sql), [dim_date.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/dim_date.sql) — 5 bảng Dimension chuẩn Kimball.
- [dbt_ecom/models/core/fct_orders.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/fct_orders.sql) — Fact cấp đơn (`incremental` `merge` trên `order_sk`, partition theo `order_created_date`).
- [dbt_ecom/models/core/fct_order_items.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/fct_order_items.sql) — Fact cấp món (`incremental` `merge` trên `order_item_sk`, partition theo `order_created_date`).
- [dbt_ecom/models/core/schema.yml](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/core/schema.yml) — Khai báo Grain và 28 data tests (`unique`, `not_null`, `relationships`) cho tầng Core.

## Epic 4 — Business Marts (`dbt_ecom/models/marts/`)
- [dbt_ecom/models/marts/mart_fee_breakdown.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/marts/mart_fee_breakdown.sql) — Q1: Bóc tách doanh thu thực nhận, phí sàn Shopee (giữ nguyên `NULL` cho TikTok).
- [dbt_ecom/models/marts/mart_discount_funding.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/marts/mart_discount_funding.sql) — Q2: So sánh tỷ trọng tài trợ giảm giá Shop vs Sàn.
- [dbt_ecom/models/marts/mart_sla.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/marts/mart_sla.sql) — Q3: Đo tỷ lệ trễ SLA và thời gian xử lý giao hàng theo kênh & đơn vị vận chuyển.
- [dbt_ecom/models/marts/mart_cancel_return.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/marts/mart_cancel_return.sql) — Q4: Thống kê tỷ lệ hủy/hoàn, GMV thất thoát và lý do hủy chuẩn hóa.
- [dbt_ecom/models/marts/schema.yml](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/marts/schema.yml) — Khai báo Grain và tests cho tầng Marts.

## Epic 5 — Data Quality, Reconciliation & CI
- [dbt_ecom/models/marts/mart_data_quality_reconciliation.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/marts/mart_data_quality_reconciliation.sql) — Q5: Bảng tổng hợp 7 chỉ số đối soát xuyên tầng và chất lượng dữ liệu.
- [dbt_ecom/tests/assert_order_count_reconcile.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/tests/assert_order_count_reconcile.sql) — Singular test (`error`): đối soát số đơn Staging vs Core.
- [dbt_ecom/tests/assert_tiktok_price_equation.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/tests/assert_tiktok_price_equation.sql) — Singular test (`error`): kiểm tra 100% phương trình tiền TikTok (`total_amount`).
- [dbt_ecom/tests/assert_shopee_escrow_reconciliation.sql](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/tests/assert_shopee_escrow_reconciliation.sql) — Singular test (`warn`): giám sát sai lệch quyết toán `escrow_amount` Shopee.
- [.github/workflows/ci.yml](file:///d:/omnichannel-ecommerce-dwh/.github/workflows/ci.yml) — CI chạy `ruff`, `pytest`, `dbt parse --target ci`, và `sqlfluff`.

## Epic 6 — Orchestration (GitHub Actions)
- [.github/workflows/daily_pipeline.yml](file:///d:/omnichannel-ecommerce-dwh/.github/workflows/daily_pipeline.yml) — Pipeline chạy tự động hằng ngày (`schedule`) và backfill (`workflow_dispatch` với `run_date`): `load_raw` ➔ `dbt_build` ➔ `dbt_test`.

## Epic 7 — Serving Dashboard & Portfolio Docs
- [src/dashboard/bq_client.py](file:///d:/omnichannel-ecommerce-dwh/src/dashboard/bq_client.py) — Kết nối BigQuery với `@st.cache_data(ttl=3600)` đọc SQL từ `src/dashboard/queries/`.
- [src/dashboard/app.py](file:///d:/omnichannel-ecommerce-dwh/src/dashboard/app.py) — Streamlit Dashboard 4 trang trả lời Q1–Q5 và hiển thị rõ Data Limitations.
- [README.md](file:///d:/omnichannel-ecommerce-dwh/README.md) — Portfolio README trọng tâm kỹ năng Analytics Engineering.
- [docs/executive_insight_memo.md](file:///d:/omnichannel-ecommerce-dwh/docs/executive_insight_memo.md) — Báo cáo điều hành trả lời Q1–Q5 kèm số liệu BigQuery.
- [docs/lessons/interview_prep.md](file:///d:/omnichannel-ecommerce-dwh/docs/lessons/interview_prep.md) — 12 câu hỏi phỏng vấn AE thực chiến theo ADR-001..ADR-007.

## Tài liệu (`docs/`)
- [docs/adr/001-architecture.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/001-architecture.md) — ADR-001: Lý do chọn GCS + BigQuery + dbt-bigquery & vai trò Immutable Snapshot.
- [docs/adr/002-entity-resolution-and-dedup.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/002-entity-resolution-and-dedup.md) — ADR-002: Entity Resolution, phân loại cột tiền và chiến lược dedup đa kênh.
- [docs/adr/003-star-schema-and-fanout-prevention.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/003-star-schema-and-fanout-prevention.md) — ADR-003: Star Schema tách `fct_orders` và `fct_order_items` chống Fan-out Trap.
- [docs/adr/004-asymmetric-channel-metrics.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/004-asymmetric-channel-metrics.md) — ADR-004: Xử lý bất đối xứng dữ liệu 2 sàn (`NULL` vs `0`).
- [docs/adr/005-incremental-merge-late-arriving.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/005-incremental-merge-late-arriving.md) — ADR-005: Incremental `merge` theo `order_updated_at` xử lý Late-Arriving Updates.
- [docs/adr/006-reconciliation-error-vs-warn.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/006-reconciliation-error-vs-warn.md) — ADR-006: Phân cấp kiểm thử tài chính Hard Error vs Soft Warn.
- [docs/adr/007-github-actions-orchestration.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/007-github-actions-orchestration.md) — ADR-007: Chọn GitHub Actions thay thế Docker Airflow cho quy mô 127.5k dòng.
- [docs/data_dictionary.md](file:///d:/omnichannel-ecommerce-dwh/docs/data_dictionary.md) — Data Dictionary phân loại cột tiền cấp đơn vs cấp món cho Shopee & TikTok.
- [docs/lessons/epic_01.md](file:///d:/omnichannel-ecommerce-dwh/docs/lessons/epic_01.md) .. [epic_07.md](file:///d:/omnichannel-ecommerce-dwh/docs/lessons/epic_07.md) — Tổng kết kiến thức và bẫy kỹ thuật theo từng Epic.
- [docs/progress/task-1.1.md](file:///d:/omnichannel-ecommerce-dwh/docs/progress/task-1.1.md) .. [task-7.3.md](file:///d:/omnichannel-ecommerce-dwh/docs/progress/task-7.3.md) — Nhật ký kết quả Acceptance Criteria từng task.
