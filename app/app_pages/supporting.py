"""Streamlit page: supporting analysis. Tabs for data quality, drawback, USMCA and the scenario model."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from datetime import date  # noqa: E402

import plotly.express as px  # noqa: E402
import streamlit as st  # noqa: E402
import yaml  # noqa: E402

from analytics import scenario  # noqa: E402
from common.labels import DRAWBACK_METHODS, DRAWBACK_STATUS  # noqa: E402
from common.paths import CONFIG  # noqa: E402
from common.tariff_stack import Stack  # noqa: E402
from ui import (  # noqa: E402
    CHECK_PHRASES,
    IMPORTER_NAMES,
    SERIES,
    banner,
    csv,
    importer_filter,
    metrics,
    q,
    require_warehouse,
    usd,
)

require_warehouse()
tx = metrics()["text"]
st.title("Supporting analysis")
banner()
co_tab, dq_tab, db_tab, s122_tab, fta_tab, sc_tab = st.tabs(["Corrections", "Data quality", "Drawback", "Section 122",
                                                             "USMCA", "Scenario model"])

with co_tab:
    st.markdown(f"**{tx['corr_headline_sentence']}** Each filing error is priced and sent to the tool that can "
                "still fix it: a post summary correction until the earlier of 300 days after entry and 15 days before "
                "scheduled liquidation, then a protest (overpayment) or a prior disclosure (underpayment); a missed "
                "USMCA claim is a 19 U.S.C. 1520(d) claim. IEEPA duty is not included.")
    ca = csv("correction_action_list.csv")
    f = st.columns(3)
    tools = f[0].pills("Tool", sorted(ca.tool_label.unique()), selection_mode="multi", key="c_tool")
    brokers = f[1].pills("Broker", sorted(ca.broker_name.unique()), selection_mode="multi", key="c_broker")
    direction = f[2].pills("Direction", sorted(ca.direction_label.unique()), selection_mode="multi", key="c_dir")
    v = ca  # an empty filter shows everything; filtering keeps the global rank
    for col, chosen in (("tool_label", tools), ("broker_name", brokers), ("direction_label", direction)):
        if chosen:
            v = v[v[col].isin(chosen)]
    with st.container(horizontal=True):
        st.metric("Lines", f"{len(v):,}", border=True)
        st.metric("To recover", usd(v[v.duty_impact > 0].duty_impact.sum()), border=True)
        st.metric("Owed", usd(-v[v.duty_impact < 0].duty_impact.sum()), border=True)
        st.metric("Due within 30 days", f"{int(v.days_remaining.between(0, 30).sum()):,}", border=True)
    st.dataframe(v[["rank", "entry_number", "line_number", "importer_name", "broker_name", "issue", "field",
                    "value_filed", "corrected_value", "tool_label", "owner", "duty_impact", "deadline_date",
                    "days_remaining", "note"]],
                 hide_index=True, width="stretch",
                 column_config={"rank": "Rank", "entry_number": "Entry", "line_number": "Line",
                                "importer_name": "Importer", "broker_name": "Broker (fictional)", "issue": "Issue",
                                "field": "Field", "value_filed": "Filed", "corrected_value": "Corrected",
                                "tool_label": "Tool", "owner": "Who acts",
                                "duty_impact": st.column_config.NumberColumn("Duty (+ recover, - owed)", format="dollar"),
                                "deadline_date": "Last day", "days_remaining": "Days left", "note": "Note"})
    st.caption("The full list is outputs/correction_action_list.csv (every correction that can still be made, by rank); the sheet for each broker is "
               "outputs/psc_requests_by_broker.csv.")

with dq_tab:
    st.markdown(f"**{tx['trust_sentence']}** Each check is scored against the generator's log of planted defects. "
                "Misses are deliberate hard cases: undervaluation inside the 2 percent tolerance, and re-keyed "
                "part numbers.")
    sc = csv("dq_scorecard.csv")
    st.dataframe(sc.assign(check=sc.check_id.map(CHECK_PHRASES))[
                     ["check", "flagged", "injected", "true_positives", "precision", "recall"]],
                 hide_index=True, width="stretch",
                 column_config={"check": "Check", "flagged": "Flagged", "injected": "Planted",
                                "true_positives": "Caught",
                                "precision": st.column_config.ProgressColumn("Precision", min_value=0, max_value=1,
                                                                             format="%.3f"),
                                "recall": st.column_config.ProgressColumn("Recall", min_value=0, max_value=1,
                                                                          format="%.3f")})
    st.subheader("Exception drill-down")
    exc = importer_filter(q("SELECT * FROM marts.dq_exceptions ORDER BY check_id, entry_number, line_number"),
                          "dq_imp")
    check = st.selectbox("Check", sorted(exc.check_id.unique()), format_func=lambda c: CHECK_PHRASES.get(c, c))
    e = exc[exc.check_id == check]
    st.metric("Exceptions", f"{len(e):,}", border=True,
              help=f"{usd(e.duty_at_stake.fillna(0).sum())} of duty at stake on these lines")
    st.dataframe(e.assign(importer=e.importer_id.map(IMPORTER_NAMES))[
                     ["importer", "entry_number", "line_number", "part_number", "detail", "duty_at_stake"]],
                 hide_index=True, width="stretch",
                 column_config={"importer": "Importer", "entry_number": "Entry", "line_number": "Line",
                                "part_number": "Part", "detail": "What was found",
                                "duty_at_stake": st.column_config.NumberColumn("Duty at stake", format="dollar")})
    if check == "V10_NEAR_DUP_PART":
        st.markdown("**Near-duplicate part pairs (rapidfuzz)**")
        st.dataframe(q("SELECT * FROM marts.dq_near_dup_pairs").drop(columns=["importer_id"]), hide_index=True,
                     width="stretch")

with db_tab:
    st.markdown(f"**{tx['dbk_headline_sentence']}**")
    st.caption(f"{tx['drawback_note']} {tx['drawback_bridge_sentence']}")
    led = importer_filter(csv("drawback_matches.csv"), "db_imp")
    f = st.columns(2)
    methods = f[0].pills("Method", list(DRAWBACK_METHODS.values()), selection_mode="multi", key="db_method")
    statuses = f[1].pills("Status", list(DRAWBACK_STATUS.values()), selection_mode="multi", key="db_status")
    led = led.assign(method_label=led.method.map(DRAWBACK_METHODS), status_label=led.claim_status.map(DRAWBACK_STATUS))
    v = led
    for col, chosen in (("method_label", methods), ("status_label", statuses)):
        if chosen:
            v = v[v[col].isin(chosen)]
    claim = v[v.claim_status == "CLAIMABLE"]
    with st.container(horizontal=True):
        st.metric("Claimable", usd(claim.estimated_drawback.sum()), border=True)
        st.metric("Needs inventory records", usd(v[v.claim_status == "NEEDS_RECORDS"].estimated_drawback.sum()), border=True)
        st.metric("Held back by the lesser-of limit", usd(claim.held_back_by_limit.sum()), border=True)
        st.metric("On entries to file in CAPE first", usd(claim[claim.cape_first].estimated_drawback.sum()), border=True)
    st.dataframe(v.sort_values("estimated_drawback", ascending=False)[
                     ["export_id", "destination_country", "entry_number", "line_number", "method_label", "status_label",
                      "designated_qty", "duty_per_unit", "exported_article_duty_per_unit", "limited_by",
                      "estimated_drawback", "claim_deadline_date", "cape_first", "open_correction"]],
                 hide_index=True, width="stretch",
                 column_config={"export_id": "Export", "destination_country": "To", "entry_number": "Import entry",
                                "line_number": "Line", "method_label": "Method", "status_label": "Status",
                                "designated_qty": st.column_config.NumberColumn("Units", format="localized"),
                                "duty_per_unit": st.column_config.NumberColumn("Duty paid per unit", format="dollar"),
                                "exported_article_duty_per_unit": st.column_config.NumberColumn(
                                    "Duty on exported article per unit", format="dollar"),
                                "limited_by": "Limited by",
                                "estimated_drawback": st.column_config.NumberColumn("Drawback", format="dollar"),
                                "claim_deadline_date": "Claim by", "cape_first": "CAPE first",
                                "open_correction": "Open correction"})
    c1, c2 = st.columns(2)
    c1.markdown("**From the first estimate to this one**")
    bridge = csv("drawback_bridge.csv")
    c1.dataframe(bridge, hide_index=True, width="stretch",
                 column_config={"step": "Step",
                                "claimable_drawback": st.column_config.NumberColumn("Claimable", format="dollar"),
                                "change": st.column_config.NumberColumn("Change", format="dollar")})
    c2.markdown("**The designation choice**")
    c2.dataframe(csv("drawback_order_comparison.csv")[["choice", "claimable_drawback", "substitution",
                                                         "direct_identification"]],
                 hide_index=True, width="stretch",
                 column_config={"choice": "Choice",
                                "claimable_drawback": st.column_config.NumberColumn("Claimable", format="dollar"),
                                "substitution": st.column_config.NumberColumn("Substitution", format="dollar"),
                                "direct_identification": st.column_config.NumberColumn("Direct identification",
                                                                                       format="dollar")})
    st.caption("Proof gaps per designation: outputs/drawback_proof_gaps.csv.")

with s122_tab:
    st.markdown(f"**{tx['s122_headline_sentence']}**")
    st.caption(tx["s122_status_note"])
    sa = importer_filter(csv("s122_action_list.csv"), "s122_imp")
    steps = st.pills("Next step", sorted(sa.next_step_label.unique()), selection_mode="multi", key="s122_step")
    sv = sa[sa.next_step_label.isin(steps)] if steps else sa
    disputed = sv[sv.in_dispute]
    with st.container(horizontal=True):
        st.metric("Duty in dispute", usd(disputed.s122_duty.sum()), border=True)
        st.metric("Entries", f"{len(disputed):,}", border=True)
        st.metric("Next date within 30 days", f"{int(disputed.days_remaining.between(0, 30).sum()):,}", border=True)
        st.metric("Charged outside the dates", usd(sv[~sv.in_dispute].s122_duty.sum()), border=True)
    st.dataframe(sv[["rank", "entry_number", "importer_name", "broker_name", "s122_duty", "state_label",
                     "next_step_label", "next_date", "days_remaining", "scheduled_liquidation_date",
                     "protest_deadline_date", "court_action_deadline_date", "drawback_s122_refund", "confidence",
                     "note"]],
                 hide_index=True, width="stretch",
                 column_config={"rank": "Rank", "entry_number": "Entry", "importer_name": "Importer",
                                "broker_name": "Broker (fictional)",
                                "s122_duty": st.column_config.NumberColumn("Section 122 duty", format="dollar"),
                                "state_label": "State", "next_step_label": "Next step", "next_date": "By",
                                "days_remaining": "Days left", "scheduled_liquidation_date": "Scheduled to liquidate",
                                "protest_deadline_date": "Protest by", "court_action_deadline_date": "Court action by",
                                "drawback_s122_refund": st.column_config.NumberColumn("On the drawback ledger",
                                                                                      format="dollar"),
                                "confidence": "Confidence the step works", "note": "Note"})
    st.caption("Dates are arithmetic; whether each step preserves a refund is not settled. Options, sources and "
               "confidence: config/s122_rules.yaml.")

with fta_tab:
    st.markdown(f"**{tx['fta_overpaid']} of duty overpaid, {tx['fta_recoverable']} still claimable.** "
                "USMCA-eligible Canadian and Mexican lines filed without the preference claim. Base duty is "
                "recoverable through a post-importation claim within 1 year of importation (19 CFR 182.31).")
    s = csv("fta_summary.csv")
    st.dataframe(s.assign(importer=s.importer_id.map(IMPORTER_NAMES))[
                     ["importer", "utilization_rate", "missed_lines", "missed_value", "base_duty_overpaid",
                      "base_duty_recoverable", "ieepa_duty_on_missed"]],
                 hide_index=True, width="stretch",
                 column_config={"importer": "Importer",
                                "utilization_rate": st.column_config.NumberColumn("Utilization", format="percent"),
                                "missed_lines": "Missed lines",
                                "missed_value": st.column_config.NumberColumn("Missed value", format="dollar"),
                                "base_duty_overpaid": st.column_config.NumberColumn("Duty overpaid", format="dollar"),
                                "base_duty_recoverable": st.column_config.NumberColumn("Still claimable",
                                                                                       format="dollar"),
                                "ieepa_duty_on_missed": st.column_config.NumberColumn("IEEPA duty on these lines",
                                                                                      format="dollar")})
    m = importer_filter(csv("fta_missed_claims.csv"), "fta_imp")
    if st.toggle("Only lines still inside the claim window", value=True):
        m = m[m.claim_window_open]
    st.dataframe(m.assign(importer=m.importer_id.map(IMPORTER_NAMES))[
                     ["importer", "entry_number", "line_number", "entry_date", "part_number", "hts10",
                      "country_of_origin", "entered_value", "base_duty", "ieepa_duty", "claim_deadline"]],
                 hide_index=True, width="stretch")

with sc_tab:
    st.markdown("Landed cost (entered value + column 1 duty + today's duty stack + allocated MPF) on the 12 months "
                "ending on the analysis date, against a what-if additional ad valorem rate. Today's stack is "
                "`config/tariff_stack.yaml` applied on the analysis date.")
    lines = q("SELECT * FROM marts.fct_entry_line")
    entries = q("SELECT * FROM marts.fct_entry")
    win = yaml.safe_load((CONFIG / "analytics.yaml").read_text())["scenario"]
    as_of = date.fromisoformat(tx["as_of"])
    stack, hts_ref = Stack(), q("SELECT hts10, general_rate_pct, usmca_free FROM ref.hts")
    base = scenario.base_frame(lines, entries, *scenario.window(win, as_of), stack, as_of, hts_ref)
    c = st.columns(4, vertical_alignment="bottom")
    rate = c[0].number_input("Additional rate (%)", 0.0, 200.0, 15.0, 1.0)
    countries = c[1].multiselect("Countries (empty = all)", sorted(base.country_of_origin.unique()))
    chapters = c[2].multiselect("HTS chapters (empty = all)", sorted(base.hts_chapter.unique()))
    exempt = c[3].toggle("Exempt USMCA-claimed lines", value=True)
    spec = {"name": "custom", "add_rate_pct": rate, "countries": countries or "ALL", "chapters": chapters or "ALL",
            "exempt_usmca_claimed": exempt}
    x = scenario.apply(base, spec)
    by = scenario.summarize(x, ["importer_id"])
    by["importer"] = by.importer_id.map(IMPORTER_NAMES)
    with st.container(horizontal=True):
        st.metric("Baseline landed cost", usd(by.baseline_landed.sum()), border=True)
        st.metric("Added duty", usd(by.scenario_added_duty.sum()), border=True)
        st.metric("Change", f"{100 * (by.scenario_landed.sum() / by.baseline_landed.sum() - 1):.1f}%", border=True)
    fig = px.bar(by, x="importer", y="landed_cost_change_pct", color_discrete_sequence=[SERIES[0]],
                 labels={"landed_cost_change_pct": "Landed cost change (%)", "importer": ""},
                 title="Landed cost change by importer")
    fig.update_layout(height=340, barcornerradius=4)
    st.plotly_chart(fig, width="stretch")
    st.markdown("**Preset scenarios**")
    p = csv("scenario_by_importer.csv")
    st.dataframe(p.assign(importer=p.importer_id.map(IMPORTER_NAMES))[
                     ["scenario", "importer", "baseline_landed", "scenario_added_duty", "landed_cost_change_pct"]],
                 hide_index=True, width="stretch",
                 column_config={"scenario": "Scenario", "importer": "Importer",
                                "baseline_landed": st.column_config.NumberColumn("Baseline landed", format="dollar"),
                                "scenario_added_duty": st.column_config.NumberColumn("Added duty", format="dollar"),
                                "landed_cost_change_pct": st.column_config.NumberColumn("Change (%)",
                                                                                        format="%.1f")})
