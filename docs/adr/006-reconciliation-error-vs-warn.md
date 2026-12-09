# ADR-006: Cơ chế kiểm thử tài chính: Hard Error (TikTok) vs Soft Warn (Shopee Escrow)

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-09
- **Liên quan:** Epic 5 (Task 5.1)

## 1. Bối cảnh (Context)

Trong kiểm thử dữ liệu tài chính (Q5), không phải mọi sai lệch số học đều mang ý nghĩa giống nhau:
- **TikTok Shop (85,259 đơn):**
  - **85,259 / 85,259 (100.00%)** thỏa chính xác phương trình cấp đơn:
    `order_original_price - seller_discount - platform_discount + shipping_fee = total_amount`.
  - **84,225 / 85,259 (98.79%)** thỏa `order_original_price - seller_discount - platform_discount = sub_total`; **1,034** đơn còn lại (**1.21%**) áp dụng một phần voucher/xu của sàn sau `sub_total` nên `sub_total` chưa trừ phần voucher đó nhưng `total_amount` khớp **100%**.
- **Shopee (`escrow_amount` reconciliation):** Trên `16,072` đơn không hủy, chỉ **680** đơn (**4.23%**) khớp chính xác `escrow_amount = buyer_total_amount - commission_fee - service_fee - transaction_fee` trong biên độ `±1 VND`. **15,392** đơn còn lại có chênh lệch do các yếu tố quyết toán không nằm trong 4 cột trên (phí vận chuyển người bán chịu/trợ giá Freeship Xtra, hoàn tiền một phần, điều chỉnh voucher/xu).

## 2. Quyết định (Decision)

Áp dụng phân tầng mức độ nghiêm trọng (`severity`) trong `dbt test`:

1. **Hard Error (`severity: error`):**
   - `assert_order_count_reconcile`: Sai lệch số lượng đơn giữa `staging` và `fct_orders` bắt buộc `= 0`.
   - `assert_tiktok_price_equation`: Kiểm tra phương trình cấp đơn `order_original_price - seller_discount - platform_discount + shipping_fee = total_amount` (khớp **100%** toàn bộ 85,259 đơn TikTok).
2. **Soft Warn (`severity: warn`):**
   - `assert_shopee_escrow_reconciliation`: Giám sát số lượng và tỷ lệ đơn Shopee có chênh lệch `escrow_amount > 1 VND` ở mức cảnh báo (`WARN`) thay vì làm dừng pipeline hàng ngày.
3. **Minh bạch hóa qua `mart_data_quality_reconciliation` (Q5):**
   - Lưu toàn bộ các chỉ số đối soát (100% TikTok total_amount & 98.79% `sub_total`, 4.23% Shopee escrow, và độ đầy đủ 93.22% `NULL` của `delivery_sla_time` TikTok) để hiển thị trực tiếp trên Dashboard.
