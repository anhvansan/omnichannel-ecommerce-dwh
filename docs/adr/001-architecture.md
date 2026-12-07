# ADR-001: Kiến trúc GCS + BigQuery + dbt-bigquery thay vì Spark/Kafka & Vai trò Immutable Snapshot

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-07
- **Liên quan:** Epic 1 (Task 1.1)

## 1. Bối cảnh (Context)

Hệ thống cần hợp nhất dữ liệu đơn hàng đa kênh từ **Shopee** và **TikTok Shop** đang lưu trữ dưới dạng 2 bảng phẳng trên SQL Server (tổng cộng ~127.5k dòng: 25,546 dòng Shopee + 102,000 dòng TikTok, tổng 155 cột). Dữ liệu có đặc thù:
- Lệch grain (cấp đơn vs cấp món), đồng bộ trùng lặp nhiều món, cột timestamp dạng chuỗi (`nvarchar`) trên TikTok dễ lỗi ép kiểu.
- Cần hỗ trợ chạy lại (replay/backfill), xử lý cập nhật muộn (late-arriving updates), và đối soát tài chính chặt chẽ (Q1–Q5).

## 2. Quyết định (Decision)

Chọn kiến trúc **Batch ELT hiện đại**:
- **SQL Server (Read-only)** ➔ **Python Batch Extractor** (Watermark + Validation)
- ➔ **Google Cloud Storage (GCS)** lưu Parquet snapshot (`raw/`) và dòng lỗi (`rejected/` DLQ)
- ➔ **BigQuery** (Partitioned & Clustered Warehouse với 5 datasets: `ecom_raw`, `ecom_staging`, `ecom_intermediate`, `ecom_core`, `ecom_marts` tại `asia-southeast1`)
- ➔ **dbt-bigquery** (Staging ➔ Intermediate ➔ Star Schema Core ➔ Business Marts + Incremental Merge + Data Quality Tests)
- ➔ **Airflow** (Simulated Daily Incremental) & **Streamlit** (Dashboard).

## 3. Lý do không chọn Spark / Kafka

1. **Quy mô dữ liệu (~127.5k dòng):** Với dung lượng vài chục MB, Spark hoặc Kafka là **over-engineering**. Chi phí vận hành cluster (Dataproc/EMR, Kafka brokers), quản lý JVM/memory tuning và độ phức tạp phát triển vượt xa lợi ích mang lại.
2. **Tối ưu chi phí & tốc độ phát triển (FinOps):** BigQuery serverless kết hợp dbt-bigquery cho phép xử lý toàn bộ 127.5k dòng trong vài giây với chi phí gần như bằng 0 (nằm gọn trong free tier / chi phí tối thiểu), không tốn tiền duy trì cluster 24/7.
3. **Trọng tâm Analytics Engineering (AE):** Bài toán cốt lõi của dự án nằm ở Entity Resolution, Dimensional Modeling (chống Fan-out), Reconciliation và Data Quality Testing — những thế mạnh tuyệt đối của **dbt + SQL trên BigQuery**.

## 4. Vai trò Immutable Snapshot của GCS

Tầng **GCS (`raw/<source>/extract_date=YYYY-MM-DD/*.parquet`)** đóng vai trò là **Immutable Raw Snapshot (bản chụp bất biến)**:
- **Độc lập với nguồn:** Nếu SQL Server nguồn thay đổi dữ liệu, bị ghi đè hoặc ngừng truy cập, toàn bộ pipeline từ tầng `ecom_raw` trở đi vẫn có thể **replay / backfill** độc lập từ GCS.
- **Audit & Truy vết (Lineage):** Lưu trữ nguyên trạng dữ liệu tại thời điểm trích xuất dưới dạng Parquet có schema tường minh (`pyarrow`).
- **Cách ly lỗi (DLQ):** Các dòng hỏng (ví dụ lỗi ép kiểu timestamp `nvarchar` của TikTok) được đẩy sang `rejected/*.jsonl` kèm lý do thay vì làm chết pipeline.
