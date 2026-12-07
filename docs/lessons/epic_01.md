# Epic 1 — Bài học & Trọng tâm Kỹ thuật: Hạ tầng, Extract & Raw Snapshot

> **Phạm vi:** Task 1.1 – Task 1.3 (`SQL Server ➔ GCS Parquet ➔ BigQuery ecom_raw`)
> **Liên kết kiến trúc:** [ADR-001](file:///d:/omnichannel-ecommerce-dwh/docs/adr/001-architecture.md)

---

## 1. Kiến trúc Batch ELT & Vai trò Immutable Snapshot của GCS (Task 1.1)
- **Tránh over-engineering:** Với ~127.5k dòng (25,546 dòng Shopee + 102,000 dòng TikTok), chọn **GCS + BigQuery + dbt-bigquery** thay vì Spark/Kafka giúp chi phí vận hành gần như bằng 0 và tập trung tối đa vào Modeling / Reconciliation.
- **Immutable Snapshot trên GCS:** Mọi dữ liệu trích xuất từ SQL Server đều dừng ở `gs://<bucket>/raw/<source>/extract_date=YYYY-MM-DD/*.parquet`. Khi SQL Server nguồn thay đổi hoặc ngừng truy cập, toàn bộ warehouse có thể **replay / backfill** độc lập từ GCS mà không phụ thuộc nguồn.
- **Kỷ luật bảo mật (R4):** `.gitignore` chặn tuyệt đối `.env`, `secrets/`, `*.parquet`, `*.csv`, `dbt_ecom/target/`. Thông tin kết nối thật chỉ tồn tại ở local/runtime.

## 2. Batch Extraction, Watermark & Xử lý Bẫy Schema Nguồn (Task 1.2)
- **Đọc theo lô (`chunksize`):** Dùng `cursor.fetchmany(chunksize)` thay vì `pd.read_sql` trên toàn bảng để kiểm soát RAM và bảo toàn kiểu `Decimal` / `datetime2` chính xác từ `pyodbc`.
- **Watermark lọc tăng trưởng (Incremental):**
  - Shopee: `COALESCE(update_time, synced_at, create_time)`
  - TikTok: `updated_time`
- **Bẫy cột toàn `NULL` & Kiểu `nvarchar` bẩn (K4):**
  - Trên `tiktok_orders`, 3 cột `shipped_time`, `completed_time`, `auto_cancel_time` có kiểu `nvarchar` và hiện toàn `NULL`. Nếu để `pandas`/`pyarrow` tự suy luận schema, cột toàn `NULL` sẽ bị ép thành kiểu `null` hoặc `float64`, gây lỗi khi load BigQuery hoặc xung đột schema giữa các batch.
  - **Giải pháp:** Truy vấn `INFORMATION_SCHEMA.COLUMNS` của `vietnam_ecommerce` để dựng `pyarrow.Schema` tường minh (`decimal128`, `int64`, `timestamp("us")`, `string`) và ép 3 cột chuỗi thời gian của TikTok sang `timestamp("us")`.
- **Cách ly lỗi sang DLQ (`rejected/`):** Thay vì `raise` làm chết cả batch, các dòng thiếu trường bắt buộc hoặc lỗi parse timestamp được ghi ra `rejected/<source>/extract_date=YYYY-MM-DD/rejected_rows.jsonl` kèm lý do chi tiết.
- **Idempotency theo ngày tại GCS:** Trước khi ghi `part_000.parquet` cho một `extract_date`, xóa sạch blob cũ dưới prefix `raw/<source>/extract_date=<date>/` để tránh rác từ lần chạy trước.

## 3. BigQuery Batch Load Job, Partitioning & Idempotency (Task 1.3)
- **Miễn phí nạp liệu:** `LoadJobConfig` với `SourceFormat.PARQUET` chạy dưới dạng BigQuery Batch Load Job (không tốn phí streaming insert).
- **Partitioning & Clustering chuẩn FinOps:**
  - `ecom_raw.raw_shopee_orders`: `DAY` partition theo `create_time`, cluster theo `['shop_id', 'order_status']`.
  - `ecom_raw.raw_tiktok_orders`: `DAY` partition theo `created_time`, cluster theo `['shop_name', 'order_status']`.
  - Giúp các truy vấn lọc ngày ở tầng Staging/Intermediate cắt giảm tối đa bytes scanned.
- **Idempotent Load:**
  - Chế độ `full`: dùng `WRITE_TRUNCATE` để thay thế toàn bộ bảng đích một cách nguyên tử (atomic).
  - Chế độ `incremental`: nạp vào bảng staging tạm `_tmp_*`, mở BigQuery `BEGIN TRANSACTION` để `DELETE` các `pkId` trùng và `INSERT` toàn bộ từ bảng tạm, sau đó xóa bảng tạm (`DELETE + INSERT` an toàn ngay cả khi `pkId` nguồn có bản ghi trùng sync, tránh lỗi `MERGE` match nhiều dòng).
