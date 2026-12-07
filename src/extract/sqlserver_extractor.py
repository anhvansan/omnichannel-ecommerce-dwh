"""Batch SQL Server extractor with watermark filtering, validation, and GCS upload."""

from __future__ import annotations

import argparse
import os
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pyodbc
from dotenv import load_dotenv

from src.extract.gcs_writer import (
    GCSWriter,
    build_arrow_schema,
    dataframe_to_parquet_bytes,
)
from src.extract.validator import validate_chunk

SOURCE_SCHEMA = "vietnam_ecommerce"
SUPPORTED_SOURCES = ("shopee_orders", "tiktok_orders")
WATERMARK_SQL = {
    "shopee_orders": "COALESCE(update_time, synced_at, create_time)",
    "tiktok_orders": "updated_time",
}


def build_sqlserver_conn() -> pyodbc.Connection:
    """Create a read-only pyodbc connection to SQL Server using .env settings."""
    load_dotenv(Path(".env"))
    driver = os.getenv("SQLSERVER_DRIVER") or "ODBC Driver 17 for SQL Server"
    host = os.environ["SQLSERVER_HOST"]
    port = os.getenv("SQLSERVER_PORT", "1433")
    database = os.environ["SQLSERVER_DATABASE"]
    user = os.environ["SQLSERVER_USER"]
    password = os.environ["SQLSERVER_PASSWORD"]

    conn_str = (
        f"DRIVER={{{driver}}};"
        f"SERVER={host},{port};"
        f"DATABASE={database};"
        f"UID={user};"
        f"PWD={password};"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str, timeout=30)


def fetch_columns_metadata(
    conn: pyodbc.Connection,
    table_name: str,
) -> list[tuple[str, str, int | None, int | None]]:
    """Fetch ordered column metadata from SQL Server INFORMATION_SCHEMA."""
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT COLUMN_NAME, DATA_TYPE, NUMERIC_PRECISION, NUMERIC_SCALE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION
        """,
        (SOURCE_SCHEMA, table_name),
    )
    return [(row[0], row[1], row[2], row[3]) for row in cursor.fetchall()]


def build_extract_query(
    source: str,
    mode: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[str, list[Any]]:
    """Build parameterized SQL query for full or watermark-filtered incremental extract."""
    base_sql = f"SELECT * FROM [{SOURCE_SCHEMA}].[{source}]"
    if mode == "full":
        return base_sql, []

    if not start_date or not end_date:
        raise ValueError("start_date and end_date are required for incremental mode")

    wm_expr = WATERMARK_SQL[source]
    sql = (
        f"{base_sql} "
        f"WHERE {wm_expr} >= ? AND {wm_expr} < DATEADD(day, 1, CAST(? AS date))"
    )
    return sql, [start_date, end_date]


def extract_source(
    conn: pyodbc.Connection,
    writer: GCSWriter,
    source: str,
    mode: str,
    extract_date: str,
    start_date: str | None,
    end_date: str | None,
    chunksize: int,
) -> dict[str, Any]:
    """Extract a single source table in chunks, validate, and upload to GCS idempotently."""
    t0 = time.monotonic()
    columns_meta = fetch_columns_metadata(conn, source)
    if not columns_meta:
        raise RuntimeError(f"No columns found for [{SOURCE_SCHEMA}].[{source}]")

    col_names = [col[0] for col in columns_meta]
    arrow_schema = build_arrow_schema(columns_meta, source)

    query, params = build_extract_query(source, mode, start_date, end_date)
    cursor = conn.cursor()
    cursor.execute(query, params)

    raw_prefix = f"raw/{source}/extract_date={extract_date}/"
    deleted_old_parts = writer.clear_prefix(raw_prefix)

    extracted_count = 0
    valid_count = 0
    all_rejected: list[dict[str, Any]] = []
    uploaded_parts: list[str] = []
    part_idx = 0

    while True:
        rows = cursor.fetchmany(chunksize)
        if not rows:
            break

        extracted_count += len(rows)
        df_chunk = pd.DataFrame.from_records(rows, columns=col_names)
        valid_df, rejected_chunk = validate_chunk(df_chunk, source)
        all_rejected.extend(rejected_chunk)

        if not valid_df.empty:
            parquet_bytes = dataframe_to_parquet_bytes(valid_df, arrow_schema)
            gcs_uri = writer.upload_parquet_part(source, extract_date, part_idx, parquet_bytes)
            uploaded_parts.append(gcs_uri)
            valid_count += len(valid_df)
            part_idx += 1

    rejected_uri = writer.upload_rejected_jsonl(source, extract_date, all_rejected)
    duration = round(time.monotonic() - t0, 2)

    return {
        "source": source,
        "mode": mode,
        "extract_date": extract_date,
        "start_date": start_date,
        "end_date": end_date,
        "deleted_previous_parts": deleted_old_parts,
        "extracted_count": extracted_count,
        "valid_count": valid_count,
        "rejected_count": len(all_rejected),
        "parts_uploaded": len(uploaded_parts),
        "raw_uris": uploaded_parts,
        "rejected_uri": rejected_uri,
        "duration_seconds": duration,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Extract Shopee & TikTok orders from SQL Server to GCS Parquet."
    )
    parser.add_argument(
        "--source",
        choices=[*SUPPORTED_SOURCES, "all"],
        default="all",
        help="Source table to extract (default: all).",
    )
    parser.add_argument(
        "--mode",
        choices=["full", "incremental"],
        required=True,
        help="Extraction mode: full snapshot or incremental by watermark date.",
    )
    parser.add_argument(
        "--date",
        default=None,
        help="Extract date YYYY-MM-DD (required for incremental; defaults to today for full).",
    )
    parser.add_argument(
        "--start-date",
        default=None,
        help="Optional watermark start date YYYY-MM-DD (defaults to --date).",
    )
    parser.add_argument(
        "--end-date",
        default=None,
        help="Optional watermark end date YYYY-MM-DD (defaults to --date).",
    )
    parser.add_argument(
        "--chunksize",
        type=int,
        default=20000,
        help="Rows per SQL Server fetch chunk (default: 20000).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run batch extraction and publish run metadata to GCS."""
    args = parse_args(argv)
    if args.mode == "incremental" and not (args.date or (args.start_date and args.end_date)):
        raise SystemExit(
            "ERROR: --date (or --start-date and --end-date) is required for incremental"
        )

    extract_date = args.date or date.today().isoformat()
    start_date = args.start_date or args.date
    end_date = args.end_date or args.date

    load_dotenv(Path(".env"))
    project_id = os.environ["GCP_PROJECT_ID"]
    bucket_name = os.environ["GCS_BUCKET_NAME"]

    sources = list(SUPPORTED_SOURCES) if args.source == "all" else [args.source]
    writer = GCSWriter(project_id=project_id, bucket_name=bucket_name)

    results: list[dict[str, Any]] = []
    with build_sqlserver_conn() as conn:
        for src in sources:
            res = extract_source(
                conn=conn,
                writer=writer,
                source=src,
                mode=args.mode,
                extract_date=extract_date,
                start_date=start_date,
                end_date=end_date,
                chunksize=args.chunksize,
            )
            results.append(res)
            print(
                f"[{src}] mode={args.mode} extract_date={extract_date} "
                f"extracted={res['extracted_count']} valid={res['valid_count']} "
                f"rejected={res['rejected_count']} parts={res['parts_uploaded']} "
                f"duration={res['duration_seconds']}s"
            )

    run_metadata = {
        "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode,
        "extract_date": extract_date,
        "sources": results,
    }
    meta_uri = writer.upload_metadata(extract_date, run_metadata)
    print(f"Metadata uploaded: {meta_uri}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
