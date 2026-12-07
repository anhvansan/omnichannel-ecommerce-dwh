# ADR-002: Chiến lược Entity Resolution (Khóa bất biến), Phân loại cột tiền & Multi-item Deduplication

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-07
- **Liên quan:** Epic 2 (Task 2.1, Task 2.2), Epic 3

## 1. Bối cảnh (Context)

Dữ liệu nguồn trong `ecom_raw` (`raw_shopee_orders`: 25,546 dòng; `raw_tiktok_orders`: 102,000 dòng) bị mất khóa chính tự nhiên do masking (`order_sn` Shopee chỉ còn 35 giá trị distinct, `order_id` TikTok chỉ còn 386 giá trị distinct; `pkId` không ổn định theo thời gian/sync). Đồng thời, cả hai bảng đều ở grain dòng món (item-level), có sync trùng lặp (Shopee) và sampling mất dòng `row_idx = 1` (TikTok).

Trước khi xây dựng tầng dbt Staging, cần xác minh bằng SQL trực tiếp trên BigQuery:
1. Cột tiền nào là **cấp đơn** (lặp lại trên mọi dòng món — cấm `SUM` khi tổng hợp doanh thu) và cột nào là **cấp món** (biến thiên theo SKU).
2. Độ va chạm thực tế của khóa đơn chỉ dùng **cột bất biến**, kể cả trên nhóm đơn 0đ.
3. Tính khả dụng (tỉ lệ NULL) của `package_number` (Shopee) và `tracking_number` (TikTok).

---

## 2. Kết quả khảo sát thực tế trên BigQuery (`ecom_raw`)

### 2.1 Phân loại cột tiền cấp đơn vs cấp món

#### Shopee (`n_multi_item_orders = 4,422` đơn có `is_primary_row = '0'`)

| Cột tiền | Số đơn biến thiên (`COUNT(DISTINCT) > 1`) | Phân loại | Quy tắc tổng hợp |
| :--- | :---: | :--- | :--- |
| `escrow_amount` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `commission_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `service_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `transaction_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `seller_discount` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `shopee_discount` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `voucher_from_seller` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `voucher_from_shopee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `actual_shipping_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `estimated_shipping_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `return_shipping_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `total_order_value` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `buyer_total_amount` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `original_price` | `3,321` | **Cấp món** | Thuộc `fct_order_items` |
| `model_discounted_price` | `2,505` | **Cấp món** | Thuộc `fct_order_items` |

#### TikTok (`n_multi_item_orders = 18,781` đơn có `row_idx > 1`)

| Cột tiền | Số đơn biến thiên (`COUNT(DISTINCT) > 1`) | Phân loại | Quy tắc tổng hợp |
| :--- | :---: | :--- | :--- |
| `total_amount` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `sub_total` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `order_original_price` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `seller_discount` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `platform_discount` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `shipping_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `shipping_seller_discount` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `tax_amount` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `product_tax` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `shipping_tax` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `small_order_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `retail_delivery_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `insurance_fee` | `0` | **Cấp đơn** | Lấy 1 lần ở `fct_orders` |
| `original_shipping_fee` | `3` (0.016%) | **Cấp đơn** | Lấy 1 lần từ dòng đại diện (`row_idx` nhỏ nhất, `updated_time` mới nhất); biến thiên tại đúng 3 nhóm va chạm/sync |
| `shipping_platform_discount` | `3` (0.016%) | **Cấp đơn** | Lấy 1 lần từ dòng đại diện (`row_idx` nhỏ nhất, `updated_time` mới nhất); biến thiên tại đúng 3 nhóm va chạm/sync |
| `item_sale_price` | `10,293` | **Cấp món** | Thuộc `fct_order_items` |
| `item_original_price` | `9,790` | **Cấp món** | Thuộc `fct_order_items` |
| `item_platform_disc` | `6,777` | **Cấp món** | Thuộc `fct_order_items` |
| `item_seller_disc` | `10,052` | **Cấp món** | Thuộc `fct_order_items` |

---

### 2.2 Đo va chạm thật của khóa bất biến (kể cả nhóm đơn 0đ)

- **Shopee** — Khóa cơ sở `(user_id, create_time, buyer_total_amount)`:
  - Tổng số đơn distinct (`distinct_orders_base`): **19,718** (thêm `shop_id` vẫn là **19,718**).
  - Va chạm thật `(order_key, synced_at)` có `COUNTIF(is_primary_row = '1') > 1`: **2** (tỉ lệ **0.010%**).
  - Nhóm đơn 0đ (`buyer_total_amount = 0`, tổng **5,553** dòng): **0** va chạm thật.
  - Thêm `shop_id` vào khóa không làm giảm số va chạm (vẫn là **2**).

- **TikTok** — Khóa cơ sở `(user_id, created_time, total_amount)`:
  - Tổng số đơn distinct (`distinct_orders_base`): **85,259** (thêm `shop_name` vẫn là **85,259**).
  - Nhóm trùng theo `(order_key, row_idx)`: **107** (trong đó **80** nhóm thuộc đơn 0đ, tổng **1,056** dòng 0đ — chủ yếu do cùng 1 đơn có nhiều bản ghi sync ở các `updated_time` khác nhau).
  - Va chạm thật cùng thời điểm `(order_key, updated_time, row_idx)`: **3** (tỉ lệ **0.0035%**).
  - Thêm `shop_name` không làm giảm số va chạm (giữ nguyên **107** theo `row_idx`).

### 2.3 Tỉ lệ NULL của `package_number` và `tracking_number`

| Nguồn | Cột | Tổng dòng | Số dòng NULL / rỗng | Tỉ lệ NULL |
| :--- | :--- | :---: | :---: | :---: |
| `shopee_orders` | `package_number` | 25,546 | 254 | **0.99%** |
| `tiktok_orders` | `tracking_number` | 102,000 | 15,237 | **14.94%** |

Cả hai cột đều là thông tin vận chuyển được sinh ra **sau khi tạo đơn** (rỗng ở trạng thái chờ thanh toán/chờ xử lý hoặc đơn hủy sớm). Nếu đưa vào khóa đơn sẽ khiến cùng một đơn hàng bị đổi `order_sk` khi cập nhật mã vận đơn, làm gãy `MERGE` incremental.

---

## 3. Quyết định kiến trúc (Decision)

### 3.1 Chốt công thức `order_sk` (chỉ gồm cột bất biến)

Chấp nhận mức va chạm cực nhỏ (**0.010%** trên Shopee, **0.0035%** trên TikTok) để bảo toàn tính **bất biến** của khóa đơn trong các lần chạy Incremental MERGE:

- **Shopee `order_sk`:**
  ```sql
  TO_HEX(SHA256(CONCAT(
    'shopee|',
    user_id, '|',
    FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%E6S', create_time), '|',
    CAST(buyer_total_amount AS STRING)
  )))
  ```
- **TikTok `order_sk`:**
  ```sql
  TO_HEX(SHA256(CONCAT(
    'tiktok|',
    user_id, '|',
    FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%E6S', created_time), '|',
    CAST(total_amount AS STRING)
  )))
  ```

> **Tuyệt đối không** đưa `package_number`, `tracking_number`, `order_status`, hay `updated_time`/`synced_at` vào `order_sk`.

### 3.2 Quy tắc Multi-item Deduplication ở tầng Staging & Core

- **Shopee (`stg_shopee_orders`):**
  - Dùng `QUALIFY DENSE_RANK() OVER (PARTITION BY order_sk ORDER BY synced_at DESC) = 1` để giữ trọn bộ tất cả các dòng món của lần `synced_at` mới nhất (tránh lỗi dùng `ROW_NUMBER() = 1` làm rơi mất món thứ 2, 3).
  - Sau đó, khi gom lên `fct_orders` (Order Grain), chọn 1 dòng đại diện (`ROW_NUMBER() OVER (PARTITION BY order_sk ORDER BY CASE WHEN is_primary_row = '1' THEN 0 ELSE 1 END, synced_at DESC) = 1`) cho toàn bộ cột tiền cấp đơn.
- **TikTok (`stg_tiktok_orders`):**
  - **Không** lọc `row_idx = 1` (vì sẽ đánh mất ~6,206 đơn bị sampling mất dòng 1).
  - Dùng `QUALIFY DENSE_RANK() OVER (PARTITION BY order_sk ORDER BY updated_time DESC) = 1` để giữ trọn bộ các dòng món ở lần cập nhật `updated_time` mới nhất.
  - Khi gom lên `fct_orders` (Order Grain), chọn dòng đại diện bằng `ROW_NUMBER() OVER (PARTITION BY order_sk ORDER BY row_idx ASC, updated_time DESC) = 1`.
