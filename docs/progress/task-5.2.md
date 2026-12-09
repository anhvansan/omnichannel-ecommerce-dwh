# Progress — Task 5.2: GitHub Actions CI (`sqlfluff`, `ruff`, `pytest`, `dbt parse`)

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-09

## Acceptance Criteria (AC) Output

```text
$ ruff check .
All checks passed!

$ pytest tests/unit/ -v
5 passed in 1.31s

$ dbt parse --project-dir dbt_ecom --profiles-dir dbt_ecom --target ci
Performance info: dbt_ecom\target\perf_info.json
(Exit code 0 — không cần file GCP credentials thật)
```

## Deliverable
- [.github/workflows/ci.yml](file:///d:/omnichannel-ecommerce-dwh/.github/workflows/ci.yml)
- Target `ci` trong [dbt_ecom/profiles.yml](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/profiles.yml) và default `GCP_PROJECT_ID` trong [dbt_ecom/models/staging/sources.yml](file:///d:/omnichannel-ecommerce-dwh/dbt_ecom/models/staging/sources.yml).
