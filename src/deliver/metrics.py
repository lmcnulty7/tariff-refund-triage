"""Consolidated metrics for the report, app and rendered docs (outputs/metrics.json)."""
from __future__ import annotations

import json
import math

import pandas as pd
import yaml

from common.labels import (
    CHECK_PHRASES,
    IMPORTER_NAMES,
    ROUTE_CAPE,
    ROUTE_CIT,
    ROUTE_CLASS,
    ROUTE_ORDER,
    ROUTE_PROTEST,
    ROUTE_REVIEW,
    STATE_CLOSED,
    STATE_READY,
    STATE_STEP,
    STATE_WAITING,
    count_word,
)
from common.paths import CONFIG, OUTPUTS

__all__ = ["IMPORTER_NAMES", "ROUTE_ORDER", "build", "headline_sentence", "pct", "usd"]
# Detail inside the CAPE route, for prose that needs the phase (Phase 3 for an importer with its own case).
CAPE_NOW_PATHS = ("CAPE_PHASE_1", "CAPE_PHASE_1_RECENT_LIQ", "CAPE_AFTER_PROTEST_WITHDRAWAL")
ROUTE_KEYS = [("cape", ROUTE_CAPE), ("class", ROUTE_CLASS), ("protest", ROUTE_PROTEST), ("cit", ROUTE_CIT),
              ("review", ROUTE_REVIEW)]


def usd(x: float, digits: int = 1, toward: str | None = None) -> str:
    """Short dollar text. toward="down" or "up" rounds in that direction at the precision shown, for figures that
    must not be rounded in the reader's favour (money to recover goes down, money owed or lost goes up)."""
    x = float(x)
    unit, suffix, nd = ((1e9, "B", 2) if abs(x) >= 1e9 else (1e6, "M", digits) if abs(x) >= 1e6
                        else (1e3, "K", 0) if abs(x) >= 1e3 else (1.0, "", 0))
    v = x / unit
    if toward:
        step = 10 ** nd
        scaled = round(v * step, 6)                  # 6 places absorb binary noise before the directed rounding
        v = (math.floor(scaled) if toward == "down" else math.ceil(scaled)) / step
    return f"${v:,.{nd}f}{suffix}"


def usd_down(x: float, digits: int = 1) -> str:
    return usd(x, digits, "down")


def usd_up(x: float, digits: int = 1) -> str:
    return usd(x, digits, "up")


def pct(x: float, digits: int = 0) -> str:
    return f"{100 * float(x):.{digits}f}%"


def headline_sentence(tx: dict) -> str:
    """The one sentence a reader should leave with. Every number comes from metrics.json."""
    return (f"{tx['ieepa_total']} of IEEPA duty was paid: {tx['ieepa_ready']} is ready to claim, {tx['ieepa_step']} "
            f"needs a filing error settled first, {tx['ieepa_waiting']} waits for CBP and {tx['ieepa_closed']} is past "
            f"its last day.")


def build() -> dict:
    a = json.loads((OUTPUTS / "analytics_metrics.json").read_text())
    v = json.loads((OUTPUTS / "validation_summary.json").read_text())
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    sc = v["scorecard"]
    # pooled over every planted defect: the share of planted errors caught, and the share of flags that were real
    v["pooled_recall"] = sum(r["true_positives"] for r in sc) / sum(r["injected"] for r in sc)
    v["pooled_precision"] = sum(r["true_positives"] for r in sc) / sum(r["flagged"] for r in sc)
    v["checks"] = len(v["exceptions_by_check"])
    by_route = t.groupby("route").agg(entries=("entry_number", "count"), duty=("ieepa_duty", "sum"))
    by_imp_route = t.groupby(["importer_id", "route"]).ieepa_duty.sum()
    h = a["headline"]
    m = {"as_of_date": a["as_of_date"], "headline": h, "validation": v, "analytics": a,
         "by_route": {g: {"entries": int(r.entries), "duty": float(r.duty)} for g, r in by_route.iterrows()},
         "by_importer_route": {f"{i}|{g}": float(x) for (i, g), x in by_imp_route.items()}}
    m["text"] = text_values(m, t)
    (OUTPUTS / "metrics.json").write_text(json.dumps(m, indent=1, default=str))
    return m


def text_values(m: dict, t: pd.DataFrame) -> dict:
    """Formatted strings used by the templates ({{key}} placeholders)."""
    h, v, a = m["headline"], m["validation"], m["analytics"]
    sc = {r["check_id"]: r for r in v["scorecard"]}
    g = m["by_route"]
    out = {
        "as_of": m["as_of_date"], "entries": f"{h['entries']:,}", "lines": f"{h['lines']:,}",
        "entered_value": usd(h["entered_value"]), "total_duty": usd(h["total_duty"]),
        "ieepa_total": usd(h["ieepa_duty_total"]), "ieepa_entries": f"{h['ieepa_entries']:,}",
        "ieepa_lines": f"{h['ieepa_lines']:,}",
        "ieepa_share_of_duty": pct(h["ieepa_duty_total"] / h["total_duty"]),
        "cape_any_phase": usd(h["cape_any_phase_duty"]), "cape_any_phase_entries": f"{h['cape_any_phase_entries']:,}",
        "cape_any_phase_share": pct(h["cape_any_phase_duty"] / h["ieepa_duty_total"]),
        "urgent_90d": usd(h["urgent_90d_duty"]), "urgent_90d_entries": f"{h['urgent_90d_entries']:,}",
        "drawback": usd(h["drawback_estimate"]), "fta_overpaid": usd(h["fta_base_duty_overpaid"]),
        "fta_recoverable": usd(h["fta_base_duty_recoverable"]),
        "exceptions_total": f"{v['exceptions_total']:,}",
        "macro_precision": f"{v['macro_precision']:.3f}", "macro_recall": f"{v['macro_recall']:.3f}",
        "fuzzy_only_precision": f"{v['near_dup_fuzzy_only_precision']:.2f}",
        "fuzzy_only_pairs": str(v["near_dup_fuzzy_only_pairs"]),
        "importers_word": count_word(h["importers"]),
        "dq_flagged": usd(h["dq_flagged_duty"]), "dq_flagged_entries": f"{h['dq_flagged_entries']:,}",
        "no_deadline": usd(h["no_deadline_duty"]), "no_deadline_entries": f"{h['no_deadline_entries']:,}",
        "deadline_passed": usd(h["deadline_passed_duty"]),
        "deadline_passed_entries": f"{h['deadline_passed_entries']:,}",
        "checks": str(v["checks"]), "checks_word": count_word(v["checks"]),
        "pooled_recall": pct(v["pooled_recall"], 1), "pooled_precision": pct(v["pooled_precision"], 1),
        "planted_defects": f"{sum(r['injected'] for r in v['scorecard']):,}",
    }
    # the IEEPA total split by state (common.labels): the four parts add to the total, so they are rounded to
    # the nearest unit like it, not against the reader
    st = {r["state"]: r for r in a["ieepa_by_state"]}
    for key, state in (("ready", STATE_READY), ("step", STATE_STEP), ("waiting", STATE_WAITING), ("closed", STATE_CLOSED)):
        r = st.get(state, {"ieepa_duty": 0.0, "entries": 0})
        out[f"ieepa_{key}"], out[f"ieepa_{key}_entries"] = usd(r["ieepa_duty"]), f"{r['entries']:,}"
    out["ieepa_ready_90d"] = usd(a["ieepa_ready_due_90d"])
    out["ieepa_step_90d"] = usd(a["ieepa_step_first"]["due_90d"])
    out["ieepa_step_flagged"] = usd(a["ieepa_step_first"]["flagged_cape"])
    out["ieepa_step_review"] = usd(a["ieepa_step_first"]["review_route"])
    out["headline_sentence"] = headline_sentence(out)
    out["trust_sentence"] = (f"{out['checks']} automated checks caught {out['pooled_recall']} of planted filing errors "
                             f"with {out['pooled_precision']} precision.")
    out["also_found_sentence"] = (
        f"Also found: {out['drawback']} of duty drawback identified on re-exported goods, "
        f"and {out['fta_overpaid']} of duty overpaid on USMCA-eligible goods filed without the claim "
        f"({out['fta_recoverable']} still claimable).")
    out["also_found_sentence"] = out["also_found_sentence"]
    # sourced notes kept in config so a rule change is a config edit: what moved after the analysis date
    # (D070), and how the drawback estimate treats exports to Canada and Mexico (D080)
    rules = yaml.safe_load((CONFIG / "refund_rules.yaml").read_text())
    out["rules_as_of_note"] = " ".join(rules["rule_changes"]["reader_note"].split()).format(as_of=out["as_of"])
    # what the 2026-12-18 class order moved: the same entries routed with and without the class rule (D081)
    before = {r["route"]: r for r in a["routes_before_class_order"]}
    rows = ["| Route | Before the order | With the order |", "|---|---:|---:|"]
    for label in ROUTE_ORDER:
        b, n = before.get(label, {"entries": 0, "ieepa_duty": 0}), g.get(label, {"entries": 0, "duty": 0})
        rows.append(f"| {label} | {usd(b['ieepa_duty'])} ({b['entries']:,} entries) | {usd(n['duty'])} ({n['entries']:,} entries) |")
    out["what_moved_table"] = "\n".join(rows)
    moved_in = [r for r in a["what_moved"] if r["route_after"] == ROUTE_CLASS and r["route_before"] != ROUTE_CLASS]
    out["class_moved_duty"] = usd(sum(r["ieepa_duty"] for r in moved_in))
    out["class_moved_entries"] = f"{sum(r['entries'] for r in moved_in):,}"
    out["what_moved_sentence"] = (
        f"The order moved {out['class_moved_entries']} entries ({out['class_moved_duty']} of IEEPA duty) off the "
        f"File protest and File at CIT routes: those importers no longer need to sue, and wait for CBP to open "
        f"CAPE Phase 3 to class members.")
    fbk = t[t.route == ROUTE_CLASS]
    fb_days = (pd.to_datetime(fbk.fallback_deadline_date) - pd.Timestamp(out["as_of"])).dt.days
    out["class_fallback_90d_duty"] = usd(fbk[fb_days.between(0, 90)].ieepa_duty.sum())
    out["class_fallback_90d_entries"] = f"{int(fb_days.between(0, 90).sum()):,}"
    # the 2026 duty stack (config/tariff_stack.yaml): duty by program and what the four stacking checks found
    dp = a["duty_by_program"]
    labels = {"SECTION_122": "Section 122 surcharge (2026-02-24 to 2026-07-23)",
              "SECTION_301_FL": "Section 301, forced labor (from 2026-07-24)",
              "SECTION_301_BR": "Section 301, Brazil (from 2026-07-22)",
              "SECTION_232_AUTO_PARTS": "Section 232, auto parts (modeled from 2026-02-24)",
              "SECTION_232_METALS": "Section 232, steel and aluminum articles (from 2026-04-06)",
              "SECTION_301": "Section 301, China", "IEEPA": "IEEPA (ended 2026-02-23)", "BASE": "Column 1 (base) duty"}
    order = ["BASE", "SECTION_301", "IEEPA", "SECTION_122", "SECTION_301_FL", "SECTION_301_BR",
             "SECTION_232_AUTO_PARTS", "SECTION_232_METALS"]
    total = sum(dp.values())
    out["duty_by_program_table"] = "\n".join(
        ["| Program | Duty | Share |", "|---|---:|---:|"]
        + [f"| {labels[k]} | {usd(dp.get(k, 0))} | {pct(dp.get(k, 0) / total)} |" for k in order])
    for key, k in [("s122", "SECTION_122"), ("s301fl", "SECTION_301_FL"), ("s301br", "SECTION_301_BR"),
                   ("s232_auto", "SECTION_232_AUTO_PARTS"), ("s232_metals", "SECTION_232_METALS")]:
        out[f"{key}_total"] = usd(dp.get(k, 0))
    out["stack_2026_total"] = usd(sum(dp.get(k, 0) for k in order[3:]))
    sk = a["stack_checks"]
    out["stack_exceptions"] = f"{sum(int(r['exceptions']) for r in sk):,}"
    # two figures, never one: duty paid that was not owed (comes back, rounded down) and duty owed that was not
    # filed (rounded up)
    out["stack_not_owed"], out["stack_owed"] = usd_down(a["stack_not_owed"]), usd_up(a["stack_owed"])
    out["stack_errors_sentence"] = (
        f"Four stacking checks found {out['stack_exceptions']} filing errors: {out['stack_not_owed']} of duty that "
        f"was paid and not owed, and {out['stack_owed']} that was owed and not filed.")
    out["stack_checks_table"] = "\n".join(
        ["| Check | Filing errors | Duty | Which is |", "|---|---:|---:|---|"]
        + [f"| {CHECK_PHRASES[r['check_id']]} | {int(r['exceptions']):,} | "
           f"{(usd_down if r['direction'] == 'not owed' else usd_up)(r['duty_at_stake'])} | {r['direction']} |"
           for r in sk])
    out["fta_stack_avoidable"] = usd(h["fta_stack_duty_avoidable"])
    out["data_start"], out["data_end"] = h["first_entry_date"][:7], h["last_entry_date"]
    out["stack_sentence"] = (
        f"From 2026-02-24, when IEEPA collection ended, the same importers paid {out['stack_2026_total']} under the "
        f"2026 duty stack: "
        f"the Section 122 surcharge ({out['s122_total']}), the two 2026 Section 301 actions "
        f"({out['s301fl_total']} and {out['s301br_total']}) and Section 232 on auto parts and metals "
        f"({out['s232_auto_total']} and {out['s232_metals_total']}). {out['stack_errors_sentence']}")
    # the 2026 tariffs page: a one-sentence headline, with the breakdown of the total as body text
    out["stack_headline_short"] = (
        f"Since IEEPA collection ended, the same importers paid {out['stack_2026_total']} under the 2026 duty stack; "
        f"{out['stack_exceptions']} filing errors left {out['stack_not_owed']} paid that was not owed and "
        f"{out['stack_owed']} owed and not filed.")
    out["stack_breakdown_sentence"] = (
        f"The {out['stack_2026_total']} was paid from 2026-02-24, the day after IEEPA collection ended: the Section "
        f"122 surcharge ({out['s122_total']}), the two 2026 Section 301 actions ({out['s301fl_total']} and "
        f"{out['s301br_total']}) and Section 232 on auto parts and metals ({out['s232_auto_total']} and "
        f"{out['s232_metals_total']}).")
    # correction router (config/correction_rules.yaml): what can still be fixed, by which tool and by when
    c = a["corrections"]
    out.update({
        "corr_candidates": f"{c['candidates']:,}", "corr_open_lines": f"{c['open_lines']:,}",
        "corr_open_entries": f"{c['open_entries']:,}", "corr_overpaid": usd_down(c["overpaid_open"], 2),
        "corr_overpaid_lines": f"{c['overpaid_open_lines']:,}", "corr_underpaid": usd_up(c["underpaid_open"], 2),
        "corr_underpaid_lines": f"{c['underpaid_open_lines']:,}", "corr_closed_overpaid": usd_up(c["closed_overpaid"], 2),
        "corr_dollar_lines": f"{c['dollar_open_lines']:,}", "corr_no_duty_lines": f"{c['no_duty_open_lines']:,}",
        "corr_fix_at_source_lines": f"{c['fix_at_source_lines']:,}",
        "corr_due30_dollar_lines": f"{c['due_30d_dollar_lines']:,}",
        "corr_closed_lines": f"{c['closed_lines']:,}", "corr_psc_lines": f"{c['psc_lines']:,}",
        "corr_psc_entries": f"{c['psc_entries']:,}", "corr_psc_30d_lines": f"{c['psc_30d_lines']:,}",
        "corr_due30_lines": f"{c['due_30d_lines']:,}",
        "corr_due30_recover": usd_down(c["due_30d_recover"]), "corr_due30_owed": usd_up(c["due_30d_owed"]),
        "corr_prior_disclosure": usd_up(c["prior_disclosure_underpaid"]),
        "corr_psc_before_cape": f"{c['psc_before_cape_lines']:,}",
    })
    # one sentence for the page headline; the rest is body text on the page and follows it in the docs
    out["corr_headline_short"] = (
        f"{out['corr_overpaid']} of overpaid duty can still be recovered and {out['corr_underpaid']} of underpaid "
        f"duty still has to be put right ({out['corr_prior_disclosure']} of it by prior disclosure), across "
        f"{out['corr_dollar_lines']} corrections.")
    out["corr_headline_detail"] = (
        f"Another {out['corr_no_duty_lines']} corrections change no duty, and {out['corr_fix_at_source_lines']} "
        f"errors can no longer be corrected on the entry and are fixed at source. {out['corr_due30_lines']} "
        f"corrections have a filing deadline within 30 days, {out['corr_due30_dollar_lines']} of them with duty at "
        f"stake.")
    out["corr_headline_sentence"] = f"{out['corr_headline_short']} {out['corr_headline_detail']}"
    out["corr_closed_sentence"] = (
        f"{out['corr_closed_overpaid']} of overpaid duty in {out['corr_closed_lines']} corrections can no longer be "
        f"recovered: the entries liquidated more than 180 days ago, or the one-year USMCA claim period has ended.")
    tools = ["PSC", "EXTENSION_THEN_PSC", "PROTEST", "CLAIM_1520D", "PRIOR_DISCLOSURE", "FIX_AT_SOURCE", "CLOSED"]
    bt = {r["tool"]: r for r in c["by_tool"]}
    out["corr_by_tool_table"] = "\n".join(
        ["| Tool | Corrections | Overpaid, to recover | Underpaid, owed | Earliest deadline |", "|---|---:|---:|---:|---|"]
        # recoverable overpayments are rounded down; on the Closed row the overpayment is lost, so it is rounded up
        + [f"| {bt[k]['tool_label']} | {bt[k]['lines']:,} | "
           f"{(usd_up if k == 'CLOSED' else usd_down)(bt[k]['overpaid'])} | {usd_up(bt[k]['underpaid'])} | "
           f"{bt[k]['earliest_deadline'] if isinstance(bt[k]['earliest_deadline'], str) else 'none'} |"
           for k in tools if k in bt])
    out["corr_by_broker_table"] = "\n".join(
        ["| Broker (fictional) | Open corrections | PSCs | Overpaid | Underpaid | Due within 30 days |",
         "|---|---:|---:|---:|---:|---:|"]
        + [f"| {r['broker_name']} | {r['candidates']:,} | {r['psc_lines']:,} | {usd_down(r['overpaid'])} | "
           f"{usd_up(r['underpaid'])} | {r['due_30d']:,} |" for r in c["by_broker"]])
    # drawback claim ledger (config/drawback_rules.yaml): what is claimable, by which method, and what stands in the way
    d = a["drawback"]
    drules = yaml.safe_load((CONFIG / "drawback_rules.yaml").read_text())

    def signed(x):
        return ("+" if x > 0 else "-" if x < 0 else "") + usd(abs(x))

    out["drawback_note"] = " ".join(drules["method_note"].split())
    out["dbk_limits_note"] = " ".join(drules["limits_note"].split())
    out.update({
        "dbk_substitution": usd(d["substitution"]), "dbk_direct": usd(d["direct"]),
        "dbk_needs_records": usd(d["needs_records"]), "dbk_held_back": usd(d["held_back_by_limit"]),
        "dbk_first_estimate": usd(d["first_published_estimate"]),
        "dbk_limit_binds_share": pct(d["limit_binds_designations"] / max(d["substitution_designations"], 1)),
        "dbk_exports_total": f"{d['exports_total']:,}", "dbk_exports_usmca": f"{d['exports_usmca']:,}",
        "dbk_exports_other": f"{d['exports_other']:,}", "dbk_exports_usmca_with_lot": f"{d['exports_usmca_with_lot']:,}",
        "dbk_exports_usmca_no_lot": f"{d['exports_usmca_no_lot']:,}",
        "dbk_lot_without_duty": f"{d['exports_lot_without_duty']:,}",
        "dbk_lines_designated": f"{d['import_lines_designated']:,}", "dbk_entries_designated": f"{d['entries_designated']:,}",
        "dbk_cape_first_entries": f"{d['cape_first_entries']:,}", "dbk_cape_first": usd(d["cape_first_drawback"]),
        "dbk_open_corr_rows": f"{d['open_correction_designations']:,}", "dbk_open_corr": usd(d["open_correction_drawback"]),
        "dbk_ieepa_excluded": usd(d["ieepa_excluded"]), "dbk_s232_excluded": usd(d["s232_excluded"]),
        "dbk_earliest_deadline": d["earliest_claim_deadline"],
    })
    # by state: the two parts add to the total, so all three are rounded to the nearest $10K
    out.update({
        "dbk_total": usd(d["claimable"], 2), "dbk_ready": usd(d["ready"], 2), "dbk_after": usd(d["after_filing"]),
        "dbk_after_both": usd(d["after_both"]),
    })
    out["dbk_headline_short"] = (
        f"{out['dbk_total']} of duty drawback is identified on re-exported goods: {out['dbk_ready']} is ready to "
        f"claim and {out['dbk_after']} follows a CAPE claim or a correction on the same entry.")
    out["dbk_headline_sentence"] = (
        f"{out['dbk_headline_short']} Another {out['dbk_needs_records']} needs inventory records first.")
    out["dbk_method_sentence"] = (
        f"Of the {out['dbk_total']}, {out['dbk_substitution']} is claimed by substitution on exports outside Canada "
        f"and Mexico and {out['dbk_direct']} by direct identification of lot-traced shipments to Canada and Mexico.")
    short = ["", "the lesser-of limit", "designating by recoverable duty instead of duty paid", "the no-split rule",
             "direct identification of lot-traced shipments to Canada and Mexico"]
    moves = [f"{short[i]} {'adds' if r['change'] >= 0 else 'takes off'} {usd(abs(r['change']))}"
             for i, r in enumerate(d["bridge"]) if i]
    out["drawback_bridge_sentence"] = (
        f"The first published estimate was {out['dbk_first_estimate']}: {', '.join(moves[:-1])}, and {moves[-1]}, "
        f"which gives {out['drawback']}.")
    out["dbk_bridge_table"] = "\n".join(
        ["| Step | Claimable drawback | Change |", "|---|---:|---:|"]
        + [f"| {r['step']} | {usd(r['claimable_drawback'], 2)} | {signed(r['change']) if i else ''} |"
           for i, r in enumerate(d["bridge"])])
    out["dbk_orders_table"] = "\n".join(
        ["| Designation choice | Claimable | By substitution | By direct identification |", "|---|---:|---:|---:|"]
        + [f"| {r['choice']} | {usd(r['claimable_drawback'])} | {usd(r['substitution'])} | {usd(r['direct_identification'])} |"
           for r in d["orders"]])
    prog: dict = {}
    for r in d["by_program"]:
        key = "needs" if r["claim_status"] == "NEEDS_RECORDS" else r["method"]
        prog.setdefault(r["program"], {}).setdefault(key, 0.0)
        prog[r["program"]][key] += r["estimated_drawback"]
    out["dbk_program_table"] = "\n".join(
        ["| Duty program | Substitution | Direct identification | Needs inventory records |", "|---|---:|---:|---:|"]
        + [f"| {name} | {usd(v.get('SUBSTITUTION', 0))} | {usd(v.get('DIRECT_IDENTIFICATION', 0))} | {usd(v.get('needs', 0))} |"
           for name, v in sorted(prog.items(), key=lambda kv: -sum(kv[1].values()))])
    out["dbk_gaps_table"] = "\n".join(
        ["| Proof gap | Designations | Shipments | Drawback affected | What to do |", "|---|---:|---:|---:|---|"]
        + [f"| {r['gap_label']} | {r['designations']:,} | {r['exports']:,} | {usd(r['estimated_drawback'])} | {r['what_to_do']} |"
           for r in sorted(d["gaps"], key=lambda r: -r["estimated_drawback"])])
    out["dbk_gaps_sentence"] = (
        f"{out['dbk_cape_first']} of it sits on {out['dbk_cape_first_entries']} entries that still have an IEEPA "
        f"refund to claim, which CBP wants filed in CAPE first, and {out['dbk_open_corr']} on lines with an open "
        f"correction.")
    out["dbk_calendar_sentence"] = (
        f"No claim deadline falls before {out['dbk_earliest_deadline']}: the data starts in {out['data_start']} and a "
        f"claim may be filed up to five years after import.")
    # Section 122 refund-preservation calendar (config/s122_rules.yaml): dates, not a refund estimate
    # the filing calendar (analytics/filing_calendar.py): counts per list, dollars per direction, never added up
    k = a["calendar"]
    d7, d30 = k["due_7d"], k["due_30d"]

    def money(block: dict) -> str:  # "to recover" rounded down, "owed" up, in dispute plain; zero parts left out
        parts = [(usd_down(block["amount"]["to recover"]), "to recover"), (usd_up(block["amount"]["owed"]), "owed"),
                 (usd(block["amount"]["in dispute"]), "in dispute")]
        return "; ".join(f"{v} {label}" for (v, label), raw in zip(parts, block["amount"].values(), strict=True) if raw)

    out.update({
        "cal_rows": f"{k['rows']:,}", "cal_due7": f"{d7['filings']:,}", "cal_due30": f"{d30['filings']:,}",
        "cal_due7_money": money(d7), "cal_due30_money": money(d30),
        "cal_due30_entries": f"{d30['entries']:,}",
        "cal_before_rows": f"{k['before_rows']:,}", "cal_after_rows": f"{k['after_rows']:,}",
        "cal_last_day": k["last_day"],
    })
    names = {"IEEPA refunds": "IEEPA refund claims", "Corrections": "corrections",
             "Section 122": "Section 122 extension requests", "Drawback": "drawback claims"}
    kinds = [f"{n:,} {names[lst]}" for lst, n in d30["by_list"].items() if n]
    out["cal_headline_sentence"] = (
        f"{out['cal_due30']} filings fall due in the next 30 days: "
        + (", ".join(kinds[:-1]) + " and " + kinds[-1] if len(kinds) > 1 else kinds[0]) + ".")
    out["cal_not_listed_sentence"] = (
        f"Not in the calendar, because they have no last day: {out['no_deadline_entries']} IEEPA entries with no "
        f"deadline yet, corrections with no filing date (prior disclosures and errors fixed at source) and "
        f"drawback shipments that still need inventory records.")
    s = a["s122"]
    srules = yaml.safe_load((CONFIG / "s122_rules.yaml").read_text())
    out["s122_status_note"] = " ".join(srules["status"]["reader_note"].split()).format(as_read=srules["as_read_date"])
    out["s122_status_short"] = " ".join(srules["status"]["reader_short"].split())
    out["s122_limits_note"] = " ".join(srules["limits_note"].split())
    out.update({
        "s122_in_dispute": usd(s["in_dispute_duty"]), "s122_in_dispute_entries": f"{s['in_dispute_entries']:,}",
        "s122_outside": usd(s["outside_window_duty"]), "s122_outside_entries": f"{s['outside_window_entries']:,}",
        "s122_liq30_entries": f"{s['liquidating_30d']['entries']:,}", "s122_liq30_duty": usd(s["liquidating_30d"]["duty"]),
        "s122_liq90_entries": f"{s['liquidating_90d']['entries']:,}", "s122_liq90_duty": usd(s["liquidating_90d"]["duty"]),
        "s122_first_scheduled": s["first_scheduled_liquidation"], "s122_court_earliest": s["earliest_court_deadline"],
        "s122_extended_entries": f"{s['extended_entries']:,}", "s122_extended_duty": usd(s["extended_duty"]),
        "s122_drawback_alt": usd(s["drawback_alternative"]),
        "s122_drawback_alt_entries": f"{s['drawback_alternative_entries']:,}",
        "s122_ieepa_pending": f"{s['ieepa_pending_entries']:,}",
        "s122_drawback_all": usd(s["drawback_all"]), "s122_drawback_outside": usd(s["drawback_outside_window"]),
        "s122_liquidated": f"{s['liquidated_in_dispute_entries']:,}",
    })
    none_yet = ("none of it has liquidated yet" if s["liquidated_in_dispute_entries"] == 0
                else f"{out['s122_liquidated']} entries have liquidated")
    out["s122_headline_sentence"] = (
        f"{out['s122_in_dispute']} of Section 122 duty on {out['s122_in_dispute_entries']} entries is in dispute and "
        f"{none_yet}: the first is scheduled for {out['s122_first_scheduled']}, and {out['s122_liq30_entries']} entries "
        f"({out['s122_liq30_duty']}) liquidate within 30 days.")
    # one sentence for both pages, so the drawback page's Section 122 figure and this page's agree in words
    out["s122_drawback_split_sentence"] = (
        f"The drawback ledger holds {out['s122_drawback_all']} of Section 122 duty in claimable designations: "
        f"{out['s122_drawback_alt']} is duty in dispute, and {out['s122_drawback_outside']} sits on entries charged "
        f"outside the surcharge's dates, a filing error to correct before any claim (those designations carry the "
        f"open-correction flag).")
    n_pend, n_rev = s["ieepa_pending_entries"], s["ieepa_pending_review_entries"]
    share = "All of them are" if n_rev == n_pend else f"{n_rev:,} of them are"
    out["s122_ieepa_sentence"] = "" if n_pend == 0 else (
        f"{n_pend:,} of the entries in dispute also carry IEEPA duty. {share} on the \"Review filing first\" route, "
        f"not a ready CAPE claim: the IEEPA period ended the day before the surcharge began, so IEEPA duty on an "
        f"entry that owes the surcharge was filed outside its dates. If a CAPE declaration for one is accepted, CBP "
        f"sets liquidation 45 days out, which pulls the dates on its row forward.")
    out["s122_outside_sentence"] = (
        f"A further {out['s122_outside']} on {out['s122_outside_entries']} entries was charged outside the surcharge's "
        f"dates. That is a filing error, never owed, and the correction router already lists it.")
    out["s122_options_table"] = "\n".join(
        ["| Option | Who acts | By when | Confidence it works |", "|---|---|---|---|"]
        + [f"| {o['label']} | {o['owner']} | {o['deadline']} | {o['confidence']} |"
           for k, o in srules["options"].items() if k != "CORRECT_FILING"])
    out["s122_by_step_table"] = "\n".join(
        ["| Entry state | Next step | Entries | Section 122 duty | Earliest date |", "|---|---|---:|---:|---|"]
        + [f"| {r['state_label']} | {r['next_step_label']} | {r['entries']:,} | {usd(r['duty'])} | "
           f"{r['earliest'] if isinstance(r['earliest'], str) else 'none'} |"
           for r in sorted(s["by_step"], key=lambda r: -r["duty"])])
    for r in s["by_importer"]:
        k = r["importer_id"][-1].lower()
        out[f"imp{k}_s122_duty"] = usd(r["duty"])
        out[f"imp{k}_s122_entries"] = f"{r['entries']:,}"
        out[f"imp{k}_s122_liq30_entries"] = f"{r['liq_30d_entries']:,}"
        out[f"imp{k}_s122_liq30_duty"] = usd(r["liq_30d_duty"])
        out[f"imp{k}_s122_drawback"] = usd(r["drawback"])
    for k, label in ROUTE_KEYS:
        out[f"route_{k}_duty"] = usd(g.get(label, {}).get("duty", 0))
        out[f"route_{k}_entries"] = f"{g.get(label, {}).get('entries', 0):,}"
    # detail inside "Claim in CAPE": open to everyone now vs Phase 3 for an importer with its own CIT case
    for k, ids in [("cape_now", CAPE_NOW_PATHS), ("cape_p3", ("CAPE_PHASE_3_CIT_PLAINTIFF",))]:
        sub = t[t.path_id.isin(ids)]
        out[f"{k}_duty"] = usd(sub.ieepa_duty.sum())
        out[f"{k}_entries"] = f"{len(sub):,}"
    for k, _ in ROUTE_KEYS[1:]:  # short keys (protest_duty, cit_duty, review_duty) used by the guides
        out[f"{k}_duty"], out[f"{k}_entries"] = out[f"route_{k}_duty"], out[f"route_{k}_entries"]
    for k, lo, hi in [("due7", 0, 7), ("due30", 0, 30)]:
        sub = t[t.days_remaining.between(lo, hi)]
        out[f"{k}_duty"], out[f"{k}_entries"] = usd(sub.ieepa_duty.sum()), f"{len(sub):,}"
    for cid, r in sc.items():
        key = cid.split("_", 1)[0].lower()
        out[f"{key}_precision"] = f"{r['precision']:.3f}"
        out[f"{key}_recall"] = f"{r['recall']:.3f}"
        out[f"{key}_flagged"] = f"{r['flagged']:,}"
        out[f"{key}_injected"] = f"{r['injected']:,}"
    out["scorecard_table"] = "\n".join(
        ["| check | flagged | planted | caught | precision | recall |", "|---|---:|---:|---:|---:|---:|"]
        + [f"| {CHECK_PHRASES.get(r['check_id'], r['check_id'])} | {r['flagged']:,} | {r['injected']:,} | "
           f"{r['true_positives']:,} | {r['precision']:.3f} | {r['recall']:.3f} |" for r in v["scorecard"]])
    # per-importer figures
    for imp in ("IMP-A", "IMP-B", "IMP-C"):
        k = imp[-1].lower()
        ti = t[t.importer_id == imp]
        out[f"imp{k}_name"] = IMPORTER_NAMES[imp]
        out[f"imp{k}_ieepa"] = usd(ti.ieepa_duty.sum())
        out[f"imp{k}_entries"] = f"{len(ti):,}"
        for rk, label in ROUTE_KEYS:
            sub = ti[ti.route == label]
            out[f"imp{k}_{rk}_duty"] = usd(sub.ieepa_duty.sum())
            out[f"imp{k}_{rk}_entries"] = f"{len(sub):,}"
        for gk, ids in [("cape_now", CAPE_NOW_PATHS), ("cape_p3", ("CAPE_PHASE_3_CIT_PLAINTIFF",))]:
            sub = ti[ti.path_id.isin(ids)]
            out[f"imp{k}_{gk}_duty"] = usd(sub.ieepa_duty.sum())
            out[f"imp{k}_{gk}_entries"] = f"{len(sub):,}"
        u90 = ti[ti.days_remaining.between(0, 90)]
        out[f"imp{k}_due90_duty"] = usd(u90.ieepa_duty.sum())
        out[f"imp{k}_due90_entries"] = f"{len(u90):,}"
        u30 = ti[ti.days_remaining.between(0, 30)]
        out[f"imp{k}_due30_duty"] = usd(u30.ieepa_duty.sum())
        out[f"imp{k}_due30_entries"] = f"{len(u30):,}"
        prot = ti[ti.path_id == "PROTEST"]
        out[f"imp{k}_protest_earliest"] = str(prot.deadline_date.min()) if len(prot) else "n/a"
        cit = ti[ti.path_id == "CIT_LITIGATION"]
        out[f"imp{k}_cit_earliest"] = str(cit.deadline_date.min()) if len(cit) else "n/a"
        dq = ti[ti.dq_review_flags.fillna("").ne("")]
        out[f"imp{k}_dq_entries"] = f"{len(dq):,}"
        out[f"imp{k}_dq_duty"] = usd(dq.ieepa_duty.sum())
    cc = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    for imp in ("IMP-A", "IMP-B", "IMP-C"):
        k, ci = imp[-1].lower(), cc[cc.importer_id == imp]
        op = ci[ci.tool != "CLOSED"]
        out[f"imp{k}_corr_overpaid"] = usd_down(op[op.duty_impact > 0].duty_impact.sum())
        out[f"imp{k}_corr_underpaid"] = usd_up(-op[op.duty_impact < 0].duty_impact.sum())
        out[f"imp{k}_corr_open_lines"] = f"{len(op):,}"
        out[f"imp{k}_corr_dollar_lines"] = f"{int(op.duty_impact.ne(0).sum()):,}"
        out[f"imp{k}_corr_psc_lines"] = f"{int((op.tool == 'PSC').sum()):,}"
        out[f"imp{k}_corr_due30_lines"] = f"{int(op.days_remaining.between(0, 30).sum()):,}"
        out[f"imp{k}_corr_1520d"] = usd_down(op[op.tool == "CLAIM_1520D"].duty_impact.sum())
        out[f"imp{k}_corr_prior_disclosure"] = usd_up(-op[(op.tool == "PRIOR_DISCLOSURE")].duty_impact.sum())
        out[f"imp{k}_corr_closed"] = usd_up(ci[(ci.tool == "CLOSED") & (ci.duty_impact > 0)].duty_impact.sum())
    exc_dir = OUTPUTS / "exceptions"
    for f in sorted(exc_dir.glob("*.csv")):
        e = pd.read_csv(f)
        cid = f.stem.split("_", 1)[0].lower()
        for imp in ("IMP-A", "IMP-B", "IMP-C"):
            sub = e[e.importer_id == imp]
            out[f"imp{imp[-1].lower()}_{cid}_count"] = f"{len(sub):,}"
            out[f"imp{imp[-1].lower()}_{cid}_usd"] = usd(sub.duty_at_stake.fillna(0).sum())
    for r in a["drawback"]["by_importer"]:
        k = r["importer_id"][-1].lower()
        out[f"imp{k}_drawback"] = usd(r["claimable"])
        out[f"imp{k}_dbk_substitution"] = usd(r["substitution"])
        out[f"imp{k}_dbk_direct"] = usd(r["direct"])
        out[f"imp{k}_dbk_needs_records"] = usd(r["needs_records"])
        out[f"imp{k}_dbk_held_back"] = usd(r["held_back_by_limit"])
        out[f"imp{k}_drawback_ieepa_excluded"] = usd(r["ieepa_excluded"])
        out[f"imp{k}_dbk_cape_first_entries"] = f"{r['cape_first_entries']:,}"
        out[f"imp{k}_dbk_cape_first"] = usd(r["cape_first_drawback"])
        out[f"imp{k}_dbk_exports_usmca"] = f"{r['exports_usmca']:,}"
        out[f"imp{k}_dbk_exports_usmca_no_lot"] = f"{r['exports_usmca_no_lot']:,}"
    for r in a["fta_summary"]:
        k = r["importer_id"][-1].lower()
        out[f"imp{k}_fta_util"] = pct(r["utilization_rate"], 1)
        out[f"imp{k}_fta_missed_lines"] = f"{int(r['missed_lines']):,}"
        out[f"imp{k}_fta_overpaid"] = usd(r["base_duty_overpaid"])
        out[f"imp{k}_fta_recoverable"] = usd(r["base_duty_recoverable"])
        out[f"imp{k}_fta_ieepa"] = usd(r["ieepa_duty_on_missed"])
        out[f"imp{k}_fta_stack_avoidable"] = usd(r["stack_duty_avoidable"])
    for r in a["scenario_by_importer"]:
        k = r["importer_id"][-1].lower()
        s = f"s_{r['scenario_key']}"   # the key of the preset in config/analytics.yaml
        out[f"imp{k}_{s}_pct"] = f"{r['landed_cost_change_pct']:.1f}%"
        out[f"imp{k}_{s}_usd"] = usd(r["scenario_added_duty"])
    return out


if __name__ == "__main__":
    print(json.dumps(build()["text"], indent=1)[:3000])
