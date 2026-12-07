"""Idempotent, partitioned BigQuery raw loader from GCS Parquet snapshots."""

from __future__ import annotations

import argparse
import os
import time
from datetime import date
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google.api_core.exceptions import NotFound
from google.cloud import bigquery, storage

RAW_DATASET = "ecom_raw"

SOURCE_CONFIG: dict[str, dict[str, Any]] = {
    "shopee_orders": {
        "table": "raw_shopee_orders",
        "partition_field": "create_time",
        "clustering_fields": ["shop_id", "order_status"],
    },
    "tiktok_orders": {
        "table": "raw_tiktok_orders",
        "partition_field": "created_time",
        "clustering_fields": ["shop_name", "order_status"],
    },
}


def list_gcs_parquet_uris(
    project_id: str,
    bucket_name: str,
    source: str,
    extract_date: str,
) -> list[str]:
    """List sorted GCS Parquet URIs for a source and extract_date."""
    client = storage.Client(project=project_id)
    prefix = f"raw/{source}/extract_date={extract_date}/"
    uris = [
        f"gs://{bucket_name}/{blob.name}"
        for blob in client.list_blobs(bucket_name, prefix=prefix)
        if blob.name.endswith(".parquet")
    ]
    return sorted(uris)


def get_table_row_count(bq_client: bigquery.Client, table_id: str) -> int:
    """Return exact COUNT(*) for a BigQuery table."""
    query = f"SELECT COUNT(*) AS cnt FROM `{table_id}`"
    rows = list(bq_client.query(query).result())
    return int(rows[0]["cnt"])


def load_full(
    bq_client: bigquery.Client,
    uris: list[str],
    table_id: str,
    partition_field: str,
    clustering_fields: list[str],
    location: str,
) -> int:
    """Load Parquet URIs into target BigQuery table with WRITE_TRUNCATE and DAY partitioning."""
    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        time_partitioning=bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY,
            field=partition_field,
        ),
        clustering_fields=clustering_fields,
    )
    job = bq_client.load_table_from_uri(uris, table_id, job_config=job_config, location=location)
    job.result()
    return get_table_row_count(bq_client, table_id)


def load_incremental(
    bq_client: bigquery.Client,
    uris: list[str],
    table_id: str,
    tmp_table_id: str,
    partition_field: str,
    clustering_fields: list[str],
    location: str,
) -> int:
    """Idempotently replace rows by pkId via a temporary staging table inside a transaction."""
    try:
        bq_client.get_table(table_id)
    except NotFound:
        return load_full(bq_client, uris, table_id, partition_field, clustering_fields, location)

    tmp_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )
    load_job = bq_client.load_table_from_uri(
        uris,
        tmp_table_id,
        job_config=tmp_config,
        location=location,
    )
    load_job.result()

    try:
        tx_sql = f"""
        BEGIN TRANSACTION;
        DELETE FROM `{table_id}`
        WHERE pkId IN (SELECT DISTINCT pkId FROM `{tmp_table_id}`);
        INSERT INTO `{table_id}`
        SELECT * FROM `{tmp_table_id}`;
        COMMIT TRANSACTION;
        """
        bq_client.query(tx_sql, location=location).result()
    finally:
        bq_client.delete_table(tmp_table_id, not_found_ok=True)

    return get_table_row_count(bq_client, table_id)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Load GCS Parquet snapshots into BigQuery ecom_raw tables."
    )
    parser.add_argument(
        "--source",
        choices=[*SOURCE_CONFIG.keys(), "all"],
        default="all",
        help="Source table to load (default: all).",
    )
    parser.add_argument(
        "--mode",
        choices=["full", "incremental"],
        required=True,
        help="Load mode: full (WRITE_TRUNCATE) or incremental (staging transaction).",
    )
    parser.add_argument(
        "--date",
        default=None,
        help="Extract date YYYY-MM-DD in GCS raw/<source>/extract_date=... (default: today).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run BigQuery batch load for the requested source(s)."""
    args = parse_args(argv)
    extract_date = args.date or date.today().isoformat()

    load_dotenv(Path(".env"))
    project_id = os.environ["GCP_PROJECT_ID"]
    bucket_name = os.environ["GCS_BUCKET_NAME"]
    region = os.getenv("GCP_REGION", "asia-southeast1")

    bq_client = bigquery.Client(project=project_id, location=region)
    sources = list(SOURCE_CONFIG.keys()) if args.source == "all" else [args.source]

    for src in sources:
        cfg = SOURCE_CONFIG[src]
        uris = list_gcs_parquet_uris(project_id, bucket_name, src, extract_date)
        if not uris:
            raise RuntimeError(
                f"No Parquet files found at gs://{bucket_name}/raw/{src}/extract_date={extract_date}/"
            )

        table_id = f"{project_id}.{RAW_DATASET}.{cfg['table']}"
        date_suffix = extract_date.replace("-", "")
        tmp_table_id = f"{project_id}.{RAW_DATASET}._tmp_{cfg['table']}_{date_suffix}"

        t0 = time.monotonic()
        if args.mode == "full":
            row_count = load_full(
                bq_client=bq_client,
                uris=uris,
                table_id=table_id,
                partition_field=cfg["partition_field"],
                clustering_fields=cfg["clustering_fields"],
                location=region,
            )
        else:
            row_count = load_incremental(
                bq_client=bq_client,
                uris=uris,
                table_id=table_id,
                tmp_table_id=tmp_table_id,
                partition_field=cfg["partition_field"],
                clustering_fields=cfg["clustering_fields"],
                location=region,
            )

        duration = round(time.monotonic() - t0, 2)
        print(
            f"[{src}] table={table_id} partition={cfg['partition_field']} "
            f"rows={row_count} duration={duration}s"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
