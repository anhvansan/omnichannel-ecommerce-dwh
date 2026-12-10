# Executive Insight Memo — Omnichannel E-commerce Orders (Shopee + TikTok Shop)

- **Đối tượng:** Finance Lead, Fulfillment & Ops Manager
- **Nguồn sự thật duy nhất:** `ecom_marts` (`mart_fee_breakdown`, `mart_discount_funding`, `mart_sla`, `mart_cancel_return`, `mart_data_quality_reconciliation`)
- **Phạm vi dữ liệu:** `104,977` đơn hàng duy nhất (`19,718` Shopee + `85,259` TikTok Shop), tổng thanh toán người mua `18,857,959,342 VND` (`~18.86 tỷ ₫`).

---

## 1. Tóm tắt điều hành (Executive Summary — Q1 đến Q5)

| Câu hỏi | Kết luận chính từ BigQuery `ecom_marts` | Hành động đề xuất |
| :--- | :--- | :--- |
| **Q1 — Doanh thu thực nhận & Phí sàn** | **Shopee:** `16,072` đơn không hủy đạt GMV `4.56 tỷ ₫`, phí sàn `1.39 tỷ ₫` (**Take Rate = `31.65%`**), thực nhận về ví (`escrow_amount`) **`3.61 tỷ ₫`**.<br>**TikTok:** `71,996` đơn không hủy đạt GMV `17.55 tỷ ₫`, doanh thu hàng ròng (`sub_total`) **`11.77 tỷ ₫`**. Thiếu dữ liệu phí sàn nên `total_platform_fees` và `net_payout_amount` giữ nguyên **`NULL`**. | Bổ sung export bảng quyết toán phí từ TikTok Seller Center nếu muốn tính biên lợi nhuận ròng theo kênh. |
| **Q2 — Ai chịu tiền giảm giá?** | **Shopee:** Shop tự tài trợ **`61.62%`** (`1.57 tỷ ₫`) vs Sàn **`38.38%`** (`0.98 tỷ ₫`).<br>**TikTok:** Shop chịu **`52.89%`** (`5.30 tỷ ₫`) vs Sàn trợ giá **`47.11%`** (`4.72 tỷ ₫`). | Tận dụng đòn bẩy đồng tài trợ cao hơn trên TikTok (~47% từ sàn) và rà soát lại các chương trình voucher Shop trên Shopee. |
| **Q3 — Tỷ lệ trễ SLA giao hàng** | **Shopee** có tỷ lệ trễ Ship SLA **`4.25%`** (`674 / 15,871` đơn đủ điều kiện) — cao gấp ~53 lần **TikTok** (**`0.08%`**, `58 / 71,668`). | Kiểm tra quy trình bàn giao cho ĐVVC trên Shopee (đặc biệt các khung giờ cắt đơn trước `ship_by_date`). |
| **Q4 — Tỷ lệ hủy & hoàn đơn** | **Shopee:** Tỷ lệ hủy **`18.49%`** (`3,646` đơn) + hoàn **`0.12%`** (`24` đơn).<br>**TikTok:** Tỷ lệ hủy **`15.56%`** (`13,263` đơn), hoàn **`0.00%`**. | Theo dõi nhóm đơn hủy chưa có lý do chi tiết và tối ưu khâu xác nhận đơn COD / thời gian chuẩn bị hàng trên Shopee. |
| **Q5 — Đối soát & Độ tin cậy** | Khớp **`100%`** số đơn (`104,977`) và tổng tiền (`18.86 tỷ ₫`) giữa Core & Marts; **`100%`** đơn TikTok (`85,259/85,259`) thỏa phương trình cấp đơn (`total_amount`). Shopee escrow khớp chính xác (±1₫) chỉ đạt `4.23%` (`WARN`) do biến số trợ giá vận chuyển/hoàn 1 phần. | Sử dụng trực tiếp `mart_data_quality_reconciliation` để giám sát hằng ngày qua GitHub Actions (`74 PASS, 1 WARN, 0 ERROR`). |

---

## 2. Giới hạn dữ liệu (Data Limitations — Bắt buộc lưu ý)

1. **Dữ liệu bị Masking (R1):** Các trường định danh (`pkId`, `order_sn`, `order_id`, thông tin người mua) đã bị mask tại nguồn. Hệ thống không dùng cho phân tích Cohort/LTV khách hàng; khóa đơn `order_sk` được dựng bằng `SHA256` trên bộ cột bất biến (`user_id`, thời điểm tạo, tổng tiền đơn).
2. **Bất đối xứng phí sàn TikTok (ADR-004):** Bảng nguồn TikTok không có `commission_fee`, `service_fee`, `transaction_fee`, `escrow_amount`. Các cột này **luôn để `NULL`** (tuyệt đối không ép về `0`) để không làm sai lệch `take_rate`.
3. **Thiếu `delivery_sla_time` trên TikTok:** **93.22%** (`79,478 / 85,259`) đơn TikTok bị `delivery_sla_time IS NULL`, chỉ có **3,117** đơn (`3.66%`) đủ điều kiện đánh giá SLA giao tới tay khách (`0` đơn trễ).
4. **Sampling `row_idx` trên TikTok:** Tập nguồn có hiện tượng thiếu `row_idx = 1` trên một số đơn; tầng Staging giữ toàn bộ đơn bằng `DENSE_RANK()` theo `updated_time` thay vì lọc `row_idx = 1`.
5. **Kiểm chứng Late-Arriving Updates:** Dữ liệu nguồn chỉ lưu trạng thái cuối của đơn hàng, vì vậy cơ chế `MERGE` cập nhật trạng thái đơn cũ (Lab L4) được kiểm chứng bằng **bản ghi giả lập trên môi trường dev** (và đã khôi phục nguyên trạng sau khi test).
