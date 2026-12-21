"""Streamlit app: IEEPA refund triage on synthetic ACE-style data.

Run with `make app` (or `streamlit run app/main.py`) after `make all`. Two pages in app/app_pages/:
"Action list" (default: headline, KPIs, deadline chart, the full ranked list with filters) and
"Supporting analysis" (tabs: data quality, drawback, USMCA, scenario model). Pages read the DuckDB warehouse
read-only and the CSV outputs; the scenario tab recomputes landed cost live.
"""
import streamlit as st

st.set_page_config(page_title="IEEPA Refund Triage", layout="wide")
pg = st.navigation([
    st.Page("app_pages/action_list.py", title="Action list", icon=":material/checklist:", default=True),
    st.Page("app_pages/supporting.py", title="Supporting analysis", icon=":material/analytics:"),
])
pg.run()
