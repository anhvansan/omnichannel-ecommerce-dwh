# Omnichannel E-commerce Orders Data Warehouse (Shopee + TikTok Shop)

> **Analytics Engineering Portfolio Project** — Hợp nhất dữ liệu đơn hàng đa kênh từ dữ liệu thô bị masking, lệch grain, đồng bộ trùng lặp và bất đối xứng cấu trúc thành một **Single Source of Truth** trên **GCS + BigQuery + dbt-bigquery + GitHub Actions + Streamlit**.

---

## 1. Business Context & 5 Câu hỏi Trọng tâm (Q1 – Q5)

Một nhà bán hàng đa kênh tại Việt Nam đồng bộ đơn hàng từ **Shopee** (`25,546` dòng, `84` cột) và **TikTok Shop** (`102,000` dòng, `71` cột) về SQL Server dưới dạng 2 bảng phẳng tách biệt. Dự án giải quyết bài toán chuẩn hóa dữ liệu để trả lời 5 câu hỏi vận hành & tài chính:

1. **Q1 — Doanh thu thực nhận sau phí sàn mỗi kênh?** (`mart_fee_breakdown`)
2. **Q2 — Ai chịu tiền giảm giá: Shop hay Sàn?** (`mart_discount_funding`)
3. **Q3 — Tỉ lệ giao trễ SLA theo kênh & đơn vị vận chuyển?** (`mart_sla`)
4. **Q4 — Tỉ lệ hủy/hoàn đơn và nguyên nhân chính?** (`mart_cancel_return`)
5. **Q5 — Số liệu giữa các tầng và phương trình tài chính có khớp nhau không?** (`mart_data_quality_reconciliation`)

### Giới hạn dữ liệu (Data Limitations — Minh bạch 100%)

- **ID bị Masking:** `order_sn`, `order_id` và thông tin khách hàng đã bị mask ➔ không phân tích Cohort/LTV khách hàng; sử dụng khóa thay thế bất biến `order_sk`.
- **Bất đối xứng phí sàn:** TikTok không có cột phí sàn và `escrow_amount` ➔ giữ nguyên **`NULL`** (tuyệt đối không ép về `0`).
- **Thiếu mốc Delivery SLA TikTok:** **93.22%** (`79,478 / 85,259`) đơn TikTok bị `delivery_sla_time IS NULL`; chỉ **3,117** đơn (`3.66%`) đủ điều kiện đánh giá.
- **Kiểm chứng Late-Arriving Updates:** Dữ liệu nguồn chỉ lưu trạng thái cuối; cơ chế `MERGE` cập nhật trạng thái đơn cũ (Lab L4) được kiểm chứng bằng **bản ghi giả lập trên môi trường dev**.

---

## 2. Kiến trúc Hệ thống (Architecture)

```mermaid
flowchart LR
    SQL[(SQL Server<br/>vietnam_ecommerce<br/>127,546 rows)] -->|Python Batch Extractor<br/>Watermark + PyArrow Schema| GCS[(GCS Immutable Snapshot<br/>raw/*.parquet + rejected/*.jsonl)]
    GCS -->|BigQuery Batch Load<br/>Free + Partitioned| RAW[ecom_raw<br/>raw_shopee_orders<br/>raw_tiktok_orders]
    RAW -->|dbt Staging<br/>DENSE_RANK + SHA256 order_sk| STG[ecom_staging<br/>stg_shopee_orders<br/>stg_tiktok_orders]
    STG -->|dbt Intermediate<br/>status_mapping + ROW_NUMBER| INT[ecom_intermediate<br/>int_orders_unified<br/>int_order_items_unified]
    INT -->|dbt Core<br/>Incremental MERGE| CORE[ecom_core<br/>fct_orders · fct_order_items<br/>5 dim_* tables]
    CORE -->|dbt Marts| MARTS[ecom_marts<br/>Q1-Q5 Business Marts]
    MARTS -->|st.cache_data ttl=3600| ST[Streamlit Dashboard<br/>4 Pages]
    GHA[GitHub Actions<br/>CI + Daily Schedule/Backfill] --> RAW
    GHA --> MARTS
```

---

## 3. Các Bài toán Dữ liệu Khó đã Giải quyết (AE Highlights)

1. **Entity Resolution bằng Khóa Bất Biến (`order_sk`):**
   - Do `order_sn`/`order_id` bị mask, `order_sk` được tạo bằng `SHA256(channel | user_id | created_ts | total_amount)` — **tuyệt đối không** đưa cột biến thiên (`package_number` 0.99% NULL, `tracking_number` 14.94% NULL, `order_status`) vào khóa.
   - Đo va chạm thật trên BigQuery: **2** ca trên Shopee (`0.010%`, 0 ca ở đơn 0₫) và **3** ca trên TikTok (`0.0035%`), được xử lý triệt để bằng `ROW_NUMBER()` khi gom về `fct_orders`.
2. **Phân loại cột tiền & Chống Fan-out Trap ([Data Dictionary](docs/data_dictionary.md)):**
   - Khảo sát trên `4,422` đơn nhiều món Shopee và `18,781` đơn nhiều món TikTok để tách rạch ròi cột cấp đơn (`varies = 0`, chỉ tính trên `fct_orders`) vs cột cấp món (`fct_order_items`).
3. **Multi-item Deduplication & Bẫy Sampling `row_idx`:**
   - Shopee có đơn sync trùng 2 lần ➔ dùng `QUALIFY DENSE_RANK() OVER (PARTITION BY order_sk ORDER BY synced_at DESC) = 1` ở Staging để giữ trọn mọi món (không dùng `ROW_NUMBER() = 1` làm rơi món thứ 2, 3).
   - TikTok không lọc `row_idx = 1` (vì sẽ đánh rơi ~6,206 đơn bị sampling mất dòng đầu).
4. **Incremental `MERGE` cho Late-Arriving Updates:**
   - Kết hợp 3 lớp bảo vệ: (1) lọc watermark theo `order_updated_at`, (2) **lookback window 3 ngày** chống out-of-order arrival, và (3) **không đặt `incremental_predicates`** trên `order_created_date` để cập nhật xuyên về các partition Q4/2025 (`min_date = 2025-10-31`).

---

## 4. Kết quả Thực tế (Q1 – Q5) & Data Quality

| Nhóm      | Chỉ tiêu đo trên BigQuery `ecom_marts`                        |                 Shopee                  |                            TikTok Shop                             |
| :-------- | :------------------------------------------------------------ | :-------------------------------------: | :----------------------------------------------------------------: |
| **Scale** | Tổng đơn hàng duy nhất (`fct_orders`)                         |                `19,718`                 |                              `85,259`                              |
| **Q1**    | GMV đơn không hủy                                             |            `4,564,853,362 ₫`            |                         `17,553,543,193 ₫`                         |
| **Q1**    | Doanh thu hàng ròng / Thực nhận (`escrow`)                    | `3,609,192,545 ₫` (`Take Rate: 31.65%`) |                 `11,773,536,707 ₫` (`Fees: NULL`)                  |
| **Q2**    | Tỷ trọng giảm giá (**Shop vs Sàn**)                           |          `61.62%` vs `38.38%`           |                        `52.89%` vs `47.11%`                        |
| **Q3**    | Ship SLA Breach Rate                                          |        `4.25%` (`674 / 15,871`)         |                      `0.08%` (`58 / 71,668`)                       |
| **Q4**    | Cancel Rate / Return Rate                                     |           `18.49%` / `0.12%`            |                         `15.56%` / `0.00%`                         |
| **Q5**    | Đối soát `fct_orders` vs `marts` (`buyer_total_amount`)       |           `100%` (`diff = 0`)           |                        `100%` (`diff = 0`)                         |
| **Q5**    | Kiểm thử tài chính (`dbt test`: **74 PASS, 1 WARN, 0 ERROR**) |    Escrow khớp ±1₫: `4.23%` (`WARN`)    | `total_amount` equation: **`100%`** (`sub_total` strict: `98.79%`) |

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
- **Tài liệu AE:** [Executive Insight Memo](docs/executive_insight_memo.md) · [Data Dictionary](docs/data_dictionary.md)
