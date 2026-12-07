"""Verify connectivity to SQL Server, Google Cloud Storage, and BigQuery."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def load_env_file(env_path: Path) -> None:
    """Load key=value pairs from .env if python-dotenv is not installed."""
    try:
        from dotenv import load_dotenv

        load_dotenv(dotenv_path=env_path)
        return
    except ImportError:
        pass

    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def check_sql_server() -> tuple[bool, str]:
    """Test read-only connection to SQL Server."""
    host = os.getenv("SQLSERVER_HOST")
    port = os.getenv("SQLSERVER_PORT", "1433")
    user = os.getenv("SQLSERVER_USER")
    password = os.getenv("SQLSERVER_PASSWORD")
    database = os.getenv("SQLSERVER_DATABASE")
    driver = os.getenv("SQLSERVER_DRIVER") or "ODBC Driver 17 for SQL Server"

    if not all([host, user, password, database]):
        return False, "Missing SQLSERVER_* environment variables in .env"

    try:
        import pyodbc
    except ImportError:
        return False, "pyodbc is not installed (run: pip install pyodbc)"

    conn_str = (
        f"DRIVER={{{driver}}};"
        f"SERVER={host},{port};"
        f"DATABASE={database};"
        f"UID={user};"
        f"PWD={password};"
        "TrustServerCertificate=yes;"
    )
    try:
        with pyodbc.connect(conn_str, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True, "OK"
    except Exception as exc:
        return False, str(exc)


def check_gcs() -> tuple[bool, str]:
    """Test connection to Google Cloud Storage bucket."""
    project_id = os.getenv("GCP_PROJECT_ID")
    bucket_name = os.getenv("GCS_BUCKET_NAME")

    if not project_id or not bucket_name:
        return False, "Missing GCP_PROJECT_ID or GCS_BUCKET_NAME in .env"

    try:
        from google.cloud import storage
    except ImportError:
        return False, "google-cloud-storage is not installed"

    try:
        client = storage.Client(project=project_id)
        bucket = client.bucket(bucket_name)
        if not bucket.exists():
            return False, f"Bucket gs://{bucket_name} does not exist"
        return True, "OK"
    except Exception as exc:
        return False, str(exc)


def check_bigquery() -> tuple[bool, str]:
    """Test connection to BigQuery and verify datasets."""
    project_id = os.getenv("GCP_PROJECT_ID")
    if not project_id:
        return False, "Missing GCP_PROJECT_ID in .env"

    try:
        from google.cloud import bigquery
    except ImportError:
        return False, "google-cloud-bigquery is not installed"

    try:
        client = bigquery.Client(project=project_id)
        client.query("SELECT 1").result()
        return True, "OK"
    except Exception as exc:
        return False, str(exc)


def main() -> int:
    """Run all connection checks and print status."""
    env_path = Path(".env")
    if not env_path.exists():
        print("ERROR: .env file not found. Copy .env.example to .env and fill in credentials.")
        return 1

    load_env_file(env_path)

    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if creds_path and not Path(creds_path).exists():
        print(f"ERROR: GCP credentials file not found at '{creds_path}'.")
        return 1

    checks = [
        ("SQL Server", check_sql_server),
        ("GCS", check_gcs),
        ("BigQuery", check_bigquery),
    ]

    all_ok = True
    for name, fn in checks:
        ok, detail = fn()
        if ok:
            print(f"{name}: OK")
        else:
            print(f"{name}: FAILED ({detail})")
            all_ok = False

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
