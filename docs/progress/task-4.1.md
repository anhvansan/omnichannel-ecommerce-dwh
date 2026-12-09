# Progress — Task 4.1: Financial Marts (`mart_fee_breakdown` & `mart_discount_funding`)

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-09

## Acceptance Criteria (AC) Output

```text
$ dbt build -s marts --project-dir dbt_ecom --profiles-dir dbt_ecom
Finished running 4 table models, 17 data tests in 13.61s.
Done. PASS=21 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=21
```

## Đối soát `buyer_total_amount` & Số đơn với `fct_orders`
- `fct_orders`: `104,977` đơn · `18,857,959,342` VND
- `mart_fee_breakdown`: `104,977` đơn · `18,857,959,342` VND (**khớp 100%**)
- `mart_discount_funding`: `104,977` đơn · `18,857,959,342` VND (**khớp 100%**)

## Số liệu Q1 & Q2 (Xác nhận giữ nguyên `NULL` phí TikTok)
- **Q1 (`mart_fee_breakdown`):**
  - Shopee (`16,072` đơn không hủy): `gmv_non_cancelled = 4,564,853,362` · `total_platform_fees = 1,386,318,231` · `net_payout_amount = 3,609,192,545` · `take_rate = 31.65%`
  - TikTok (`71,996` đơn không hủy): `gmv_non_cancelled = 17,553,543,193` · `net_merch_non_cancelled = 11,773,536,707` · `total_platform_fees = NULL` · `net_payout_amount = NULL` · `take_rate = NULL`
- **Q2 (`mart_discount_funding`):**
  - Shopee: `seller_discount = 1,566,911,777` (**61.62%**) vs `platform_discount = 975,786,123` (**38.38%**)
  - TikTok: `seller_discount = 5,303,407,221` (**52.89%**) vs `platform_discount = 4,723,286,249` (**47.11%**)
