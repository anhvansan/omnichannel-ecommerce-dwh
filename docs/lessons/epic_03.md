# Epic 3 — Bài học & Trọng tâm Kỹ thuật: Dimensional Modeling & Incremental Merge

> **Phạm vi:** Task 3.1 – Task 3.2 (`ecom_staging ➔ ecom_intermediate ➔ ecom_core`)
> **Tài liệu liên quan:** [ADR-003](file:///d:/omnichannel-ecommerce-dwh/docs/adr/003-star-schema-and-fanout-prevention.md), [ADR-005](file:///d:/omnichannel-ecommerce-dwh/docs/adr/005-incremental-merge-late-arriving.md)

---

## 1. Conformed Status Mapping & Intermediate Layer (Task 3.1)
- **Ngôn ngữ nghiệp vụ chung:** Dùng dbt seed `status_mapping.csv` ánh xạ toàn bộ 15 trạng thái gốc (8 Shopee + 7 TikTok) về 7 `unified_order_status` (`pending_payment`, `to_ship`, `shipping`, `delivered`, `completed`, `cancelled`, `returning`) với `0` dòng bị bỏ sót.
- **Tách riêng 2 grain ngay từ Intermediate:**
  - `int_orders_unified` (104,977 dòng = 104,977 `order_sk` distinct): gom bằng `ROW_NUMBER()` để xử lý nốt 2 ca va chạm Shopee + 3 ca va chạm TikTok, lấy tiền cấp đơn 1 lần và `SUM`/`COUNT` phần tử cấp món.
  - `int_order_items_unified` (127,217 dòng = 127,217 `order_item_sk` distinct): giữ grain dòng món.
- **Tôn trọng bất đối xứng dữ liệu (R1):** Các cột phí sàn (`commission_fee`, `service_fee`, `transaction_fee`, `total_platform_fees`) và `net_payout_amount` của TikTok giữ nguyên `NULL` (tuyệt đối không ép thành `0`).

## 2. Kimball Star Schema & Chống Fan-out Trap (Task 3.2 / ADR-003)
- Tách rạch ròi **`fct_orders`** (Order Grain — 104,977 dòng) và **`fct_order_items`** (Order-Item Grain — 127,217 dòng) cùng 5 bảng Dimension (`dim_channel`, `dim_shop`, `dim_carrier`, `dim_product`, `dim_date`).
- Mọi chỉ số doanh thu, phí sàn, giảm giá cấp đơn, SLA và hủy/hoàn **chỉ** tính trên `fct_orders`, triệt tiêu hoàn toàn nguy cơ đếm trùng khi đơn có nhiều SKU.

## 3. Incremental `merge` cho Late-Arriving Updates & Bẫy `dim_date` (ADR-005)
- **3 cơ chế bảo vệ Late-Arriving Updates trên `fct_orders` & `fct_order_items`:**
  1. **Watermark theo `order_updated_at`:** Lọc theo thời điểm cập nhật thay vì ngày tạo đơn để bắt trọn đơn cũ vừa đổi trạng thái (`COMPLETED`/`CANCELLED`).
  2. **Lookback window 3 ngày (`TIMESTAMP_SUB(..., INTERVAL 3 DAY)`):** Lùi cửa sổ 3 ngày so với `MAX(order_updated_at)` để chống out-of-order arrival khi API đồng bộ về không theo thứ tự.
  3. **Không đặt `incremental_predicates` trên `order_created_date`:** Cho phép lệnh `MERGE` trên BigQuery cập nhật xuyên sang các partition cũ (như nhóm đơn Q4/2025 cập nhật vào 2026) mà không bị cắt bỏ nhầm.
- **Phát hiện thực tế khi test `relationships`:** Có **289** đơn tạo từ Q4/2025 (`min_date = 2025-10-31`) nhưng `updated_time` rơi vào đầu 2026; mở rộng `dim_date` từ `2025-10-01` đến `2026-12-31` giúp 100% test toàn vẹn khóa ngoại PASS.
- **FinOps Partitioning & Clustering:** Cả `fct_orders` và `fct_order_items` đều partition theo ngày (`order_created_date`) và cluster theo `channel_code` + `unified_order_status` / `product_sk`.
