SELECT
    check_name,
    channel_code,
    expected_value,
    actual_value,
    diff_value,
    match_rate_pct,
    status,
    notes
FROM `ecom_marts.mart_data_quality_reconciliation`
ORDER BY check_name, channel_code
