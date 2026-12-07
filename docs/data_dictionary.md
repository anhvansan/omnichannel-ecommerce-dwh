# Data Dictionary & Money Column Grain Classification

> Nguồn chuẩn xác định Grain và phân loại cột tiền cho tầng Staging (`ecom_staging`), Core (`ecom_core`) và Marts (`ecom_marts`), dựa trên kết quả khảo sát BigQuery `ecom_raw` tại [ADR-002](file:///d:/omnichannel-ecommerce-dwh/docs/adr/002-entity-resolution-and-dedup.md).

---

## 1. Quy ước Grain (R5)

| Bảng đích | Grain (1 dòng đại diện cho) | Khóa chính | Lưu ý chống Fan-out |
| :--- | :--- | :--- | :--- |
| `fct_orders` | **1 đơn hàng duy nhất** (`channel` × `order_sk`) | `order_sk` | Chứa toàn bộ cột tiền **cấp đơn**. Mọi chỉ số GMV, phí sàn, escrow, giảm giá cấp đơn, SLA và tỷ lệ hủy/hoàn **bắt buộc** tính trên bảng này. |
| `fct_order_items` | **1 dòng món trong đơn** | `order_item_sk` | Chứa thông tin SKU, `quantity`, `returned_quantity` và các cột tiền **cấp món**. **Cấm** cộng thẳng cột cấp đơn trên bảng này. |

---

## 2. Phân loại cột tiền: Shopee (`raw_shopee_orders`)

Khảo sát trên **4,422** đơn nhiều món (`is_primary_row = '0'`):

| Cột nguồn | Kiểu chuẩn (`BigQuery`) | Grain thực tế | Số đơn biến thiên (`varies`) | Đưa vào bảng Core | Ghi chú nghiệp vụ |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `buyer_total_amount` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Tổng tiền người mua thanh toán (thành phần khóa `order_sk`) |
| `total_order_value` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | GMV Shopee (`total_order_value`) |
| `escrow_amount` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Tiền thực nhận về ví Shop sau phí (`net_payout_amount`) |
| `commission_fee` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Phí cố định / hoa hồng sàn Shopee |
| `service_fee` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Phí dịch vụ (Freeship Xtra, Voucher Xtra...) |
| `transaction_fee` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Phí thanh toán |
| `seller_discount` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Giảm giá sản phẩm do Shop chịu |
| `shopee_discount` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Trợ giá sản phẩm do Shopee chịu |
| `voucher_from_seller` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Voucher Shop phát hành |
| `voucher_from_shopee` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Voucher Shopee trợ giá |
| `actual_shipping_fee` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Phí vận chuyển thực tế |
| `estimated_shipping_fee` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Phí vận chuyển ước tính |
| `return_shipping_fee` | `NUMERIC` | **Order-level** | 0 / 4,422 | `fct_orders` | Phí vận chuyển trả hàng |
| `original_price` | `NUMERIC` | **Item-level** | 3,321 / 4,422 | `fct_order_items` | Đơn giá niêm yết của từng món (`SUM(original_price * quantity)` khi đối chiếu) |
| `model_discounted_price` | `NUMERIC` | **Item-level** | 2,505 / 4,422 | `fct_order_items` | Đơn giá sau giảm của từng phân loại hàng (`model`) |

---

## 3. Phân loại cột tiền: TikTok Shop (`raw_tiktok_orders`)

Khảo sát trên **18,781** đơn nhiều món (`row_idx > 1`):

| Cột nguồn | Kiểu chuẩn (`BigQuery`) | Grain thực tế | Số đơn biến thiên (`varies`) | Đưa vào bảng Core | Ghi chú nghiệp vụ |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `total_amount` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Tổng tiền thanh toán đơn (thành phần khóa `order_sk`) |
| `sub_total` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Giá trị hàng hóa ròng sau giảm giá (`net_merchandise_value`, Q1 TikTok) |
| `order_original_price` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | GMV TikTok (`order_original_price`) |
| `seller_discount` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Giảm giá sản phẩm do Shop chịu |
| `platform_discount` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Giảm giá sản phẩm do TikTok trợ giá |
| `shipping_fee` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Phí vận chuyển người mua trả |
| `original_shipping_fee` | `NUMERIC` | **Order-level** | 3 / 18,781 | `fct_orders` | Phí vận chuyển gốc (lệch 3 nhóm va chạm/sync; lấy theo dòng đại diện) |
| `shipping_seller_discount` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Hỗ trợ phí ship từ Shop |
| `shipping_platform_discount` | `NUMERIC` | **Order-level** | 3 / 18,781 | `fct_orders` | Hỗ trợ phí ship từ TikTok (lệch 3 nhóm va chạm/sync; lấy theo dòng đại diện) |
| `tax_amount` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Tổng thuế cấp đơn |
| `product_tax` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Thuế sản phẩm |
| `shipping_tax` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Thuế vận chuyển |
| `small_order_fee` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Phụ phí đơn nhỏ |
| `retail_delivery_fee` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Phí giao hàng bán lẻ |
| `insurance_fee` | `NUMERIC` | **Order-level** | 0 / 18,781 | `fct_orders` | Phí bảo hiểm vận chuyển |
| `item_sale_price` | `NUMERIC` | **Item-level** | 10,293 / 18,781 | `fct_order_items` | Giá bán thực tế từng món |
| `item_original_price` | `NUMERIC` | **Item-level** | 9,790 / 18,781 | `fct_order_items` | Giá gốc từng món |
| `item_platform_disc` | `NUMERIC` | **Item-level** | 6,777 / 18,781 | `fct_order_items` | Giảm giá từ sàn phân bổ theo món |
| `item_seller_disc` | `NUMERIC` | **Item-level** | 10,052 / 18,781 | `fct_order_items` | Giảm giá từ Shop phân bổ theo món |

> **Lưu ý R1 (Asymmetry):** TikTok Shop **không có** `commission_fee`, `service_fee`, `transaction_fee`, `escrow_amount`. Ở các bảng hợp nhất (`fct_orders`, `mart_fee_breakdown`), các cột phí sàn và `net_payout_amount` của TikTok **bắt buộc để `NULL`** (tuyệt đối không ép thành `0`).
