# Bộ câu hỏi Phỏng vấn Analytics Engineer (AE) thực chiến — Omnichannel E-commerce DWH

1. **Tại sao chọn GCS + BigQuery + dbt cho ~127.5k dòng thay vì Spark/Kafka?**
   - Quy mô ~127.5k dòng nằm gọn trong BigQuery serverless với chi phí gần như 0. Dùng Spark/Kafka là over-engineering (ADR-001). GCS giữ vai trò **immutable snapshot** giúp replay/backfill độc lập với SQL Server nguồn.
2. **Khóa chính `order_sn`/`order_id` bị mask thì làm sao Entity Resolution?**
   - Dùng `SHA256` trên bộ cột **bất biến** từ lúc tạo đơn (`channel | user_id | created_ts | total_amount`). Tuyệt đối không đưa `tracking_number` (14.94% NULL) hay `package_number` (0.99% NULL) vào khóa để tránh đơn đổi `order_sk` khi cập nhật mã vận đơn (ADR-002).
3. **Tại sao không dùng `ROW_NUMBER() = 1` theo `order_sk` ở tầng Staging Shopee?**
   - Vì một đơn nhiều món bị sync 2 lần có 6 dòng; `ROW_NUMBER() = 1` sẽ xóa nhầm món thứ 2, 3. Phải dùng `DENSE_RANK() OVER (PARTITION BY order_sk ORDER BY synced_at DESC) = 1` ở Staging, rồi mới dùng `ROW_NUMBER()` ở `fct_orders` để xử lý 2 ca va chạm Shopee + 3 ca va chạm TikTok.
4. **Bẫy sampling `row_idx` trên TikTok là gì và xử lý ra sao?**
   - Chỉ có 79,053 dòng `row_idx = 1` trong khi thực tế có 85,259 đơn (thiếu ~6,206 đơn). Do đó không lọc `row_idx = 1`, mà chọn dòng đại diện bằng `ROW_NUMBER() OVER (PARTITION BY order_sk ORDER BY row_idx ASC, updated_time DESC) = 1`.
5. **Làm sao chứng minh cột tiền nào là cấp đơn vs cấp món để chống Fan-out Trap?**
   - Đếm `COUNT(DISTINCT col) > 1` trên các đơn nhiều món (4,422 đơn Shopee; 18,781 đơn TikTok). Các cột `varies = 0` (`escrow_amount`, `commission_fee`, `total_amount`, `sub_total`...) là cấp đơn, chỉ được đặt và tính tổng trên `fct_orders` (ADR-003).
6. **Xử lý thế nào khi TikTok không có phí sàn và `escrow_amount`?**
   - Giữ nguyên **`NULL`** (tuyệt đối không `COALESCE(..., 0)`) và gắn cờ `dim_channel.has_platform_fee_data` để không kéo tụt giả tạo `take_rate` toàn công ty (ADR-004).
7. **Làm sao xử lý Late-Arriving Updates (đơn tạo Q4/2025 cập nhật trong 2026)?**
   - Kết hợp 3 cơ chế ở ADR-005: `incremental_strategy='merge'` theo `order_sk`, lọc watermark theo `order_updated_at` kèm **lookback window 3 ngày**, và **không đặt `incremental_predicates`** trên `order_created_date`.
8. **Tại sao `assert_tiktok_price_equation` đặt `severity: error` còn `assert_shopee_escrow_reconciliation` đặt `severity: warn`?**
   - 100% (85,259/85,259) đơn TikTok thỏa phương trình cấp đơn `total_amount` nên sai lệch là lỗi dữ liệu thật (`error`). Còn Shopee `escrow_amount` chịu tác động của biến số ẩn (trợ giá ship, hoàn 1 phần), chỉ khớp 4.23% trong ±1₫ nên đặt `warn` để giám sát (ADR-006).
9. **Vì sao trong 1.21% đơn TikTok thì `gmv - seller_discount - platform_discount != sub_total`?**
   - Một số voucher/xu của sàn TikTok được khấu trừ **sau `sub_total`** nên `sub_total` chỉ trừ `seller_discount`, trong khi `total_amount = gmv - seller_discount - platform_discount + shipping_fee` khớp 100%.
10. **Tại sao `dim_date` phải bắt đầu từ `2025-10-01` thay vì `2026-01-01`?**
    - Nhờ `relationships` test trên `fct_orders.order_created_date` đã phát hiện 289 đơn tạo từ Q4/2025 (`min_date = 2025-10-31`) có cập nhật trong 2026.
11. **Vì sao thay Docker Airflow bằng GitHub Actions ở Epic 6?**
    - Với ~127.5k dòng và 3 job tuần tự (`load_raw` ➔ `dbt_build` ➔ `dbt_test`), GitHub Actions đáp ứng cron + backfill `workflow_dispatch` ở chi phí hạ tầng bằng 0 (ADR-007).
12. **Làm sao tối ưu chi phí BigQuery cho Dashboard Streamlit?**
    - Dashboard chỉ đọc từ 5 bảng nhỏ đã tổng hợp sẵn ở `ecom_marts` và bọc truy vấn bằng `@st.cache_data(ttl=3600)` nên F5 nhiều lần không tốn thêm lượt query BigQuery.
