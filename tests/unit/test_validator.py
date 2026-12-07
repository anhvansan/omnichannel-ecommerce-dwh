"""Unit tests for source validation, safe timestamp parsing, and Parquet serialization."""

from __future__ import annotations

import io
from datetime import datetime
from decimal import Decimal

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.extract.gcs_writer import build_arrow_schema, dataframe_to_parquet_bytes
from src.extract.validator import safe_parse_timestamp, validate_chunk


def _sample_tiktok_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "pkId": "pk_1",
        "user_id": "u_1",
        "order_id": "ord_1",
        "order_status": "COMPLETED",
        "created_time": datetime(2026, 5, 1, 10, 0, 0),
        "updated_time": datetime(2026, 5, 2, 10, 0, 0),
        "total_amount": Decimal("70524.00"),
        "sub_total": Decimal("70524.00"),
        "order_original_price": Decimal("85000.00"),
        "row_idx": 1,
        "shipped_time": None,
        "completed_time": None,
        "auto_cancel_time": None,
    }
    base.update(overrides)
    return base


def _sample_shopee_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "pkId": "sp_1",
        "user_id": "u_1",
        "shop_id": "s_1",
        "order_sn": "sn_1",
        "order_status": "COMPLETED",
        "create_time": datetime(2026, 5, 1, 10, 0, 0),
        "buyer_total_amount": Decimal("136585.00"),
        "synced_at": datetime(2026, 5, 2, 10, 0, 0),
    }
    base.update(overrides)
    return base


def test_safe_parse_timestamp_valid_and_null() -> None:
    ts_iso, ok_iso = safe_parse_timestamp("2026-05-01T12:30:00")
    assert ok_iso is True
    assert ts_iso == pd.Timestamp("2026-05-01 12:30:00")

    ts_sql, ok_sql = safe_parse_timestamp("2026-05-01 12:30:00")
    assert ok_sql is True
    assert ts_sql == pd.Timestamp("2026-05-01 12:30:00")

    for empty_val in (None, "", "   ", float("nan")):
        ts_empty, ok_empty = safe_parse_timestamp(empty_val)
        assert ok_empty is True
        assert ts_empty is None


def test_safe_parse_timestamp_invalid() -> None:
    ts, ok = safe_parse_timestamp("not-a-timestamp")
    assert ok is False
    assert ts is None


def test_validate_chunk_tiktok_rejects_bad_ts_and_missing_required() -> None:
    df = pd.DataFrame(
        [
            _sample_tiktok_row(pkId="ok_null_ts"),
            _sample_tiktok_row(pkId="ok_valid_ts", shipped_time="2026-05-01 15:00:00"),
            _sample_tiktok_row(pkId="bad_ts", shipped_time="invalid_ts"),
            _sample_tiktok_row(pkId="missing_order", order_id=None),
        ]
    )

    valid_df, rejected = validate_chunk(df, "tiktok_orders")

    assert len(valid_df) == 2
    assert list(valid_df["pkId"]) == ["ok_null_ts", "ok_valid_ts"]
    assert valid_df.loc[0, "shipped_time"] is None
    assert valid_df.loc[1, "shipped_time"] == pd.Timestamp("2026-05-01 15:00:00")

    assert len(rejected) == 2
    assert rejected[0]["reason"] == "invalid_timestamp:shipped_time"
    assert rejected[0]["row"]["pkId"] == "bad_ts"
    assert rejected[1]["reason"] == "missing_required:order_id"
    assert rejected[1]["row"]["pkId"] == "missing_order"


def test_validate_chunk_shopee_rejects_missing_required() -> None:
    df = pd.DataFrame(
        [
            _sample_shopee_row(pkId="sp_ok"),
            _sample_shopee_row(pkId="sp_bad", create_time=None),
            _sample_shopee_row(pkId="sp_bad_amt", buyer_total_amount=None),
        ]
    )

    valid_df, rejected = validate_chunk(df, "shopee_orders")

    assert len(valid_df) == 1
    assert valid_df.loc[0, "pkId"] == "sp_ok"
    assert len(rejected) == 2
    assert rejected[0]["reason"] == "missing_required:create_time"
    assert rejected[1]["reason"] == "missing_required:buyer_total_amount"


def test_dataframe_to_parquet_bytes_preserves_explicit_schema_for_all_null_ts() -> None:
    columns_meta = [
        ("pkId", "nvarchar", None, None),
        ("total_amount", "decimal", 18, 2),
        ("row_idx", "int", 10, 0),
        ("shipped_time", "nvarchar", None, None),
    ]
    schema = build_arrow_schema(columns_meta, "tiktok_orders")
    df = pd.DataFrame(
        [
            {
                "pkId": "pk_1",
                "total_amount": Decimal("70524.00"),
                "row_idx": 1,
                "shipped_time": None,
            }
        ]
    )

    raw_bytes = dataframe_to_parquet_bytes(df, schema)
    table = pq.read_table(io.BytesIO(raw_bytes))

    assert table.schema.field("pkId").type == pa.string()
    assert table.schema.field("total_amount").type == pa.decimal128(18, 2)
    assert table.schema.field("row_idx").type == pa.int64()
    assert table.schema.field("shipped_time").type == pa.timestamp("us")
    assert table.num_rows == 1
