# ADR-005: Chiến lược Incremental `merge` xử lý Late-Arriving Updates trong E-commerce

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-09
- **Liên quan:** Epic 3 (Task 3.2), Epic 6

## 1. Bối cảnh (Context)

Đơn hàng TMĐT có vòng đời kéo dài nhiều ngày: một đơn tạo ngày `D` (trạng thái `UNPAID` hoặc `to_ship`) có thể đến ngày `D + 3`, `D + 7` hoặc thậm chí từ Q4/2025 sang đầu 2026 mới cập nhật `COMPLETED`, `CANCELLED` hoặc `escrow_amount` / `delivered_time` (**Late-Arriving Updates**). Ngoài ra, quá trình đồng bộ API từ 2 sàn có thể đẩy dữ liệu về không đúng thứ tự thời gian (**out-of-order arrival**).

Nếu pipeline incremental lọc dữ liệu mới theo ngày tạo đơn (`order_created_date`), dùng chiến lược `append`, hoặc giới hạn partition đích khi `MERGE`, các bản cập nhật muộn sẽ bị bỏ sót hoặc tạo ra bản sao trùng lặp.

## 2. Quyết định (Decision)

Cấu hình cả `fct_orders` và `fct_order_items` sử dụng `materialized = 'incremental'`, `incremental_strategy = 'merge'`, `unique_key` bất biến (`order_sk` / `order_item_sk`), `partition_by` theo `order_created_date` với **3 cơ chế bảo vệ Late-Arriving Updates**:

1. **Lọc watermark theo `order_updated_at` (không lọc theo `order_created_date`):**
   - Mọi đơn hàng cũ vừa có biến động trạng thái/tiền tệ đều có `order_updated_at` mới, đảm bảo lọt vào tập dữ liệu cần `MERGE`.
2. **Lookback window 3 ngày (`TIMESTAMP_SUB(..., INTERVAL 3 DAY)`) chống out-of-order arrival:**
   - Thay vì chỉ lấy `>= MAX(order_updated_at)`, bộ lọc lùi lại 3 ngày để quét lại các bản ghi về trễ hoặc không theo thứ tự từ API sàn:
   ```sql
   {% if is_incremental() %}
   where order_updated_at >= timestamp_sub(
       (select coalesce(max(order_updated_at), timestamp('1970-01-01')) from {{ this }}),
       interval 3 day
   )
   {% endif %}
   ```
3. **Không đặt `incremental_predicates` giới hạn ngày tạo đơn (`order_created_date`):**
   - Dù bảng đích được partition theo `order_created_date`, chúng ta **cố ý không đặt** `incremental_predicates` cắt ngắn partition đích (ví dụ giới hạn `DBT_INTERNAL_DEST.order_created_date >= ...`). Nhờ đó, `MERGE` trên BigQuery luôn cập nhật được cả các partition cũ (như 289 đơn tạo từ Q4/2025 cập nhật sang năm 2026).

## 3. Hệ quả (Consequences)
- Khi đơn cũ cập nhật trạng thái hoặc về trễ trong cửa sổ 3 ngày, `MERGE` tự động `UPDATE` đúng dòng theo `order_sk` / `order_item_sk` mà không tạo bản ghi trùng lặp (Idempotent: chạy lại nhiều lần không làm tăng `COUNT(*)`).
- Partition theo `order_created_date` kết hợp `cluster_by` vẫn tối ưu hoàn toàn chi phí quét cho tầng Marts & Dashboard (SLO FinOps $\le 20\text{ MB}$/query).
