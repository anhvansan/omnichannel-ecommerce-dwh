# Epic 7 — Bài học & Trọng tâm Kỹ thuật: Serving Dashboard, Executive Memo & Portfolio AE

> **Phạm vi:** Task 7.1 – Task 7.3 (`src/dashboard/*`, `docs/executive_insight_memo.md`, `README.md`, `docs/lessons/interview_prep.md`)

---

## 1. FinOps & Caching trên Streamlit Dashboard (`bq_client.py`)
- **Đọc trực tiếp từ tầng Marts:** Dashboard chỉ truy vấn 5 bảng tổng hợp sẵn ở `ecom_marts` (mỗi bảng chỉ từ 7 đến ~1,100 dòng) thay vì quét lại bảng Fact/Raw.
- **Caching 2 lớp:** `@st.cache_resource` giữ kết nối BigQuery singleton và `@st.cache_data(ttl=3600)` lưu cache DataFrame trong 1 giờ, giúp thao tác F5 hay chuyển trang không phát sinh thêm truy vấn BigQuery.
- **Hiển thị trung thực `NULL` (ADR-004):** Chuyển đổi `Decimal` sang `float` nhưng bảo toàn `NaN`/`NULL` cho phí sàn TikTok, hiển thị rõ `NULL (Không có dữ liệu)` trên KPI card thay vì để `0`.

## 2. Truyền đạt Insight & Kỷ luật Minh bạch (Executive Memo & README)
- Một Analytics Engineer giỏi không chỉ dựng model sạch mà phải truyền đạt rõ **giới hạn dữ liệu** để người ra quyết định không hiểu sai:
  1. Dữ liệu đã bị mask (`order_sn`/`order_id`/khách hàng) ➔ không phân tích Cohort/LTV.
  2. TikTok thiếu phí sàn (`NULL`) và thiếu 93.22% `delivery_sla_time`.
  3. Cơ chế Late-Arriving Update `MERGE` được kiểm chứng bằng bản ghi giả lập trên dev (Lab L4).
