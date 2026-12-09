# ADR-003: Thiết kế Star Schema tách `fct_orders` và `fct_order_items` chống Fan-out Trap

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-09
- **Liên quan:** Epic 3 (Task 3.2)

## 1. Bối cảnh (Context)

Trong dữ liệu gốc (`shopee_orders` và `tiktok_orders`), một đơn hàng có nhiều món sẽ xuất hiện trên nhiều dòng (item-level grain), nhưng các cột tiền cấp đơn (`buyer_total_amount`, `escrow_amount`, `commission_fee`, `total_amount`, `sub_total`...) bị lặp lại nguyên vẹn ở mọi dòng món (đã chứng minh với `varies = 0` tại ADR-002). Nếu đặt chung tất cả vào một bảng Fact duy nhất ở grain dòng món, bất kỳ phép `SUM()` hoặc `JOIN` nào cũng gây ra **Fan-out Trap** (nhân đôi/nhân ba doanh thu và phí sàn).

## 2. Quyết định (Decision)

Áp dụng mô hình **Kimball Star Schema** với 2 bảng Fact ở 2 grain tách biệt và 5 bảng Dimension chuẩn hóa:

1. **`fct_orders` (Grain: 1 dòng = 1 đơn hàng duy nhất — `order_sk`):**
   - Chứa toàn bộ cột tiền **cấp đơn** (lấy 1 lần từ dòng đại diện) và các chỉ số **tổng hợp cấp món** (`item_line_count`, `total_quantity`, `total_returned_quantity`, `items_original_amount`).
   - Mọi báo cáo doanh thu (`GMV`, `net_payout_amount`), phí sàn, giảm giá cấp đơn, SLA giao hàng và tỷ lệ hủy/hoàn **bắt buộc** truy vấn từ `fct_orders`.
2. **`fct_order_items` (Grain: 1 dòng = 1 dòng món trong đơn — `order_item_sk`):**
   - Chỉ chứa thông tin SKU (`product_sk`), số lượng (`quantity`, `returned_quantity`) và đơn giá/giảm giá cấp món (`item_original_price`, `item_sale_price`, `item_seller_discount`, `item_platform_discount`).
   - Liên kết về `fct_orders` qua khóa ngoại `order_sk`.
3. **Conformed Dimensions:** `dim_channel`, `dim_shop`, `dim_carrier`, `dim_product`, `dim_date` (`2026-01-01` – `2026-12-31`).

## 3. Hệ quả (Consequences)
- Triệt tiêu hoàn toàn nguy cơ đếm trùng tiền cấp đơn khi phân tích theo SKU.
- Cho phép đối soát chéo (Q5) giữa `fct_orders` và `fct_order_items` (so sánh `total_quantity` với `SUM(quantity)`).
