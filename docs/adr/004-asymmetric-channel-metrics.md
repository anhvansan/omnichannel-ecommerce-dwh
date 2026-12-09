# ADR-004: Xử lý bất đối xứng dữ liệu 2 sàn (TikTok thiếu phí sàn, `NULL` vs `0`)

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-09
- **Liên quan:** Epic 4 (Task 4.1), Quy tắc R1

## 1. Bối cảnh (Context)

Dữ liệu nguồn của hai sàn thương mại điện tử không đối xứng về cấu trúc tài chính:
- **Shopee (`shopee_orders`):** Có đầy đủ 4 cột quyết toán và phí sàn ở cấp đơn: `escrow_amount`, `commission_fee`, `service_fee`, `transaction_fee`.
- **TikTok Shop (`tiktok_orders`):** Không có bất kỳ cột phí sàn hay `escrow_amount` nào trong bảng nguồn; chỉ có tới `sub_total` (`net_merchandise_value`) và `total_amount` (`buyer_total_amount`).

Nếu áp dụng `COALESCE(..., 0)` cho phí sàn TikTok khi hợp nhất lên tầng Intermediate/Core/Marts:
1. Kế toán hoặc Dashboard sẽ hiểu nhầm rằng TikTok miễn 100% phí sàn.
2. Khi tính `take_rate = SUM(total_platform_fees) / SUM(buyer_total_amount)` toàn công ty, mẫu số bị phình to bởi doanh số TikTok trong khi tử số bằng `0`, kéo tụt giả tạo tỷ lệ phí sàn thực tế.

## 2. Quyết định (Decision)

1. **Tuyệt đối giữ `NULL` cho phí sàn và `net_payout_amount` của TikTok (R1):**
   - Trong `int_orders_unified`, `fct_orders` và `mart_fee_breakdown`, `commission_fee`, `service_fee`, `transaction_fee`, `total_platform_fees`, `net_payout_amount` và `take_rate` của TikTok **bắt buộc để `NULL`**.
2. **Gắn cờ minh bạch `has_platform_fee_data` trên `dim_channel`:**
   - `shopee`: `has_platform_fee_data = TRUE`
   - `tiktok`: `has_platform_fee_data = FALSE`
   - Tầng Mart (`mart_fee_breakdown`) kiểm tra cờ `has_platform_fee_data` khi tổng hợp để chắc chắn không có phép `SUM` nào vô tình trả về `0` cho TikTok.
3. **Chuẩn hóa chỉ tiêu báo cáo theo năng lực dữ liệu từng sàn:**
   - Shopee báo cáo đầy đủ tới `net_payout_amount` (`escrow_amount`) và `take_rate`.
   - TikTok báo cáo minh bạch tới `net_merchandise_value_non_cancelled` (`sub_total`) và ghi chú rõ trên Dashboard.

## 3. Hệ quả (Consequences)
- Mọi phép tính `AVG(take_rate)` hoặc `SUM(total_platform_fees)` theo kênh đều phản ánh đúng bản chất dữ liệu thật, không bị sai lệch do ép `NULL` thành `0`.
- Bất kỳ ai đọc `mart_fee_breakdown` đều thấy rõ ranh giới dữ liệu giữa hai sàn qua `has_platform_fee_data`.
