"""Run all analytics against the warehouse, write marts tables, CSV outputs and outputs/metrics.json."""
from __future__ import annotations

import json
from datetime import date

import pandas as pd
import yaml

from analytics import corrections, drawback, filing_calendar, fta, refund_triage, s122_calendar, scenario
from common.labels import ROUTE_REVIEW, STATE_READY, STATE_STEP
from common.paths import CONFIG, OUTPUTS
from common.tariff_stack import Stack
from warehouse.build import connect, run_sql_dir


def _save(con, df: pd.DataFrame, table: str, csv: str | None = None) -> None:
    con.register("tmp_df", df)
    con.execute(f"CREATE OR REPLACE TABLE marts.{table} AS SELECT * FROM tmp_df")
    con.unregister("tmp_df")
    if csv:
        df.to_csv(OUTPUTS / csv, index=False)


def main() -> dict:
    OUTPUTS.mkdir(exist_ok=True)
    rules = refund_triage.load_rules()
    acfg = yaml.safe_load((CONFIG / "analytics.yaml").read_text())
    as_of = date.fromisoformat(rules["as_of_date"])
    con = connect()
    # ORDER BY everywhere: DuckDB scans in parallel, and tie-breaking downstream must not depend on row order
    entries = con.execute("SELECT * FROM marts.fct_entry ORDER BY entry_number").df()
    lines = con.execute("SELECT * FROM marts.fct_entry_line ORDER BY entry_number, line_number").df()
    parts = con.execute("SELECT * FROM marts.dim_part ORDER BY importer_id, part_number").df()
    exports = con.execute("SELECT * FROM staging.stg_exports ORDER BY export_id").df()
    dq = con.execute("""
        SELECT entry_number, STRING_AGG(DISTINCT check_id, ';' ORDER BY check_id) AS dq_review_flags
        FROM marts.dq_exceptions
        WHERE check_id IN ('V04_DUPLICATE_LINE', 'V06_CH99_MISSING', 'V07_CH99_OUT_OF_WINDOW',
                           'V05_VALUE_MISMATCH', 'V03_ORIGIN_MISMATCH', 'V09_HEADER_LINE_RECON')
        GROUP BY entry_number""").df()

    # 1. refund triage
    t = refund_triage.triage(entries, rules, dq)
    # the same entries under the rules as they stood before the 2026-12-18 class order (D081): gives each
    # class-route entry its fallback route and deadline, and the "what moved" table
    t_before = refund_triage.triage(entries, refund_triage.load_rules(disable=(refund_triage.CLASS_RULE,)), dq)
    fb = t_before.set_index("entry_number")
    is_class = t.path_id.eq(refund_triage.CLASS_RULE)
    t["fallback_route"] = t.entry_number.map(fb.route).where(is_class)
    t["fallback_deadline_date"] = t.entry_number.map(fb.deadline_date).where(is_class)
    s = refund_triage.summary(t)
    a = refund_triage.action_list(t)
    _save(con, t, "refund_triage", "refund_triage_entries.csv")
    _save(con, s, "refund_summary", "refund_summary.csv")
    _save(con, a, "refund_action_list", "refund_action_list.csv")  # every entry: a download is a whole list
    moved = refund_triage.what_moved(t_before, t)
    moved.to_csv(OUTPUTS / "refund_what_moved.csv", index=False)

    # 2. drawback
    other8 = set(con.execute("""SELECT DISTINCT hts8 FROM ref.hts
                                 WHERE LOWER(description_8digit) LIKE 'other%'""").df().hts8)
    stack = Stack()
    hts = con.execute("SELECT hts10, general_rate_pct, usmca_free FROM ref.hts").df()
    # duty columns that count toward drawback: programs marked drawback_eligible in config/tariff_stack.yaml
    col_of = {"SECTION_301_CN": "s301_duty", "SECTION_122": "s122_duty", "SECTION_301_BR": "s301br_duty",
              "SECTION_301_FL": "s301fl_duty"}
    eligible_cols = tuple(col_of[p["id"]] for p in stack.cfg["programs"] if p["id"] in col_of and p["drawback_eligible"])
    # the claim ledger itself is step 6, after the correction router, because it flags lines with an open correction

    # 3. FTA utilization
    missed, fs = fta.utilization(lines, parts, acfg["fta"], as_of, stack, hts)
    _save(con, missed, "fta_missed_claims", "fta_missed_claims.csv")
    _save(con, fs, "fta_summary", "fta_summary.csv")

    # 4. scenarios
    sc = acfg["scenario"]
    w0, w1 = scenario.window(sc, as_of)
    base = scenario.base_frame(lines, entries, w0, w1, stack, as_of, hts)
    runs = pd.concat([scenario.apply(base, spec, stack, as_of, hts) for spec in sc["presets"]], ignore_index=True)
    by_imp = scenario.summarize(runs, ["scenario_key", "scenario", "importer_id"])
    by_ctry = scenario.summarize(runs, ["scenario_key", "scenario", "country_of_origin"])
    _save(con, by_imp, "scenario_by_importer", "scenario_by_importer.csv")
    _save(con, by_ctry, "scenario_by_country", "scenario_by_country.csv")

    # 5. correction router: every routable exception gets a tool, an owner, a deadline and a signed duty impact
    exc_all = con.execute("SELECT * FROM marts.dq_exceptions ORDER BY check_id, entry_number, line_number").df()
    invoices = con.execute("SELECT invoice_number, invoice_line, invoice_value FROM staging.stg_invoices").df()
    brokers = con.execute("SELECT * FROM marts.dim_broker ORDER BY broker_id").df()
    cand = corrections.build(exc_all, lines.copy(), entries.copy(), parts, invoices, brokers, t, hts, as_of, stack=stack)
    cact = corrections.action_list(cand)
    _save(con, cand.drop(columns=["abs_impact"]), "correction_candidates", "correction_candidates.csv")
    _save(con, cact.drop(columns=["abs_impact"]), "correction_action_list", "correction_action_list.csv")
    _save(con, corrections.summary(cand), "corrections_summary", "corrections_summary.csv")
    _save(con, corrections.psc_requests(cact), "psc_requests_by_broker", "psc_requests_by_broker.csv")
    _save(con, corrections.broker_error_rates(cand, entries, lines), "broker_error_rates", "broker_error_rates.csv")

    # 6. drawback claim ledger: every export shipment placed on import lines under a provision and a method
    drules = drawback.load_rules()
    imp = drawback.import_lines(lines, drules, as_of, other8, eligible_cols)
    m, unplaced = drawback.run(imp, exports, drules, other8)
    moves_duty = cand[cand.tool.ne("CLOSED") & cand.duty_impact.ne(0)]
    m = drawback.add_flags(m, set(t.entry_number),
                           {(e, int(ln)) for e, ln in zip(moves_duty.entry_number, moves_duty.line_number, strict=True)})
    ds = drawback.summary(m, exports, unplaced)
    dprog = drawback.by_program(m, {"base_duty": "Column 1 duty", "s301_duty": "Section 301, China",
                                    "s122_duty": "Section 122", "s301br_duty": "Section 301, Brazil",
                                    "s301fl_duty": "Section 301, forced labor"})
    dbridge = drawback.bridge(imp, exports, drules, other8, m)
    dorders = drawback.compare_orders(imp, exports, drules, other8)
    dgaps = drawback.proof_gaps(m, drules)
    dcal = drawback.calendar(m)
    _save(con, m, "drawback_matches", "drawback_matches.csv")
    _save(con, ds, "drawback_summary", "drawback_summary.csv")
    _save(con, dprog, "drawback_by_program", "drawback_by_program.csv")
    _save(con, dgaps, "drawback_proof_gaps", "drawback_proof_gaps.csv")
    dbridge.to_csv(OUTPUTS / "drawback_bridge.csv", index=False)
    dorders.to_csv(OUTPUTS / "drawback_order_comparison.csv", index=False)
    dcal.to_csv(OUTPUTS / "drawback_calendar.csv", index=False)
    unplaced.to_csv(OUTPUTS / "drawback_unplaced_exports.csv", index=False)

    # 7. Section 122 refund-preservation calendar (after the router and the ledger: it reads both)
    srules = s122_calendar.load_rules()
    ieepa_review = set(t.loc[t.path_id == "REVIEW_OUTSIDE_WINDOW", "entry_number"])   # IEEPA line is itself a filing error
    scal = s122_calendar.build(entries, cand, m, set(t.entry_number), brokers, as_of, srules, ieepa_review=ieepa_review)
    sact = s122_calendar.action_list(scal)
    ssoon = s122_calendar.liquidating_soon(scal, as_of, 30)
    _save(con, scal, "s122_calendar", "s122_calendar.csv")
    _save(con, sact, "s122_action_list", "s122_action_list.csv")
    ssoon.to_csv(OUTPUTS / "s122_liquidating_30d.csv", index=False)
    s122_calendar.summary(scal).to_csv(OUTPUTS / "s122_summary.csv", index=False)

    # 8. one filing calendar across the four lists: every filing with a last day, whole and per importer
    fcal = filing_calendar.build(t, cand, scal, m, entries, brokers, as_of)
    _save(con, fcal, "filing_calendar", "filing_calendar.csv")
    for imp_id in sorted(fcal.importer_id.unique()):
        fcal[fcal.importer_id == imp_id].to_csv(OUTPUTS / filing_calendar.importer_file(imp_id), index=False)

    run_sql_dir(con, "40_analytics")
    by_prog = con.execute("""SELECT entry_month, duty_program, SUM(duty) AS duty, SUM(tariff_rows) AS tariff_rows
                             FROM marts.duty_by_program_month GROUP BY entry_month, duty_program
                             ORDER BY entry_month, duty_program""").df()
    by_prog.to_csv(OUTPUTS / "duty_by_program_month.csv", index=False)
    stack_checks = con.execute("""SELECT check_id, COUNT(*) AS exceptions, SUM(duty_at_stake) AS duty_at_stake
                                  FROM marts.dq_exceptions
                                  WHERE check_id IN ('V11_S232_S301FL_STACKED', 'V12_S122_OUT_OF_WINDOW',
                                                     'V13_S301FL_CAP_IGNORED', 'V14_S301FL_MISSING')
                                  GROUP BY check_id ORDER BY check_id""").df()
    con.close()
    metrics = build_metrics(entries, lines, t, s, ds, fs, by_imp, rules)
    metrics["corrections"] = corrections_metrics(cand, cact)
    metrics["drawback"] = drawback_metrics(m, unplaced, exports, drules, dbridge, dorders, dgaps, dprog, dcal)
    metrics["s122"] = s122_metrics(scal, ssoon, as_of, ieepa_review)
    metrics["calendar"] = filing_calendar.metrics(fcal)
    metrics["headline"]["drawback_estimate"] = metrics["drawback"]["claimable"]
    metrics["headline"]["drawback_exports_total"] = int(len(exports))
    metrics["duty_by_program"] = by_prog.groupby("duty_program").duty.sum().round(2).to_dict()
    stack_cand = cand[cand.check_id.isin(stack_checks.check_id)]
    by_check = stack_cand.groupby("check_id").duty_impact.agg(lambda v: "not owed" if (v >= 0).all() else "owed")
    stack_checks["direction"] = stack_checks.check_id.map(by_check)       # each check runs one way only
    assert set(stack_checks.direction) <= {"not owed", "owed"} and stack_checks.direction.notna().all()
    metrics["stack_checks"] = stack_checks.to_dict("records")
    metrics["stack_not_owed"] = float(stack_cand.duty_impact.clip(lower=0).sum())
    metrics["stack_owed"] = float(-stack_cand.duty_impact.clip(upper=0).sum())
    metrics["scenario_window"] = {"start": str(w0), "end": str(w1)}
    metrics["headline"]["fta_stack_duty_avoidable"] = float(fs.stack_duty_avoidable.sum())
    metrics["what_moved"] = moved.to_dict("records")
    metrics["routes_before_class_order"] = (t_before.groupby("route").agg(
        entries=("entry_number", "count"), ieepa_duty=("ieepa_duty", "sum")).reset_index().to_dict("records"))
    (OUTPUTS / "analytics_metrics.json").write_text(json.dumps(metrics, indent=1, default=str))
    print(json.dumps(metrics["headline"], indent=1, default=str))
    return metrics


def s122_metrics(cal: pd.DataFrame, soon: pd.DataFrame, as_of: date, ieepa_review: set[str] | None = None) -> dict:
    """Totals for the Section 122 page. "In dispute" is surcharge paid inside its window; the rest is filing error.

    ieepa_review: entries whose IEEPA duty line is itself a filing error (the "Review filing first" route)."""
    ieepa_review = ieepa_review or set()
    d, err = cal[cal.in_dispute], cal[~cal.in_dispute]
    open_ = d[d.liquidation_date.isna()]
    pending = d.ieepa_refund_pending & d.liquidation_date.isna()
    days_to_liq = open_.scheduled_liquidation_date.map(lambda x: (x - as_of).days)

    def within(n):
        s = open_[days_to_liq.between(0, n)]
        return {"entries": int(len(s)), "duty": float(s.s122_duty.sum())}

    by_step = (cal.groupby(["in_dispute", "state", "state_label", "next_step", "next_step_label", "confidence"])
                  .agg(entries=("entry_number", "size"), duty=("s122_duty", "sum"), earliest=("next_date", "min"),
                       latest=("next_date", "max")).reset_index())
    by_importer = (d.groupby(["importer_id", "importer_name"])
                    .agg(entries=("entry_number", "size"), duty=("s122_duty", "sum"),
                         drawback=("drawback_s122_refund", "sum"), earliest=("next_date", "min")).reset_index())
    imp30 = open_[days_to_liq.between(0, 30)].groupby("importer_id").agg(n=("entry_number", "size"), duty=("s122_duty", "sum"))
    by_importer["liq_30d_entries"] = by_importer.importer_id.map(imp30.n).fillna(0).astype(int)
    by_importer["liq_30d_duty"] = by_importer.importer_id.map(imp30.duty).fillna(0.0)
    return {
        "entries": int(len(cal)), "duty": float(cal.s122_duty.sum()),
        "in_dispute_entries": int(len(d)), "in_dispute_duty": float(d.s122_duty.sum()),
        "outside_window_entries": int(len(err)), "outside_window_duty": float(err.s122_duty.sum()),
        "liquidated_in_dispute_entries": int(d.liquidation_date.notna().sum()),
        "liquidating_30d": within(30), "liquidating_90d": within(90),
        "first_scheduled_liquidation": str(open_.scheduled_liquidation_date.min()) if len(open_) else "",
        "last_scheduled_liquidation": str(open_.scheduled_liquidation_date.max()) if len(open_) else "",
        "extended_entries": int((d.state == s122_calendar.EXTENDED).sum()),
        "extended_duty": float(d[d.state == s122_calendar.EXTENDED].s122_duty.sum()),
        "earliest_court_deadline": str(d.court_action_deadline_date.min()) if len(d) else "",
        "drawback_alternative": float(d.drawback_s122_refund.sum()),
        "drawback_alternative_entries": int((d.drawback_s122_refund > 0).sum()),
        # the drawback ledger's Section 122 total also covers surcharge on the filing-error entries
        "drawback_all": float(cal.drawback_s122_refund.sum()),
        "drawback_outside_window": float(err.drawback_s122_refund.sum()),
        "ieepa_pending_entries": int(pending.sum()),
        "ieepa_pending_review_entries": int((pending & d.entry_number.isin(ieepa_review)).sum()),
        "sheet_rows": int(len(soon)),
        "by_step": by_step.to_dict("records"), "by_importer": by_importer.to_dict("records"),
        "by_month": s122_calendar.by_month(cal).to_dict("records"),
    }


def drawback_metrics(m, unplaced, exports, rules, bridge, orders, gaps, prog, cal) -> dict:
    """Totals for the drawback page and the docs. "Claimable" leaves out the rows that still need inventory records."""
    c, n = m[m.claim_status == drawback.CLAIMABLE], m[m.claim_status == drawback.NEEDS_RECORDS]
    sub, direct = c[c.method == drawback.SUBSTITUTION], c[c.method == drawback.DIRECT]
    usmca = exports.destination_country.isin(set(rules["methods"][drawback.SUBSTITUTION]["not_an_exportation_to"]))
    has_lot = exports.lot_entry_number.notna()

    def total(d, col="estimated_drawback"):
        return float(d[col].sum())

    def lines_of(d):
        return int(d[["entry_number", "line_number"]].drop_duplicates().shape[0])

    by_importer = []
    for imp_id in sorted(exports.importer_id.unique()):
        ci, ni = c[c.importer_id == imp_id], n[n.importer_id == imp_id]
        xi = exports.importer_id == imp_id
        by_importer.append({
            "importer_id": imp_id, "claimable": total(ci),
            "substitution": total(ci[ci.method == drawback.SUBSTITUTION]),
            "direct": total(ci[ci.method == drawback.DIRECT]), "needs_records": total(ni),
            "held_back_by_limit": total(ci, "held_back_by_limit"), "ieepa_excluded": total(ci, "ieepa_excluded"),
            "cape_first_entries": int(ci[ci.cape_first].entry_number.nunique()),
            "cape_first_drawback": total(ci[ci.cape_first]),
            "exports_total": int(xi.sum()), "exports_usmca": int((xi & usmca).sum()),
            "exports_usmca_no_lot": int((xi & usmca & ~has_lot).sum()), "exports_other": int((xi & ~usmca).sum()),
            "import_lines_designated": lines_of(ci)})
    return {
        # by state (common.labels): what can be claimed with nothing ahead of it, and what follows another filing
        "ready": total(c[c.state == STATE_READY]), "after_filing": total(c[c.state == STATE_STEP]),
        "after_both": total(c[c.cape_first & c.open_correction]),
        "ready_designations": int((c.state == STATE_READY).sum()),
        "claimable": total(c), "substitution": total(sub), "direct": total(direct), "needs_records": total(n),
        "held_back_by_limit": total(sub, "held_back_by_limit"), "substitution_designations": int(len(sub)),
        "limit_binds_designations": int((sub.limited_by == drawback.LIMIT_EXPORT).sum()),
        "ieepa_excluded": total(c, "ieepa_excluded"), "s232_excluded": total(c, "s232_excluded"),
        "exports_total": int(len(exports)), "exports_usmca": int(usmca.sum()), "exports_other": int((~usmca).sum()),
        "exports_usmca_with_lot": int((usmca & has_lot).sum()), "exports_usmca_no_lot": int((usmca & ~has_lot).sum()),
        "exports_claimable": int(c.export_id.nunique()), "exports_needs_records": int(n.export_id.nunique()),
        "exports_not_fully_placed": int(unplaced.export_id.nunique()),
        "exports_lot_without_duty": int(unplaced[unplaced.reason == drawback.NO_DUTY_ON_LOT].export_id.nunique()),
        "exports_no_import_for_substitution": int(unplaced[unplaced.reason == drawback.NO_IMPORT_FOR_KEY].export_id.nunique()),
        "import_lines_designated": lines_of(c), "entries_designated": int(c.entry_number.nunique()),
        "direct_lines": lines_of(direct),
        "cape_first_entries": int(c[c.cape_first].entry_number.nunique()), "cape_first_drawback": total(c[c.cape_first]),
        "open_correction_designations": int(c.open_correction.sum()), "open_correction_drawback": total(c[c.open_correction]),
        "earliest_claim_deadline": str(c.claim_deadline_date.min()) if len(c) else "",
        "first_published_estimate": float(bridge.claimable_drawback.iloc[0]),
        "bridge": bridge.to_dict("records"), "orders": orders.to_dict("records"),
        "gaps": drawback.gap_summary(gaps).to_dict("records"), "by_program": prog.to_dict("records"),
        "calendar": cal.to_dict("records"), "by_importer": by_importer,
    }


def corrections_metrics(c: pd.DataFrame, a: pd.DataFrame) -> dict:
    """Totals for the corrections page and the docs. Dollars are duty other than IEEPA."""
    open_ = c[c.tool.ne("CLOSED")]
    over, under = open_[open_.direction == "overpayment"], open_[open_.direction == "underpayment"]
    closed = c[c.tool.eq("CLOSED")]
    psc = a[a.tool.eq("PSC")]
    psc30 = psc[psc.days_remaining.between(0, 30)]
    due30 = a[a.days_remaining.between(0, 30)]
    by_tool = (c.groupby(["tool", "tool_label"]).agg(
        lines=("line_number", "size"), entries=("entry_number", "nunique"),
        overpaid=("duty_impact", lambda s: float(s[s > 0].sum())), underpaid=("duty_impact", lambda s: float(abs(s[s < 0].sum()))),
        earliest_deadline=("deadline_date", "min")).reset_index())
    by_broker = (a.groupby(["broker_id", "broker_name"]).agg(
        candidates=("line_number", "size"), psc_lines=("tool", lambda s: int((s == "PSC").sum())),
        overpaid=("duty_impact", lambda s: float(s[s > 0].sum())), underpaid=("duty_impact", lambda s: float(abs(s[s < 0].sum()))),
        due_30d=("days_remaining", lambda s: int(s.between(0, 30).sum()))).reset_index())
    return {
        "candidates": int(len(c)), "entries": int(c.entry_number.nunique()),
        "open_lines": int(len(open_)), "open_entries": int(open_.entry_number.nunique()),
        "overpaid_open": float(over.duty_impact.sum()), "overpaid_open_lines": int(len(over)),
        "underpaid_open": float(-under.duty_impact.sum()), "underpaid_open_lines": int(len(under)),
        # the open lines split three ways: duty changes; a correction with no duty change; nothing left to file
        "dollar_open_lines": int(len(over) + len(under)),
        "fix_at_source_lines": int(open_.tool.eq("FIX_AT_SOURCE").sum()),
        "no_duty_open_lines": int(len(open_) - len(over) - len(under) - open_.tool.eq("FIX_AT_SOURCE").sum()),
        "closed_overpaid": float(closed[closed.duty_impact > 0].duty_impact.sum()), "closed_lines": int(len(closed)),
        "psc_lines": int(len(psc)), "psc_entries": int(psc.entry_number.nunique()),
        "psc_30d_lines": int(len(psc30)),
        "due_30d_lines": int(len(due30)),
        # dollars are kept per direction: duty to recover and duty owed are never added together
        "due_30d_recover": float(due30.duty_impact.clip(lower=0).sum()),
        "due_30d_owed": float(-due30.duty_impact.clip(upper=0).sum()),
        "prior_disclosure_underpaid": float(-open_[open_.tool.eq("PRIOR_DISCLOSURE")].duty_impact.clip(upper=0).sum()),
        "dollar_open_distinct_lines": int(pd.concat([over, under])[["entry_number", "line_number"]].drop_duplicates().shape[0]),
        "due_30d_dollar_lines": int(due30.duty_impact.ne(0).sum()),
        "psc_before_cape_lines": int(a.note.str.contains("CAPE", na=False).sum()),
        "by_tool": by_tool.to_dict("records"), "by_broker": by_broker.to_dict("records"),
    }


def build_metrics(entries, lines, t, s, ds, fs, by_imp, rules) -> dict:
    path_tot = t.groupby("path_id").agg(entries=("entry_number", "count"), ieepa_duty=("ieepa_duty", "sum"))
    imp_tot = t.groupby("importer_id").ieepa_duty.sum()
    urgent = t[t.days_remaining.between(0, 90)]  # open deadlines only; passed ones are reported separately
    cape_any = t[t.path_id.str.startswith("CAPE")]  # Phase 1 and Phase 3 (CIT plaintiff) together
    flagged = t[t.dq_review_flags.ne("")]  # at least one data-quality flag that can change the claim
    no_dl = t[t.deadline_bucket == refund_triage.NO_DEADLINE]
    passed = t[t.deadline_bucket == refund_triage.DEADLINE_PASSED]
    return {
        "as_of_date": rules["as_of_date"],
        "headline": {
            "entries": int(len(entries)), "lines": int(len(lines)),
            "first_entry_date": str(pd.to_datetime(entries.entry_date).min().date()),
            "last_entry_date": str(pd.to_datetime(entries.entry_date).max().date()),
            "entered_value": float(entries.line_entered_value.sum()),
            "total_duty": float(entries.line_total_duty.sum()),
            "ieepa_entries": int(len(t)), "ieepa_lines": int((lines.ieepa_duty > 0).sum()),
            "ieepa_duty_total": float(t.ieepa_duty.sum()),
            "cape_any_phase_duty": float(cape_any.ieepa_duty.sum()), "cape_any_phase_entries": int(len(cape_any)),
            "urgent_90d_duty": float(urgent.ieepa_duty.sum()), "urgent_90d_entries": int(len(urgent)),
            "dq_flagged_duty": float(flagged.ieepa_duty.sum()), "dq_flagged_entries": int(len(flagged)),
            "no_deadline_duty": float(no_dl.ieepa_duty.sum()), "no_deadline_entries": int(len(no_dl)),
            "deadline_passed_duty": float(passed.ieepa_duty.sum()), "deadline_passed_entries": int(len(passed)),
            "importers": int(t.importer_id.nunique()),
            "fta_base_duty_overpaid": float(fs.base_duty_overpaid.sum()),
            "fta_base_duty_recoverable": float(fs.base_duty_recoverable.sum()),
        },
        "ieepa_by_state": t.groupby("state").agg(entries=("entry_number", "count"), ieepa_duty=("ieepa_duty", "sum"))
                           .reset_index().to_dict("records"),
        "ieepa_step_first": {
            "review_route": float(t[(t.state == STATE_STEP) & (t.route == ROUTE_REVIEW)].ieepa_duty.sum()),
            "flagged_cape": float(t[(t.state == STATE_STEP) & (t.route != ROUTE_REVIEW)].ieepa_duty.sum()),
            "due_90d": float(t[(t.state == STATE_STEP) & t.days_remaining.between(0, 90)].ieepa_duty.sum())},
        "ieepa_ready_due_90d": float(t[(t.state == STATE_READY) & t.days_remaining.between(0, 90)].ieepa_duty.sum()),
        "ieepa_by_path": path_tot.reset_index().to_dict("records"),
        "ieepa_by_route": t.groupby("route").agg(entries=("entry_number", "count"), ieepa_duty=("ieepa_duty", "sum"))
                           .reset_index().to_dict("records"),
        "ieepa_by_bucket": t.groupby("deadline_bucket").agg(entries=("entry_number", "count"),
                                                             ieepa_duty=("ieepa_duty", "sum"))
                            .reset_index().to_dict("records"),
        "ieepa_by_importer": imp_tot.to_dict(),
        "refund_summary": s.to_dict("records"),
        "drawback_summary": ds.to_dict("records"),
        "fta_summary": fs.to_dict("records"),
        "scenario_by_importer": by_imp.to_dict("records"),
    }


if __name__ == "__main__":
    main()
