# Progress — Task 7.1: Streamlit Dashboard (4 Trang) & Caching

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-09

## Deliverables
- [src/dashboard/bq_client.py](file:///d:/omnichannel-ecommerce-dwh/src/dashboard/bq_client.py): Singleton BigQuery client (`@st.cache_resource`) và bộ chạy truy vấn bọc `@st.cache_data(ttl=3600)` đọc từ `src/dashboard/queries/*.sql`.
- [src/dashboard/app.py](file:///d:/omnichannel-ecommerce-dwh/src/dashboard/app.py): 4 trang (Executive Overview; Revenue, Fees & Discounts Q1–Q2; SLA & Cancel/Return Q3–Q4; Data Quality & Recon Q5) kèm banner cảnh báo giới hạn dữ liệu (TikTok phí `NULL`, `93.22%` `delivery_sla_time` `NULL`, ID mask, Lab L4 giả lập).
- [src/dashboard/queries/](file:///d:/omnichannel-ecommerce-dwh/src/dashboard/queries): `q1_fee_breakdown.sql` .. `q5_reconciliation.sql`.
