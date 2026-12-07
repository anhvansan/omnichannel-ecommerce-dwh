# Progress — Task 1.2: Python Batch Extractor (Watermark), Validation & GCS Raw Parquet

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-07

## Acceptance Criteria (AC) Output

```text
$ ruff check .
All checks passed!

$ pytest tests/unit/test_validator.py -v
5 passed in 1.42s

$ python -m src.extract.sqlserver_extractor --source all --mode full
[shopee_orders] mode=full extract_date=2026-12-07 extracted=25546 valid=25546 rejected=0 parts=2 duration=9.15s
[tiktok_orders] mode=full extract_date=2026-12-07 extracted=102000 valid=102000 rejected=0 parts=6 duration=38.75s
Metadata uploaded: gs://ecom-dwh-raw-2026-van/ops/extract_metadata/run_2026-12-07.json
```

## Ghi chú triển khai
- **Schema nguồn nguyên bản:** Đọc metadata từ `INFORMATION_SCHEMA.COLUMNS` của `vietnam_ecommerce.shopee_orders` (84 cột) và `vietnam_ecommerce.tiktok_orders` (71 cột), xây dựng `pyarrow.Schema` tường minh (`decimal128`, `int64`, `timestamp("us")`, `string`), bao gồm 3 cột `nvarchar` timestamp của TikTok (`shipped_time`, `completed_time`, `auto_cancel_time`).
- **Idempotency theo ngày:** Trước khi ghi `part_000.parquet` cho `raw/<source>/extract_date=YYYY-MM-DD/` và `rejected/<source>/extract_date=YYYY-MM-DD/`, xóa các blob cũ của cùng ngày đó; chạy lại 2 lần liên tiếp cho kết quả đồng nhất (25,546 dòng Shopee, 102,000 dòng TikTok).
- **DLQ (`rejected/`):** Các dòng thiếu trường bắt buộc hoặc lỗi parse timestamp được tách sang `rejected/<source>/extract_date=YYYY-MM-DD/rejected_rows.jsonl` kèm lý do chi tiết.
