# Epic 5 — Bài học & Trọng tâm Kỹ thuật: Data Quality Pyramid, Reconciliation (Q5) & CI

> **Phạm vi:** Task 5.1 – Task 5.2 (`dbt test`, `mart_data_quality_reconciliation`, GitHub Actions CI)
> **Tài liệu liên quan:** [ADR-006](file:///d:/omnichannel-ecommerce-dwh/docs/adr/006-reconciliation-error-vs-warn.md)

---

## 1. Tháp Kiểm thử dbt (dbt Testing Pyramid — Task 5.1)
- **Generic Tests (`schema.yml`):** Kiểm tra tính duy nhất (`unique`), không rỗng (`not_null`), miền giá trị (`accepted_values`) và toàn vẹn khóa ngoại (`relationships`) từ `staging` ➔ `intermediate` ➔ `core` ➔ `marts` (72 generic tests PASS 100%).
- **Singular Tests (`dbt_ecom/tests/`):** Kiểm tra các quy luật nghiệp vụ và đối soát tài chính phức tạp bằng SQL thuần:
  - `assert_order_count_reconcile` (`severity: error`): Đảm bảo số đơn ở `stg_*` bằng chính xác số đơn ở `fct_orders` (19,718 Shopee + 85,259 TikTok, `diff = 0`).
  - `assert_tiktok_price_equation` (`severity: error`): Phát hiện thực tế quan trọng khi chạy kiểm thử — **98.79%** đơn TikTok thỏa `order_original_price - seller_discount - platform_discount = sub_total`, còn **1.21%** áp dụng voucher/xu sàn sau `sub_total`; nhưng **100.00% (85,259/85,259)** thỏa chính xác `order_original_price - seller_discount - platform_discount + shipping_fee = total_amount`.
  - `assert_shopee_escrow_reconciliation` (`severity: warn`): Giám sát chênh lệch quyết toán Shopee (`680/16,072 = 4.23%` khớp trong ±1 VND; `15,392` đơn lệch do trợ giá ship/hoàn tiền một phần) ở mức `WARN` để không làm sập pipeline hàng ngày.

## 2. Minh bạch hóa Completeness (`delivery_sla_time` TikTok) & Q5 Mart
- Trên **85,259** đơn TikTok, có tới **79,478** đơn (**93.22%**) bị `delivery_sla_time IS NULL`. Chỉ **3,117** đơn (**3.66%**) có đủ cả `delivered_time` và `delivery_sla_time` (và 0 đơn trễ trong tập này). Trong `mart_sla`, hàm `SAFE_DIVIDE` trả về `NULL` tại mọi dòng có `eligible = 0` và `0.00%` tại các dòng có đủ điều kiện.
- Toàn bộ 7 chỉ số đối soát được đóng gói vào `ecom_marts.mart_data_quality_reconciliation` để phục vụ trực tiếp trang Data Quality trên Dashboard.

## 3. GitHub Actions CI Không Cần Credentials Thật (Task 5.2)
- Tạo target `ci` (`method: oauth`, `project: ci-dummy-project`) trong `profiles.yml` kết hợp default `env_var('GCP_PROJECT_ID', 'ci-dummy-project')` trong `sources.yml`, giúp `dbt parse --target ci` kiểm tra toàn bộ DAG và Jinja syntax trên GitHub Actions mà không cần gắn file JSON Service Account.
