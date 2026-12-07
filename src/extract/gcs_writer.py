"""Explicit PyArrow Parquet serialization and idempotent GCS uploads."""

from __future__ import annotations

import io
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from google.cloud import storage

from src.extract.validator import STRING_TIMESTAMP_COLUMNS


def sql_type_to_arrow(
    data_type: str,
    precision: int | None = None,
    scale: int | None = None,
) -> pa.DataType:
    """Map a SQL Server INFORMATION_SCHEMA data type to an explicit PyArrow type."""
    dt = data_type.lower()
    if dt in {"int", "bigint", "smallint", "tinyint"}:
        return pa.int64()
    if dt in {"decimal", "numeric"}:
        p = precision if precision and precision > 0 else 18
        s = scale if scale is not None else 2
        return pa.decimal128(p, s)
    if dt in {"float", "real"}:
        return pa.float64()
    if dt in {"datetime2", "datetime", "smalldatetime"}:
        return pa.timestamp("us")
    if dt == "date":
        return pa.date32()
    if dt == "bit":
        return pa.bool_()
    return pa.string()


def build_arrow_schema(
    columns_meta: list[tuple[str, str, int | None, int | None]],
    source: str,
) -> pa.Schema:
    """Build an explicit PyArrow schema preserving source column order and types."""
    ts_override_cols = set(STRING_TIMESTAMP_COLUMNS.get(source, []))
    fields: list[pa.Field] = []
    for col_name, data_type, precision, scale in columns_meta:
        if col_name in ts_override_cols:
            arrow_type: pa.DataType = pa.timestamp("us")
        else:
            arrow_type = sql_type_to_arrow(data_type, precision, scale)
        fields.append(pa.field(col_name, arrow_type, nullable=True))
    return pa.schema(fields)


def _is_null(val: Any) -> bool:
    if val is None:
        return True
    try:
        return bool(pd.isna(val))
    except (TypeError, ValueError):
        return False


def _coerce_column(values: list[Any], arrow_type: pa.DataType) -> pa.Array:
    """Coerce a Python list of values to the exact target PyArrow array type."""
    if pa.types.is_timestamp(arrow_type):
        converted: list[datetime | None] = []
        for v in values:
            if _is_null(v):
                converted.append(None)
            elif isinstance(v, pd.Timestamp):
                dt_val = v.to_pydatetime()
                converted.append(dt_val.replace(tzinfo=None) if dt_val.tzinfo else dt_val)
            elif isinstance(v, datetime):
                converted.append(v.replace(tzinfo=None) if v.tzinfo else v)
            else:
                dt_val = pd.to_datetime(v).to_pydatetime()
                converted.append(dt_val.replace(tzinfo=None) if dt_val.tzinfo else dt_val)
        return pa.array(converted, type=arrow_type)

    if pa.types.is_date(arrow_type):
        converted_dates: list[date | None] = []
        for v in values:
            if _is_null(v):
                converted_dates.append(None)
            elif isinstance(v, datetime):
                converted_dates.append(v.date())
            elif isinstance(v, date):
                converted_dates.append(v)
            else:
                converted_dates.append(pd.to_datetime(v).date())
        return pa.array(converted_dates, type=arrow_type)

    if pa.types.is_decimal(arrow_type):
        converted_dec: list[Decimal | None] = []
        for v in values:
            if _is_null(v):
                converted_dec.append(None)
            elif isinstance(v, Decimal):
                converted_dec.append(v)
            else:
                converted_dec.append(Decimal(str(v)))
        return pa.array(converted_dec, type=arrow_type)

    if pa.types.is_integer(arrow_type):
        return pa.array([None if _is_null(v) else int(v) for v in values], type=arrow_type)

    if pa.types.is_floating(arrow_type):
        return pa.array([None if _is_null(v) else float(v) for v in values], type=arrow_type)

    if pa.types.is_boolean(arrow_type):
        return pa.array([None if _is_null(v) else bool(v) for v in values], type=arrow_type)

    return pa.array([None if _is_null(v) else str(v) for v in values], type=arrow_type)


def dataframe_to_parquet_bytes(df: pd.DataFrame, schema: pa.Schema) -> bytes:
    """Serialize a DataFrame into Snappy-compressed Parquet bytes using an explicit schema."""
    arrays: list[pa.Array] = []
    for field in schema:
        col_values = df[field.name].tolist() if field.name in df.columns else [None] * len(df)
        arrays.append(_coerce_column(col_values, field.type))

    table = pa.Table.from_arrays(arrays, schema=schema)
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="snappy")
    return buf.getvalue()


class GCSWriter:
    """Idempotent writer for raw Parquet snapshots, rejected DLQ JSONL, and metadata."""

    def __init__(self, project_id: str, bucket_name: str) -> None:
        self.client = storage.Client(project=project_id)
        self.bucket = self.client.bucket(bucket_name)
        self.bucket_name = bucket_name

    def clear_prefix(self, prefix: str) -> int:
        """Delete all existing blobs under a prefix for date-level idempotency."""
        blobs = list(self.client.list_blobs(self.bucket_name, prefix=prefix))
        for blob in blobs:
            blob.delete()
        return len(blobs)

    def upload_parquet_part(
        self,
        source: str,
        extract_date: str,
        part_idx: int,
        data: bytes,
    ) -> str:
        """Upload a Parquet chunk to raw/<source>/extract_date=<date>/part_XXX.parquet."""
        object_path = f"raw/{source}/extract_date={extract_date}/part_{part_idx:03d}.parquet"
        blob = self.bucket.blob(object_path)
        blob.upload_from_string(data, content_type="application/octet-stream")
        return f"gs://{self.bucket_name}/{object_path}"

    def upload_rejected_jsonl(
        self,
        source: str,
        extract_date: str,
        rejected_rows: list[dict[str, Any]],
    ) -> str | None:
        """Clear previous DLQ blobs for the date and upload rejected rows if non-empty."""
        prefix = f"rejected/{source}/extract_date={extract_date}/"
        self.clear_prefix(prefix)
        if not rejected_rows:
            return None

        object_path = f"{prefix}rejected_rows.jsonl"
        payload = "\n".join(json.dumps(r, ensure_ascii=False) for r in rejected_rows) + "\n"
        blob = self.bucket.blob(object_path)
        blob.upload_from_string(payload, content_type="application/x-ndjson")
        return f"gs://{self.bucket_name}/{object_path}"

    def upload_metadata(self, extract_date: str, metadata: dict[str, Any]) -> str:
        """Upload run extraction metadata JSON to ops/extract_metadata/."""
        object_path = f"ops/extract_metadata/run_{extract_date}.json"
        blob = self.bucket.blob(object_path)
        blob.upload_from_string(
            json.dumps(metadata, indent=2, ensure_ascii=False),
            content_type="application/json",
        )
        return f"gs://{self.bucket_name}/{object_path}"
