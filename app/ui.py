"""Shared helpers for the Streamlit pages: warehouse connection, cached loads, labels, banner."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analytics.refund_triage import BUCKET_ORDER, action_list  # noqa: E402
from common.labels import CHECK_PHRASES, IMPORTER_NAMES, ROUTE_ORDER  # noqa: E402
from common.paths import OUTPUTS, WAREHOUSE  # noqa: E402
from deliver.charts import ROUTE_COLORS, SERIES, chart_deadlines  # noqa: E402
from deliver.metrics import usd  # noqa: E402

__all__ = ["BUCKET_ORDER", "CHECK_PHRASES", "IMPORTER_NAMES", "ROUTE_COLORS", "ROUTE_ORDER", "SERIES", "banner",
           "bucket_label", "chart_deadlines", "csv", "importer_filter", "metrics", "q", "ranked_actions",
           "require_warehouse", "usd"]


@st.cache_resource
def con():
    return duckdb.connect(str(WAREHOUSE), read_only=True)


@st.cache_data
def q(sql: str) -> pd.DataFrame:
    return con().execute(sql).df()


@st.cache_data
def csv(name: str) -> pd.DataFrame:
    return pd.read_csv(OUTPUTS / name)


@st.cache_data
def metrics() -> dict:
    return json.loads((OUTPUTS / "metrics.json").read_text())


@st.cache_data
def ranked_actions() -> pd.DataFrame:
    """Every IEEPA entry in action-list order (the CSV output keeps only the top 500)."""
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv", dtype={"days_remaining": "Int64"})
    t["issue"] = t.issue.fillna("")
    return action_list(t)


def bucket_label(b: str) -> str:
    """'1: due within 7 days' -> 'Due within 7 days' (the number prefix only exists to sort)."""
    text = b.split(": ", 1)[-1]
    return text[:1].upper() + text[1:]


def banner():
    st.caption("All entry-level data is synthetic: three fictional importers. HTS numbers, Chapter 99 headings, "
               f"rates and refund rules are real and sourced (SOURCES.md). Analysis date {metrics()['as_of_date']}. "
               "Not legal advice.")


def importer_filter(df: pd.DataFrame, key: str) -> pd.DataFrame:
    """Single-choice importer filter by company name; an empty choice keeps every importer."""
    names = [IMPORTER_NAMES[i] for i in sorted(df.importer_id.unique())]
    pick = st.segmented_control("Importer", names, key=key)
    if not pick:
        return df
    inv = {v: k for k, v in IMPORTER_NAMES.items()}
    return df[df.importer_id == inv[pick]]


def require_warehouse():
    if not WAREHOUSE.exists() or not (OUTPUTS / "metrics.json").exists():
        st.error("Outputs not found. Run `make all` first.")
        st.stop()
