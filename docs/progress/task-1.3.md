# Progress — Task 1.3: BigQuery Raw Loader (Idempotent & Partitioned)

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-07

## Acceptance Criteria (AC) Output

```text
$ ruff check .
All checks passed!

--- Run 1 ---
[shopee_orders] table=omnichannel-ecom-dwh.ecom_raw.raw_shopee_orders partition=create_time rows=25546 duration=14.59s
[tiktok_orders] table=omnichannel-ecommerce-dwh/ecom_raw.raw_tiktok_orders partition=created_time rows=102000 duration=6.77s

--- Run 2 (Idempotency) ---
[shopee_orders] table=omnichannel-ecom-dwh.ecom_raw.raw_shopee_orders partition=create_time rows=25546 duration=6.56s
[tiktok_orders] table=omnichannel-ecom-dwh.ecom_raw.raw_tiktok_orders partition=created_time rows=102000 duration=6.59s
```
*(Chú thích: dòng thứ 2 ở Run 1 trong terminal là `table=omnichannel-ecom-dwh.ecom_raw.raw_tiktok_orders`).*

## Kiểm chứng Metadata trên BigQuery
- `ecom_raw.raw_shopee_orders`: `num_rows=25546`, `partition_type=DAY`, `partition_field=create_time`, `clustering=['shop_id', 'order_status']`, `cols=84`
- `ecom_raw.raw_tiktok_orders`: `num_rows=102000`, `partition_type=DAY`, `partition_field=created_time`, `clustering=['shop_name', 'order_status']`, `cols=71`
