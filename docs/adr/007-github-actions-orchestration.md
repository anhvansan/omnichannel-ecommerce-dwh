# ADR-007: Chọn GitHub Actions (`schedule` + `workflow_dispatch`) thay vì Docker Airflow

- **Trạng thái:** Accepted (thay thế đề xuất Docker Airflow ban đầu)
- **Ngày:** 2026-12-09
- **Liên quan:** Epic 6 (Task 6.1), ADR-001

## 1. Bối cảnh (Context)

Trong đề xuất ban đầu của dự án, tầng Orchestration dự kiến dựng `docker-compose.yml` gồm Postgres + Airflow Webserver + Airflow Scheduler (`LocalExecutor`) + virtualenv riêng cho dbt. Tuy nhiên:
- Tổng quy mô dữ liệu chỉ là **~127.5k dòng** (25,546 Shopee + 102,000 TikTok) chạy batch hằng ngày.
- Việc duy trì 2–3 container Airflow chạy 24/7 chỉ để điều phối 3 bước tuần tự (`bq_loader` ➔ `dbt run` ➔ `dbt test`) gây tốn tài nguyên máy/VM, phức tạp hóa vận hành và đi ngược lại tinh thần tránh over-engineering đã xác lập ở [ADR-001](file:///d:/omnichannel-ecommerce-dwh/docs/adr/001-architecture.md).

## 2. Quyết định (Decision)

Sử dụng **GitHub Actions** ([daily_pipeline.yml](file:///d:/omnichannel-ecommerce-dwh/.github/workflows/daily_pipeline.yml)) làm công cụ Orchestration cho pipeline hằng ngày và backfill:

1. **Chạy lịch tự động (`schedule`):** `cron: "0 2 * * *"` (02:00 UTC / 09:00 ICT mỗi ngày).
2. **Hỗ trợ Backfill theo ngày (`workflow_dispatch`):** Cho phép nhập thủ công `run_date` (`YYYY-MM-DD`) và `mode` (`incremental` hoặc `full`).
3. **Tách 3 Job phụ thuộc tuần tự (`needs:`):**
   - `load_raw` (`python -m src.load.bq_loader`) ➔ `dbt_build` (`dbt seed` + `dbt run`) ➔ `dbt_test` (`dbt test`).
   - Nếu `load_raw` hoặc `dbt_build` lỗi, các job sau tự động dừng để bảo vệ dữ liệu Gold Marts.

## 3. Khi nào nên nâng cấp lên Airflow / Cloud Composer?
Chỉ chuyển sang Airflow/Cloud Composer khi hệ thống phát triển vượt ngưỡng hiện tại:
- Số lượng tác vụ phụ thuộc phức tạp (> 20 DAG/tasks đan xen nhiều nguồn).
- Cần custom Python sensors theo thời gian thực, SLA alerting phức tạp theo từng task, hoặc kết nối trực tiếp vào SQL Server nội bộ qua VPC riêng (thay vì lấy snapshot từ GCS).
