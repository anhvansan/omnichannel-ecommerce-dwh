# Epic 2 — Bài học & Trọng tâm Kỹ thuật: Entity Resolution, Deduplication & Staging

> **Phạm vi:** Task 2.1 – Task 2.2 (`ecom_raw ➔ ecom_staging`)
> **Tài liệu liên quan:** [ADR-002](file:///d:/omnichannel-ecommerce-dwh/docs/adr/002-entity-resolution-and-dedup.md), [Data Dictionary](file:///d:/omnichannel-ecommerce-dwh/docs/data_dictionary.md)

---

## 1. Entity Resolution bằng Khóa Bất Biến (`order_sk`)
- **Mất khóa chính tự nhiên do Masking:** `order_sn` (Shopee) chỉ còn 35 giá trị distinct, `order_id` (TikTok) chỉ còn 386 giá trị distinct, `pkId` thay đổi theo lần sync.
- **Nguyên tắc bất biến (R5 / ADR-002):** Khóa đơn `order_sk` chỉ được cấu thành từ các cột **không thay đổi trong suốt vòng đời đơn hàng**:
  - Shopee: `SHA256('shopee|' || user_id || '|' || create_time || '|' || buyer_total_amount)` (19,718 đơn; va chạm thật = **2** / 0.010%; đơn 0đ = **0** va chạm).
  - TikTok: `SHA256('tiktok|' || user_id || '|' || created_time || '|' || total_amount)` (85,259 đơn; va chạm thật cùng `updated_time` + `row_idx` = **3** / 0.0035%).
- **Tuyệt đối tránh bẫy cột vận chuyển:** `package_number` (Shopee: 0.99% NULL) và `tracking_number` (TikTok: 14.94% NULL) sinh ra sau khi tạo đơn; đưa vào khóa sẽ làm đơn đổi `order_sk` khi cập nhật mã vận đơn, gây lỗi `MERGE` incremental.

## 2. Phân loại cột tiền: Chống Fan-out Trap (Task 2.1)
- Khảo sát trên 4,422 đơn nhiều món Shopee và 18,781 đơn nhiều món TikTok chứng minh:
  - Các cột tiền tổng đơn (`buyer_total_amount`, `total_order_value`, `escrow_amount`, `commission_fee`, `service_fee`, `transaction_fee`, `total_amount`, `sub_total`, `order_original_price`, các discount cấp đơn...) có `varies = 0` ➔ lặp lại trên mọi dòng món ➔ **Cấp đơn**, chỉ được tính ở `fct_orders`.
  - Các cột đơn giá/giảm giá từng SKU (`original_price`, `model_discounted_price`, `item_sale_price`, `item_original_price`, `item_platform_disc`, `item_seller_disc`) thuộc **Cấp món** (`fct_order_items`).

## 3. Multi-item Deduplication & Bẫy Sampling `row_idx` (Task 2.2)
- **Dùng `DENSE_RANK()`, không dùng `ROW_NUMBER() = 1` ở tầng Staging:**
  - Một đơn có 3 món bị sync 2 lần (6 dòng raw) nếu dùng `ROW_NUMBER() OVER (PARTITION BY order_sk ORDER BY synced_at DESC) = 1` sẽ mất oan món thứ 2 và 3.
  - `QUALIFY DENSE_RANK() OVER (PARTITION BY order_sk ORDER BY synced_at DESC) = 1` giữ trọn bộ cả 3 món của lần sync mới nhất (25,546 raw ➔ 25,395 staging Shopee; 102,000 raw ➔ 101,822 staging TikTok).
- **Không lọc `row_idx = 1` trên TikTok:** Bỏ rơi ~6,206 đơn bị sampling mất dòng đầu.
- **Chuyển giao tầng Core (`fct_orders`):** Khi gom từ item grain về order grain, tầng Core bắt buộc dùng `ROW_NUMBER() = 1` để chọn đúng 1 dòng đại diện và xử lý nốt 2 ca va chạm Shopee + 3 ca va chạm TikTok.
