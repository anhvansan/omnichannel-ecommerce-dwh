# Omnichannel E-commerce Orders Data Warehouse (Shopee + TikTok Shop)

> **Analytics Engineering Portfolio Project** — Hợp nhất dữ liệu đơn hàng đa kênh từ dữ liệu thô bị masking, lệch grain, đồng bộ trùng lặp và bất đối xứng cấu trúc thành **Single Source of Truth** trên **GCS + BigQuery + dbt-bigquery + GitHub Actions + Streamlit**.

---

## 1. Business Context & 5 Câu hỏi Trọng tâm (Q1 – Q5)

Một nhà bán hàng đa kênh tại Việt Nam đồng bộ đơn hàng từ **Shopee** (`25,546` dòng, `84` cột) và **TikTok Shop** (`102,000` dòng, `71` cột) về SQL Server dưới dạng 2 bảng phẳng tách biệt. Dự án xây dựng Data Warehouse chuẩn Kimball và tầng kiểm định tài chính tự động để trả lời 5 câu hỏi vận hành & kế toán:

1. **Q1 — Doanh thu thực nhận sau phí sàn mỗi kênh?** (`mart_fee_breakdown`)
2. **Q2 — Ai chịu tiền giảm giá: Shop hay Sàn?** (`mart_discount_funding`)
3. **Q3 — Tỷ lệ giao trễ SLA theo kênh & đơn vị vận chuyển?** (`mart_sla`)
4. **Q4 — Tỷ lệ hủy/hoàn đơn và nguyên nhân chính?** (`mart_cancel_return`)
5. **Q5 — Số liệu giữa các tầng và phương trình tài chính có khớp nhau không?** (`mart_data_quality_reconciliation`)

### Giới hạn dữ liệu (Data Limitations — Minh bạch 100%)
- **ID bị Masking:** `order_sn`, `order_id` và thông tin khách hàng đã bị mask tại nguồn ➔ không phân tích Cohort/LTV khách hàng; sử dụng khóa thay thế bất biến `order_sk`.
- **Bất đối xứng phí sàn:** TikTok Shop thiếu hoàn toàn các cột phí sàn và `escrow_amount` ➔ giữ nguyên **`NULL`** (tuyệt đối không ép về `0`, xem [ADR-004](docs/adr/004-asymmetric-channel-metrics.md)).
- **Thiếu mốc Delivery SLA TikTok:** **93.22%** (`79,478 / 85,259`) đơn TikTok bị `delivery_sla_time IS NULL`; chỉ **3,117** đơn (`3.66%`) đủ điều kiện đánh giá SLA giao tới tay khách.
- **Kiểm chứng Late-Arriving Updates:** Dữ liệu nguồn chỉ lưu trạng thái cuối; cơ chế `MERGE` cập nhật trạng thái đơn cũ (Lab L4) được kiểm chứng bằng **bản ghi giả lập trên môi trường dev** (xem [Task 6.1](docs/progress/task-6.1.md)).

---

## 2. Kiến trúc Hệ thống (Architecture)

![System Architecture](docs/assets/architecture.svg)

Pipeline đi theo mô hình **Batch ELT gọn nhẹ**:
- **SQL Server (`vietnam_ecommerce`) ➔ Python Batch Extractor:** Đọc theo chunk (`cursor.fetchmany`), ép schema tường minh bằng `pyarrow.Schema` (tránh lỗi cột toàn `NULL` như `shipped_time`/`completed_time`/`auto_cancel_time` của TikTok) và cách ly dòng lỗi sang `rejected/*.jsonl` (DLQ).
- **GCS Immutable Snapshot (`raw/`):** Lưu bản chụp Parquet bất biến theo `extract_date` giúp toàn bộ warehouse có thể replay/backfill độc lập ngay cả khi SQL Server thay đổi hoặc ngừng truy cập.
- **BigQuery + dbt-bigquery + GitHub Actions + Streamlit:** Với quy mô **127,546** dòng thô, chọn **BigQuery Serverless + dbt** thay cho Spark/Kafka ([ADR-001](docs/adr/001-architecture.md)) và **GitHub Actions** (`schedule` + `workflow_dispatch` theo `run_date`) thay cho Docker Airflow ([ADR-007](docs/adr/007-github-actions-orchestration.md)) để loại bỏ hoàn toàn chi phí hạ tầng luôn bật.

![CI GitHub Actions](<docs/assets/CI Github Actions.png>)

---

## 3. Data Modeling & Analytics Engineering (dbt-bigquery)

### 3.1 Kiến trúc phân tầng Warehouse
- **Raw (`ecom_raw`):** Nạp nguyên trạng từ GCS Parquet qua BigQuery Batch Load Job (partition theo `create_time` / `created_time`), đảm bảo idempotent khi load lại.
- **Staging (`ecom_staging`):** Làm sạch, chuẩn hóa `snake_case`, ép kiểu `NUMERIC`/`TIMESTAMP`, dựng khóa bất biến `order_sk` và khử trùng lặp đa món bằng `DENSE_RANK()`.
- **Intermediate (`ecom_intermediate`):** Ánh xạ 15 trạng thái gốc (8 Shopee + 7 TikTok) qua seed `status_mapping` về 7 `unified_order_status`, xử lý nốt va chạm khóa đơn bằng `ROW_NUMBER()` và tách riêng 2 grain (đơn vs món).
- **Core Star Schema (`ecom_core`):** 5 bảng Dimension + 2 bảng Fact incremental `MERGE` tách rạch ròi grain đơn hàng và grain dòng món để triệt tiêu Fan-out Trap.
- **Business & DQ Marts (`ecom_marts`):** 4 bảng Mart trả lời Q1–Q4 và 1 bảng `mart_data_quality_reconciliation` tổng hợp Q5 phục vụ trực tiếp cho Streamlit Dashboard.

### 3.2 Sơ đồ Multi-Grain Star Schema (ERD)

![Multi-Grain Star Schema ERD](docs/assets/star_schema_erd.svg)

### 3.3 Warehouse Model & Grain Blueprint (`16 Models · 1 Seed`)

| Layer | Model / Seed | Grain (`1 row = ?`) | Materialization / Partitioning | Modeling Pattern & Business Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Seed** | `status_mapping` | `1 raw_order_status × channel_code` (15 dòng) | `table` (`ecom_intermediate`) | Conformed status mapping chuẩn hóa 8 trạng thái Shopee + 7 trạng thái TikTok về 7 `unified_order_status`. |
| **Staging** | `stg_shopee_orders` | `1 order item` trong lần `synced_at` mới nhất (25,395 dòng) | `view` (`ecom_staging`) | Ép kiểu `NUMERIC`/`TIMESTAMP`, dựng `order_sk` + `order_item_sk`, dedup bằng `DENSE_RANK() = 1`. |
| **Staging** | `stg_tiktok_orders` | `1 order item` trong lần `updated_time` mới nhất (101,822 dòng) | `view` (`ecom_staging`) | Parse an toàn `nvarchar` timestamps, không lọc `row_idx = 1`, dedup bằng `DENSE_RANK() = 1`. |
| **Intermediate** | `int_orders_unified` | `1 unique order (order_sk)` (104,977 dòng) | `view` (`ecom_intermediate`) | Hợp nhất 2 sàn ở cấp đơn, xử lý va chạm khóa bằng `ROW_NUMBER()`, giữ `NULL` phí TikTok, tính cờ SLA. |
| **Intermediate** | `int_order_items_unified` | `1 order item (order_item_sk)` (127,217 dòng) | `view` (`ecom_intermediate`) | Hợp nhất thuộc tính SKU và cột tiền cấp món của 2 sàn, khóa ngoại trỏ về `order_sk`. |
| **Core (Dim)** | `dim_channel` | `1 sales channel (channel_code)` (2 dòng) | `table` (`ecom_core`) | Định nghĩa kênh và cờ `has_platform_fee_data` quản trị bất đối xứng dữ liệu. |
| **Core (Dim)** | `dim_shop` | `1 unique shop × channel (shop_sk)` (20 dòng) | `table` (`ecom_core`) | Dimension gian hàng đa kênh sinh bằng `SHA256(channel_code \| shop_id)`. |
| **Core (Dim)** | `dim_carrier` | `1 carrier × channel (carrier_sk)` (23 dòng) | `table` (`ecom_core`) | Dimension đơn vị vận chuyển phục vụ đánh giá SLA Q3. |
| **Core (Dim)** | `dim_product` | `1 unique SKU × channel (product_sk)` (721 dòng) | `table` (`ecom_core`) | Dimension sản phẩm/SKU cho bảng Fact cấp món. |
| **Core (Dim)** | `dim_date` | `1 calendar day` (`2025-10-01`–`2026-12-31`, 457 dòng) | `table` (`ecom_core`) | Bao phủ cả 289 đơn tạo từ Q4/2025 cập nhật trong 2026. |
| **Core (Fact)** | `fct_orders` | `1 unique order (order_sk)` (104,977 dòng) | `incremental (merge)` · Partition: `order_created_date` · Cluster: `channel_code, unified_order_status` | Chứa toàn bộ tiền cấp đơn (lấy 1 lần) & tổng hợp cấp món; nguồn chuẩn duy nhất tính Q1–Q4. |
| **Core (Fact)** | `fct_order_items` | `1 order item (order_item_sk)` (127,217 dòng) | `incremental (merge)` · Partition: `order_created_date` · Cluster: `channel_code, product_sk` | Chi tiết cấp SKU/số lượng; liên kết `fct_orders` qua `order_sk`. |
| **Marts (Q1)** | `mart_fee_breakdown` | `1 order_month × channel × shop_name` (101 dòng) | `table` (`ecom_marts`) | Doanh thu không hủy, cơ cấu 3 phí Shopee, `net_payout_amount`, `take_rate`; phí TikTok giữ `NULL`. |
| **Marts (Q2)** | `mart_discount_funding` | `1 order_month × channel × shop_name` (101 dòng) | `table` (`ecom_marts`) | So sánh giảm giá sản phẩm/voucher/ship do Shop chịu vs Sàn trợ giá và `seller_funding_share`. |
| **Marts (Q3)** | `mart_sla` | `1 order_month × channel × shipping_carrier` (134 dòng) | `table` (`ecom_marts`) | Tỷ lệ trễ Ship/Delivery SLA và thời gian chuẩn bị hàng trung bình (`avg_hours_to_ship`). |
| **Marts (Q4)** | `mart_cancel_return` | `1 order_month × channel × shop × status × reason × cancel_by` (1,067 dòng) | `table` (`ecom_marts`) | Tỷ lệ hủy/hoàn, GMV thất thoát và chuẩn hóa lý do hủy (`Unknown / Not Provided`). |
| **Marts (Q5)** | `mart_data_quality_reconciliation` | `1 check_name × channel_code` (7 dòng) | `table` (`ecom_marts`) | Bảng tổng hợp đối soát số đơn, tổng tiền, phương trình TikTok, Shopee Escrow và SLA completeness. |

### 3.4 4 Quyết định Kỹ thuật Cốt lõi (Key AE Decisions) & Data Quality Gate
1. **Entity Resolution bằng Khóa Bất Biến (`order_sk`) & Multi-item Deduplication ([ADR-002](docs/adr/002-entity-resolution-and-dedup.md)):**
   - Do `order_sn`/`order_id` bị mask, `order_sk` được dựng bằng `SHA256(channel | user_id | created_ts | total_amount)` — loại trừ hoàn toàn cột biến thiên (`package_number` 0.99% NULL, `tracking_number` 14.94% NULL).
   - Ở Staging dùng `QUALIFY DENSE_RANK() = 1` giữ đủ các món của lần sync mới nhất (không dùng `ROW_NUMBER()` làm rơi món thứ 2, 3) và không lọc `row_idx = 1` trên TikTok (tránh mất ~6,206 đơn bị sampling). Ở Intermediate dùng `ROW_NUMBER()` xử lý dứt điểm 2 ca va chạm Shopee (`0.010%`) và 3 ca va chạm TikTok (`0.0035%`).
2. **Multi-Grain Separation & Anti Fan-out Trap ([ADR-003](docs/adr/003-star-schema-and-fanout-prevention.md), [ADR-004](docs/adr/004-asymmetric-channel-metrics.md)):**
   - Khảo sát trực tiếp trên `4,422` đơn nhiều món Shopee và `18,781` đơn nhiều món TikTok để tách cột tiền cấp đơn (`fct_orders`) khỏi cột tiền cấp món (`fct_order_items`), đồng thời giữ nguyên `NULL` cho phí sàn TikTok.
3. **Incremental `MERGE` cho Late-Arriving Updates ([ADR-005](docs/adr/005-incremental-merge-late-arriving.md)):**
   - Bảo vệ 3 lớp: lọc watermark theo `order_updated_at`, áp dụng **3-day Lookback Window** (`TIMESTAMP_SUB(..., INTERVAL 3 DAY)`) chống out-of-order arrival, và **không đặt `incremental_predicates`** trên `order_created_date` để BigQuery cập nhật xuyên về cả các đơn Q4/2025 (`min_date = 2025-10-31`).
4. **Data Quality & Financial Reconciliation Gate (`75 Tests: 74 PASS · 1 WARN · 0 ERROR` — [ADR-006](docs/adr/006-reconciliation-error-vs-warn.md)):**
   - **72 Generic Schema Tests:** `unique`, `not_null`, `accepted_values`, `relationships` xuyên suốt từ Staging ➔ Core ➔ Marts.
   - **3 Singular Tests chuyên sâu:**
     - `assert_order_count_reconcile` (`severity: error`): Đối soát 100% số đơn duy nhất giữa `stg_*` và `fct_orders` (`diff = 0`).
     - `assert_tiktok_price_equation` (`severity: error`): Kiểm chứng 100% (`85,259 / 85,259`) đơn TikTok thỏa `order_original_price - seller_discount - platform_discount + shipping_fee = total_amount`.
     - `assert_shopee_escrow_reconciliation` (`severity: warn`): Giám sát chênh lệch `escrow_amount` Shopee (`680 / 16,072 = 4.23%` khớp trong ±1₫; `15,392` đơn lệch do trợ giá ship/hoàn tiền 1 phần được cảnh báo ở mức `WARN`).

---

## 4. Kết quả Thực tế (Q1 – Q5) & BI Dashboard Showcase

| Nhóm | Chỉ tiêu đo trên BigQuery `ecom_marts` | Shopee | TikTok Shop |
| :--- | :--- | :---: | :---: |
| **Scale** | Tổng đơn hàng duy nhất (`fct_orders`) | `19,718` | `85,259` |
| **Q1** | GMV đơn không hủy | `4,564,853,362 ₫` | `17,553,543,193 ₫` |
| **Q1** | Doanh thu hàng ròng / Thực nhận (`escrow`) | `3,609,192,545 ₫` (`Take Rate: 31.65%`) | `11,773,536,707 ₫` (`Fees: NULL`) |
| **Q2** | Tỷ trọng giảm giá (**Shop vs Sàn**) | `61.62%` vs `38.38%` | `52.89%` vs `47.11%` |
| **Q3** | Ship SLA Breach Rate | `4.25%` (`674 / 15,871`) | `0.08%` (`58 / 71,668`) |
| **Q4** | Cancel Rate / Return Rate | `18.49%` / `0.12%` | `15.56%` / `0.00%` |
| **Q5** | Đối soát `fct_orders` vs `marts` (`buyer_total_amount`) | `100%` (`diff = 0`) | `100%` (`diff = 0`) |
| **Q5** | Kiểm thử tài chính (`dbt test`: **74 PASS, 1 WARN, 0 ERROR**) | Escrow khớp ±1₫: `4.23%` (`WARN`) | `total_amount` equation: **`100%`** (`sub_total` strict: `98.79%`) |

### Streamlit Analytics Dashboard (4 Pages)

- **Trang 1 — Executive Overview:** Theo dõi tổng số đơn (`104,977`), tổng thanh toán (`18.86 tỷ ₫`), xu hướng đơn hàng/GMV theo tháng và bộ lọc tương tác theo kênh/tháng.
![Executive Overview](<docs/assets/Executive Overview.png>)

- **Trang 2 — Revenue, Platform Fees & Discount Funding (Q1 & Q2):** Waterfall bóc tách 3 loại phí Shopee (`Take Rate 31.65%`), giữ nguyên `N/A` cho phí TikTok và biểu đồ 100% Stacked Bar tỷ trọng giảm giá Shop vs Sàn.
![Revenue, Fees & Discounts Q1-Q2](<docs/assets/Revenue, Fees & Discounts Q1-Q2.png>)

- **Trang 3 — Fulfillment SLA & Cancel/Return Analysis (Q3 & Q4):** So sánh tỷ lệ trễ SLA theo ĐVVC và Top 10 lý do hủy/hoàn đơn (rút gọn nhãn 30 ký tự kèm hover tooltip đầy đủ).
![SLA & CancelReturn Q3-Q4](<docs/assets/SLA & CancelReturn Q3-Q4.png>)

- **Trang 4 — Data Quality & Financial Reconciliation (Q5):** Hiển thị trạng thái đối soát xuyên tầng, tỷ lệ khớp phương trình TikTok, cảnh báo Shopee Escrow và độ đầy đủ mốc Delivery SLA.
![Data Quality & Recon Q5](<docs/assets/Data Quality & Recon Q5.png>)

---

## 5. Hướng dẫn chạy nhanh (Quickstart)

```bash
# 1. Cài dependencies & kiểm tra kết nối
pip install -e ".[dev,dashboard]" dbt-bigquery
cp .env.example .env   # điền thông tin SQL Server & GCP, đặt SA JSON vào secrets/gcp-sa.json
python scripts/check_connections.py

# 2. Extract SQL Server -> GCS Parquet & Load -> BigQuery Raw
python -m src.extract.sqlserver_extractor --source all --mode full
python -m src.load.bq_loader --source all --mode full --date 2026-12-07

# 3. Build & Test toàn bộ mô hình dbt (Staging -> Intermediate -> Core -> Marts)
dbt seed --project-dir dbt_ecom --profiles-dir dbt_ecom
dbt run --project-dir dbt_ecom --profiles-dir dbt_ecom
dbt test --project-dir dbt_ecom --profiles-dir dbt_ecom

# 4. Chạy Streamlit Dashboard
streamlit run src/dashboard/app.py
```

---

## 6. Tài liệu Kiến trúc & Nhật ký Dự án
- **ADRs:** [ADR-001](docs/adr/001-architecture.md) · [ADR-002](docs/adr/002-entity-resolution-and-dedup.md) · [ADR-003](docs/adr/003-star-schema-and-fanout-prevention.md) · [ADR-004](docs/adr/004-asymmetric-channel-metrics.md) · [ADR-005](docs/adr/005-incremental-merge-late-arriving.md) · [ADR-006](docs/adr/006-reconciliation-error-vs-warn.md) · [ADR-007](docs/adr/007-github-actions-orchestration.md)
- **Tài liệu AE:** [Executive Insight Memo](docs/executive_insight_memo.md) · [Data Dictionary](docs/data_dictionary.md) · [Code Map](docs/code_map.md) · [Interview Prep](docs/lessons/interview_prep.md)
