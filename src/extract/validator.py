"""Row-level contract validation and safe timestamp parsing for source extracts."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pandas as pd

REQUIRED_COLUMNS: dict[str, list[str]] = {
    "shopee_orders": [
        "pkId",
        "user_id",
        "shop_id",
        "order_sn",
        "order_status",
        "create_time",
        "buyer_total_amount",
        "synced_at",
    ],
    "tiktok_orders": [
        "pkId",
        "user_id",
        "order_id",
        "order_status",
        "created_time",
        "updated_time",
        "total_amount",
        "sub_total",
        "order_original_price",
        "row_idx",
    ],
}

STRING_TIMESTAMP_COLUMNS: dict[str, list[str]] = {
    "shopee_orders": [],
    "tiktok_orders": ["shipped_time", "completed_time", "auto_cancel_time"],
}


def _is_missing(value: Any) -> bool:
    """Return True if value is null, NaN/NaT, or a blank string."""
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    if isinstance(value, str) and value.strip() == "":
        return True
    return False


def _to_json_safe(value: Any) -> Any:
    """Convert Python/pandas scalar values into JSON-serializable equivalents."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    return value


def safe_parse_timestamp(value: Any) -> tuple[pd.Timestamp | None, bool]:
    """Safely parse a timestamp value without raising on malformed strings.

    Returns:
        (parsed_timestamp, is_valid). Blank/null values are valid and return (None, True).
    """
    if _is_missing(value):
        return None, True

    candidate = value.strip() if isinstance(value, str) else value
    if isinstance(candidate, str) and candidate.isdigit():
        num = int(candidate)
        unit = "ms" if len(candidate) >= 13 else "s"
        try:
            ts = pd.to_datetime(num, unit=unit, utc=False, errors="raise")
            return pd.Timestamp(ts), True
        except (ValueError, TypeError, OverflowError):
            return None, False

    try:
        ts = pd.to_datetime(candidate, utc=False, errors="raise")
        if pd.isna(ts):
            return None, True
        return pd.Timestamp(ts), True
    except (ValueError, TypeError, OverflowError):
        return None, False


def validate_chunk(
    df: pd.DataFrame,
    source: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Validate required fields and safely parse string timestamp columns.

    Invalid rows are removed from the returned DataFrame and returned in
    `rejected_rows` with explicit failure reasons for DLQ storage.
    """
    if source not in REQUIRED_COLUMNS:
        raise ValueError(f"Unsupported source '{source}'. Expected one of {list(REQUIRED_COLUMNS)}")

    required_cols = REQUIRED_COLUMNS[source]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Source '{source}' is missing required columns: {missing_cols}")

    ts_cols = [col for col in STRING_TIMESTAMP_COLUMNS[source] if col in df.columns]

    if df.empty:
        clean_empty = df.copy()
        return clean_empty, []

    valid_mask: list[bool] = []
    rejected_rows: list[dict[str, Any]] = []
    parsed_ts_data: dict[str, list[pd.Timestamp | None]] = {col: [] for col in ts_cols}

    records = df.to_dict(orient="records")
    for row in records:
        reasons: list[str] = []
        for col in required_cols:
            if _is_missing(row.get(col)):
                reasons.append(f"missing_required:{col}")

        row_parsed_ts: dict[str, pd.Timestamp | None] = {}
        for col in ts_cols:
            parsed_val, ok = safe_parse_timestamp(row.get(col))
            if not ok:
                reasons.append(f"invalid_timestamp:{col}")
            else:
                row_parsed_ts[col] = parsed_val

        if reasons:
            valid_mask.append(False)
            rejected_rows.append(
                {
                    "source": source,
                    "reason": ";".join(reasons),
                    "row": {k: _to_json_safe(v) for k, v in row.items()},
                }
            )
        else:
            valid_mask.append(True)
            for col in ts_cols:
                parsed_ts_data[col].append(row_parsed_ts[col])

    valid_df = df.loc[valid_mask].copy().reset_index(drop=True)
    for col in ts_cols:
        valid_df[col] = pd.Series(parsed_ts_data[col], dtype="object")

    return valid_df, rejected_rows
