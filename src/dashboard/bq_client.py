"""Cached BigQuery client and query runner for the Streamlit dashboard."""

from __future__ import annotations

import os
from decimal import Decimal
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from google.cloud import bigquery

QUERIES_DIR = Path(__file__).parent / "queries"


@st.cache_resource
def get_bq_client() -> bigquery.Client:
    """Create a singleton BigQuery client using .env settings."""
    load_dotenv(Path(".env"))
    project_id = os.environ["GCP_PROJECT_ID"]
    region = os.getenv("GCP_REGION", "asia-southeast1")
    return bigquery.Client(project=project_id, location=region)


def _coerce_decimals(df: pd.DataFrame) -> pd.DataFrame:
    """Convert Decimal columns to float for Plotly compatibility while preserving NaN."""
    for col in df.columns:
        if df[col].dtype == object:
            sample = df[col].dropna()
            if not sample.empty and isinstance(sample.iloc[0], Decimal):
                df[col] = df[col].astype(float)
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def run_query(query_filename: str) -> pd.DataFrame:
    """Execute a SQL file from src/dashboard/queries/ and cache results for 1 hour."""
    sql_path = QUERIES_DIR / query_filename
    if not sql_path.exists():
        raise FileNotFoundError(f"Query file not found: {sql_path}")

    sql = sql_path.read_text(encoding="utf-8")
    client = get_bq_client()
    df = client.query(sql).to_dataframe()
    return _coerce_decimals(df)
