# Epic 6 — Bài học & Trọng tâm Kỹ thuật: GitHub Actions Orchestration & Lab L4

> **Phạm vi:** Task 6.1 (`daily_pipeline.yml`, ADR-007, Lab L4 Late-Arriving Update)
> **Tài liệu liên quan:** [ADR-007](file:///d:/omnichannel-ecommerce-dwh/docs/adr/007-github-actions-orchestration.md), [ADR-005](file:///d:/omnichannel-ecommerce-dwh/docs/adr/005-incremental-merge-late-arriving.md)

---

## 1. Orchestration tinh gọn bằng GitHub Actions thay vì Airflow (ADR-007)
- Với quy mô **~127.5k dòng** và chuỗi xử lý batch hằng ngày chỉ gồm 3 bước (`load_raw` ➔ `dbt_build` ➔ `dbt_test`), việc dựng Docker Airflow + Postgres chạy 24/7 là **over-engineering**.
- **GitHub Actions** đáp ứng đầy đủ 3 năng lực cốt lõi ở chi phí hạ tầng bằng 0:
  1. **Lịch tự động (`schedule`):** Chạy hằng ngày lúc `02:00 UTC` (`09:00 ICT`).
  2. **Backfill linh hoạt (`workflow_dispatch`):** Cho phép nhập `run_date` (`YYYY-MM-DD`) và `mode` (`incremental` / `full`) ngay trên GitHub UI.
  3. **Cách ly & phụ thuộc (`needs:`):** Tách 3 job rõ ràng (`load_raw` ➔ `dbt_build` ➔ `dbt_test`); nếu bước nạp hoặc transform lỗi, các bước sau dừng ngay lập tức.

## 2. Kiểm chứng thực tế Late-Arriving Update qua Lab L4
- **Tình huống giả lập:** Một đơn hàng Shopee cũ (`order_created_date = 2026-09-06`) đang ở trạng thái `READY_TO_SHIP` (`to_ship`) nhận được bản sync cập nhật mới (`order_status = 'COMPLETED'`, `order_updated_at = 2026-12-09`).
- **Kết quả khi chạy incremental `dbt run -s fct_orders`:**
  - Bộ lọc watermark `order_updated_at` kèm lookback window 3 ngày (ADR-005) bắt được bản cập nhật mới.
  - Vì không đặt `incremental_predicates` giới hạn `order_created_date`, lệnh `MERGE` trên BigQuery cập nhật xuyên về đúng partition `2026-09-06` theo `order_sk` bất biến.
  - `COUNT(*)` giữ nguyên **`104,977`** (không tạo dòng trùng) và trạng thái đơn chuyển chính xác từ `to_ship` ➔ `completed`.
