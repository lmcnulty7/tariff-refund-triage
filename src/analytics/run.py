"""Run all analytics against the warehouse, write marts tables, CSV outputs and outputs/metrics.json."""
from __future__ import annotations

import json
from datetime import date

import pandas as pd
import yaml

from analytics import corrections, drawback, fta, refund_triage, scenario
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
    _save(con, a.head(500), "refund_action_list", "refund_action_list.csv")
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
    m, ds = drawback.screen(lines, exports, acfg["drawback"], as_of, other8, eligible_cols)
    _save(con, m, "drawback_matches", "drawback_matches.csv")
    _save(con, ds, "drawback_summary", "drawback_summary.csv")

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
    _save(con, cact.drop(columns=["abs_impact"]).head(1000), "correction_action_list", "correction_action_list.csv")
    _save(con, corrections.summary(cand), "corrections_summary", "corrections_summary.csv")
    _save(con, corrections.psc_requests(cact), "psc_requests_by_broker", "psc_requests_by_broker.csv")
    _save(con, corrections.broker_error_rates(cand, entries, lines), "broker_error_rates", "broker_error_rates.csv")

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
    metrics["duty_by_program"] = by_prog.groupby("duty_program").duty.sum().round(2).to_dict()
    metrics["stack_checks"] = stack_checks.to_dict("records")
    metrics["scenario_window"] = {"start": str(w0), "end": str(w1)}
    metrics["headline"]["fta_stack_duty_avoidable"] = float(fs.stack_duty_avoidable.sum())
    metrics["what_moved"] = moved.to_dict("records")
    metrics["routes_before_class_order"] = (t_before.groupby("route").agg(
        entries=("entry_number", "count"), ieepa_duty=("ieepa_duty", "sum")).reset_index().to_dict("records"))
    (OUTPUTS / "analytics_metrics.json").write_text(json.dumps(metrics, indent=1, default=str))
    print(json.dumps(metrics["headline"], indent=1, default=str))
    return metrics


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
        "closed_overpaid": float(closed[closed.duty_impact > 0].duty_impact.sum()), "closed_lines": int(len(closed)),
        "psc_lines": int(len(psc)), "psc_entries": int(psc.entry_number.nunique()),
        "psc_30d_lines": int(len(psc30)), "psc_30d_duty": float(psc30.duty_impact.abs().sum()),
        "due_30d_lines": int(len(due30)), "due_30d_duty": float(due30.duty_impact.abs().sum()),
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
            "drawback_estimate": float(ds.estimated_drawback.sum()) if len(ds) else 0.0,
            "drawback_if_all_exports_counted": float(ds.estimate_if_all_exports_counted.sum()) if len(ds) else 0.0,
            "drawback_exports_to_usmca": int(ds.exports_to_usmca_excluded.sum()) if len(ds) else 0,
            "drawback_exports_total": int(ds.exports_total.sum()) if len(ds) else 0,
            "fta_base_duty_overpaid": float(fs.base_duty_overpaid.sum()),
            "fta_base_duty_recoverable": float(fs.base_duty_recoverable.sum()),
        },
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
