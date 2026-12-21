"""Streamlit page: action list (default). Headline, three KPIs, deadline chart, then the full ranked list."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import streamlit as st  # noqa: E402

from ui import (  # noqa: E402
    BUCKET_ORDER,
    IMPORTER_NAMES,
    ROUTE_ORDER,
    banner,
    bucket_label,
    chart_deadlines,
    metrics,
    ranked_actions,
    require_warehouse,
    usd,
)

require_warehouse()
tx = metrics()["text"]

st.title("IEEPA refund triage")
banner()
st.markdown(f"#### {tx['headline_sentence']}")
st.caption(tx["rules_as_of_note"])

with st.container(horizontal=True):
    st.metric("Recoverable IEEPA duty", tx["ieepa_total"], border=True,
              help=f"{tx['ieepa_entries']} entries that paid IEEPA duty")
    st.metric("Deadline within 90 days", tx["urgent_90d"], border=True,
              help=f"{tx['urgent_90d_entries']} entries; {tx['due7_duty']} due within 7 days")
    st.metric("Held up by filing errors", tx["dq_flagged"], border=True,
              help=f"{tx['dq_flagged_entries']} entries with at least one data-quality flag to clear before filing")

t = ranked_actions()
left, right = st.columns([3, 1])
with left, st.container(border=True):
    st.markdown("**Refund dollars by deadline month and route**")
    st.plotly_chart(chart_deadlines(t, height=300), width="stretch",
                    config={"displayModeBar": False, "displaylogo": False})
with right, st.container(border=True, height="stretch"):
    st.metric("No deadline yet", tx["no_deadline"])
    st.caption(f"{tx['no_deadline_entries']} entries. Unliquidated entries (the 80-day CAPE clock starts at "
               "liquidation) and the CAPE Phase 3 entries of the importer with its own CIT case.")
    st.metric("Deadline passed", tx["deadline_passed"])
    st.caption(f"{tx['deadline_passed_entries']} entries filed with an IEEPA duty line outside the IEEPA dates; "
               "the protest window has closed.")

st.subheader("Ranked action list")
st.caption("Ranked by deadline (within 7 days, 8 to 30, 31 to 90, over 90, no deadline yet, deadline passed), then "
           "by IEEPA duty within each group. Clear any listed issue before filing. An empty filter shows all.")
f = st.columns(3)
importers = f[0].pills("Importer", list(IMPORTER_NAMES.values()), selection_mode="multi", key="f_importer")
routes = f[1].pills("Route", ROUTE_ORDER, selection_mode="multi", key="f_route")
buckets = f[2].pills("Deadline", BUCKET_ORDER, selection_mode="multi", format_func=bucket_label, key="f_bucket")

a = t
if importers:
    a = a[a.importer_name.isin(importers)]
if routes:
    a = a[a.route.isin(routes)]
if buckets:
    a = a[a.deadline_bucket.isin(buckets)]

view = a.assign(duty=a.ieepa_duty.map(usd), bucket=a.deadline_bucket.map(bucket_label))[
    ["rank", "entry_number", "importer_name", "route", "duty", "deadline_date", "days_remaining", "bucket", "issue",
     "path_label", "action"]]
st.caption(f"{len(a):,} entries, {usd(a.ieepa_duty.sum())} of IEEPA duty")
st.dataframe(view, hide_index=True, width="stretch", height=460,
             column_config={"rank": st.column_config.NumberColumn("Rank", format="%d"),
                            "entry_number": "Entry", "importer_name": "Importer", "route": "Route",
                            "duty": st.column_config.TextColumn("IEEPA duty", alignment="right"),
                            "deadline_date": "Deadline",
                            "days_remaining": st.column_config.NumberColumn("Days left", format="%d"),
                            "bucket": "Deadline group", "issue": "Issue", "path_label": "Detail",
                            "action": st.column_config.TextColumn("Next step", width="large")})
st.download_button("Download this list (CSV)", a.to_csv(index=False),
                   "ieepa_action_list.csv", mime="text/csv", icon=":material/download:")
