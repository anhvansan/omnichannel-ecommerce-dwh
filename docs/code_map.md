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

## Tài liệu (`docs/`)
- [docs/adr/001-architecture.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/001-architecture.md) — ADR-001: Lý do chọn GCS + BigQuery + dbt-bigquery & vai trò Immutable Snapshot.
- [docs/lessons/epic_01.md](file:///d:/omnichannel-ecommerce-dwh/docs/lessons/epic_01.md) — Tổng kết kiến thức và bẫy kỹ thuật Epic 1.
- [docs/progress/task-1.1.md](file:///d:/omnichannel-ecommerce-dwh/docs/progress/task-1.1.md), [task-1.2.md](file:///d:/omnichannel-ecommerce-dwh/docs/progress/task-1.2.md), [task-1.3.md](file:///d:/omnichannel-ecommerce-dwh/docs/progress/task-1.3.md) — Nhật ký kết quả Acceptance Criteria từng task.
