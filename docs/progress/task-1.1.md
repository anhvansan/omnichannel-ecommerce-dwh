# Progress — Task 1.1: Khởi tạo Repo, Cấu hình GCP & Công cụ Lint

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-07

## Acceptance Criteria (AC) Output

```text
$ ruff check .
All checks passed!

$ python scripts/check_connections.py
SQL Server: OK
GCS: OK
BigQuery: OK
```

## Deliverables đã tạo
- Cấu trúc thư mục theo mục 4.2 của backlog
- `.gitignore` (chặn `.env`, `secrets/`, `*.parquet`, `*.csv`, `dbt_ecom/target/`, `target/`)
- `.env.example`
- `pyproject.toml` (`ruff`, `pytest`, `sqlfluff` dialect `bigquery`)
- `scripts/check_connections.py`
- `scripts/setup_gcp.ps1`
- `docs/adr/001-architecture.md`
