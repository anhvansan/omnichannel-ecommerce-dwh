# Epic 4 — Bài học & Trọng tâm Kỹ thuật: Business Marts & Bất đối xứng Dữ liệu

> **Phạm vi:** Task 4.1 – Task 4.2 (`ecom_core ➔ ecom_marts`)
> **Tài liệu liên quan:** [ADR-004](file:///d:/omnichannel-ecommerce-dwh/docs/adr/004-asymmetric-channel-metrics.md)

---

## 1. Xử lý Bất đối xứng Dữ liệu Đa kênh (`NULL` vs `0`) — Q1 (Task 4.1)
- **Nguyên tắc vàng (R1 / ADR-004):** TikTok Shop thiếu hoàn toàn các cột phí sàn và `escrow_amount`. Trong `mart_fee_breakdown`, chúng ta dùng cờ `dim_channel.has_platform_fee_data` để đảm bảo phí sàn (`commission_fee`, `service_fee`, `transaction_fee`, `total_platform_fees`), `net_payout_amount` và `take_rate` của TikTok **luôn là `NULL`** (tuyệt đối không ép về `0`), tránh kéo tụt giả tạo tỷ lệ `take_rate` (Shopee thực tế là **31.65%**).
- **Minh bạch năng lực dữ liệu:** TikTok báo cáo tới `net_merchandise_value_non_cancelled` (`sub_total` = **11.77 tỷ VND** trên 71,996 đơn không hủy), trong khi Shopee báo cáo đầy đủ tới `net_payout_amount` (**3.61 tỷ VND**).

## 2. Cơ cấu Tài trợ Giảm giá (`mart_discount_funding`) — Q2
- Tách bạch rõ `product_*_discount` vs `voucher_or_ship_*_discount` cho cả Seller và Platform:
  - Trên **Shopee**, Shop tự tài trợ **61.62%** tổng tiền giảm giá (1.57 tỷ vs 0.98 tỷ của sàn).
  - Trên **TikTok**, mức trợ giá cân bằng hơn đáng kể: Shop chịu **52.89%** (5.30 tỷ) vs TikTok trợ giá **47.11%** (4.72 tỷ).

## 3. Vận hành SLA & Tỷ lệ Hủy/Hoàn (`mart_sla`, `mart_cancel_return`) — Q3 & Q4 (Task 4.2)
- **Mẫu số đánh giá SLA (Q3):** Chỉ tính trên tập đơn có đủ điều kiện đánh giá (`is_ship_sla_breached IS NOT NULL`, loại đơn hủy sớm hoặc thiếu mốc SLA). Shopee có tỷ lệ trễ giao hàng (ship SLA breach) **4.25%**, cao hơn nhiều so với TikTok (**0.08%**).
- **Chuẩn hóa lý do hủy (Q4):** Giá trị `NULL` hoặc chuỗi rỗng ở `cancel_reason` / `cancel_by` được chuẩn hóa về `'Unknown / Not Provided'`. Tỷ lệ hủy thực tế là **18.49%** trên Shopee (cộng **0.12%** hoàn) và **15.56%** trên TikTok, khớp hoàn toàn nhận định profiling ban đầu (~18% và ~16%).
- **Đối soát xuyên tầng (Q5 preview):** Tổng `buyer_total_amount` và số lượng đơn (`104,977` đơn · `18,857,959,342` VND) trên tất cả các bảng Mart khớp **100%** với `fct_orders`.
