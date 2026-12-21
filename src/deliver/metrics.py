"""Consolidated metrics for the report, app and rendered docs (outputs/metrics.json)."""
from __future__ import annotations

import json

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
    count_word,
)
from common.paths import CONFIG, OUTPUTS

__all__ = ["IMPORTER_NAMES", "ROUTE_ORDER", "build", "headline_sentence", "pct", "usd"]
# Detail inside the CAPE route, for prose that needs the phase (Phase 3 for an importer with its own case).
CAPE_NOW_PATHS = ("CAPE_PHASE_1", "CAPE_PHASE_1_RECENT_LIQ", "CAPE_AFTER_PROTEST_WITHDRAWAL")
ROUTE_KEYS = [("cape", ROUTE_CAPE), ("class", ROUTE_CLASS), ("protest", ROUTE_PROTEST), ("cit", ROUTE_CIT),
              ("review", ROUTE_REVIEW)]


def usd(x: float, digits: int = 1) -> str:
    x = float(x)
    if abs(x) >= 1e9:
        return f"${x / 1e9:,.2f}B"
    if abs(x) >= 1e6:
        return f"${x / 1e6:,.{digits}f}M"
    if abs(x) >= 1e3:
        return f"${x / 1e3:,.0f}K"
    return f"${x:,.0f}"


def pct(x: float, digits: int = 0) -> str:
    return f"{100 * float(x):.{digits}f}%"


def headline_sentence(tx: dict) -> str:
    """The one sentence a reader should leave with. Every number comes from metrics.json."""
    return (f"{tx['ieepa_total']} of IEEPA duty is recoverable across {tx['importers_word']} importers; "
            f"{tx['urgent_90d']} has a filing deadline within 90 days.")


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
    out["headline_sentence"] = headline_sentence(out)
    out["trust_sentence"] = (f"{out['checks']} automated checks caught {out['pooled_recall']} of planted filing errors "
                             f"with {out['pooled_precision']} precision.")
    out["also_found_sentence"] = (
        f"Also found: an estimated {out['drawback']} of duty drawback on goods re-exported outside North America, "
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
    analytics_cfg = yaml.safe_load((CONFIG / "analytics.yaml").read_text())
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
    out["stack_duty_not_owed"] = usd(sum(float(r["duty_at_stake"]) for r in sk))
    out["stack_checks_table"] = "\n".join(
        ["| Check | Lines | Duty at stake |", "|---|---:|---:|"]
        + [f"| {CHECK_PHRASES[r['check_id']]} | {int(r['exceptions']):,} | {usd(r['duty_at_stake'])} |" for r in sk])
    out["fta_stack_avoidable"] = usd(h["fta_stack_duty_avoidable"])
    out["data_start"], out["data_end"] = h["first_entry_date"][:7], h["last_entry_date"]
    out["stack_sentence"] = (
        f"From 2026-02-24, when IEEPA collection ended, the same importers paid {out['stack_2026_total']} under the "
        f"2026 duty stack: "
        f"the Section 122 surcharge ({out['s122_total']}), the two 2026 Section 301 actions "
        f"({out['s301fl_total']} and {out['s301br_total']}) and Section 232 on auto parts and metals "
        f"({out['s232_auto_total']} and {out['s232_metals_total']}). Four stacking checks found "
        f"{out['stack_exceptions']} lines carrying {out['stack_duty_not_owed']} of duty that was not owed or not filed.")
    # correction router (config/correction_rules.yaml): what can still be fixed, by which tool and by when
    c = a["corrections"]
    out.update({
        "corr_candidates": f"{c['candidates']:,}", "corr_open_lines": f"{c['open_lines']:,}",
        "corr_open_entries": f"{c['open_entries']:,}", "corr_overpaid": usd(c["overpaid_open"]),
        "corr_overpaid_lines": f"{c['overpaid_open_lines']:,}", "corr_underpaid": usd(c["underpaid_open"]),
        "corr_underpaid_lines": f"{c['underpaid_open_lines']:,}", "corr_closed_overpaid": usd(c["closed_overpaid"]),
        "corr_closed_lines": f"{c['closed_lines']:,}", "corr_psc_lines": f"{c['psc_lines']:,}",
        "corr_psc_entries": f"{c['psc_entries']:,}", "corr_psc_30d_lines": f"{c['psc_30d_lines']:,}",
        "corr_due30_lines": f"{c['due_30d_lines']:,}", "corr_due30_duty": usd(c["due_30d_duty"]),
        "corr_psc_before_cape": f"{c['psc_before_cape_lines']:,}",
    })
    out["corr_headline_sentence"] = (
        f"{out['corr_overpaid']} of overpaid duty can still be recovered and {out['corr_underpaid']} of underpaid "
        f"duty still has to be put right, on {out['corr_open_lines']} entry lines; {out['corr_due30_lines']} of them "
        f"have a filing deadline within 30 days.")
    out["corr_closed_sentence"] = (
        f"{out['corr_closed_overpaid']} of overpaid duty on {out['corr_closed_lines']} lines can no longer be "
        f"recovered: the entries liquidated more than 180 days ago, or the one-year USMCA claim period has ended.")
    tools = ["PSC", "EXTENSION_THEN_PSC", "PROTEST", "CLAIM_1520D", "PRIOR_DISCLOSURE", "FIX_AT_SOURCE", "CLOSED"]
    bt = {r["tool"]: r for r in c["by_tool"]}
    out["corr_by_tool_table"] = "\n".join(
        ["| Tool | Lines | Overpaid, to recover | Underpaid, owed | Earliest deadline |", "|---|---:|---:|---:|---|"]
        + [f"| {bt[k]['tool_label']} | {bt[k]['lines']:,} | {usd(bt[k]['overpaid'])} | {usd(bt[k]['underpaid'])} | "
           f"{bt[k]['earliest_deadline'] if isinstance(bt[k]['earliest_deadline'], str) else 'none'} |"
           for k in tools if k in bt])
    out["corr_by_broker_table"] = "\n".join(
        ["| Broker (fictional) | Open candidates | PSC lines | Overpaid | Underpaid | Due within 30 days |",
         "|---|---:|---:|---:|---:|---:|"]
        + [f"| {r['broker_name']} | {r['candidates']:,} | {r['psc_lines']:,} | {usd(r['overpaid'])} | "
           f"{usd(r['underpaid'])} | {r['due_30d']:,} |" for r in c["by_broker"]])
    out["drawback_note"] = " ".join(analytics_cfg["drawback"]["method_note"].split())
    out["drawback_all_exports"] = usd(h["drawback_if_all_exports_counted"])
    out["drawback_usmca_exports"] = f"{h['drawback_exports_to_usmca']:,}"
    out["drawback_exports_total"] = f"{h['drawback_exports_total']:,}"
    out["drawback_bridge_sentence"] = (
        f"Counting every export would give {out['drawback_all_exports']}; leaving out the "
        f"{out['drawback_usmca_exports']} of {out['drawback_exports_total']} export shipments that went to Canada "
        f"or Mexico gives {out['drawback']}.")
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
        out[f"imp{k}_corr_overpaid"] = usd(op[op.duty_impact > 0].duty_impact.sum())
        out[f"imp{k}_corr_underpaid"] = usd(-op[op.duty_impact < 0].duty_impact.sum())
        out[f"imp{k}_corr_open_lines"] = f"{len(op):,}"
        out[f"imp{k}_corr_psc_lines"] = f"{int((op.tool == 'PSC').sum()):,}"
        out[f"imp{k}_corr_due30_lines"] = f"{int(op.days_remaining.between(0, 30).sum()):,}"
        out[f"imp{k}_corr_1520d"] = usd(op[op.tool == "CLAIM_1520D"].duty_impact.sum())
        out[f"imp{k}_corr_prior_disclosure"] = usd(-op[(op.tool == "PRIOR_DISCLOSURE")].duty_impact.sum())
        out[f"imp{k}_corr_closed"] = usd(ci[(ci.tool == "CLOSED") & (ci.duty_impact > 0)].duty_impact.sum())
    exc_dir = OUTPUTS / "exceptions"
    for f in sorted(exc_dir.glob("*.csv")):
        e = pd.read_csv(f)
        cid = f.stem.split("_", 1)[0].lower()
        for imp in ("IMP-A", "IMP-B", "IMP-C"):
            sub = e[e.importer_id == imp]
            out[f"imp{imp[-1].lower()}_{cid}_count"] = f"{len(sub):,}"
            out[f"imp{imp[-1].lower()}_{cid}_usd"] = usd(sub.duty_at_stake.fillna(0).sum())
    for r in a["drawback_summary"]:
        k = r["importer_id"][-1].lower()
        out[f"imp{k}_drawback"] = usd(r["estimated_drawback"])
        out[f"imp{k}_drawback_ieepa_excluded"] = usd(r["ieepa_excluded"])
        out[f"imp{k}_exports_matched"] = f"{int(r['exports_matched']):,}"
        out[f"imp{k}_drawback_usmca_exports"] = f"{int(r['exports_to_usmca_excluded']):,}"
        out[f"imp{k}_drawback_all_exports"] = usd(r["estimate_if_all_exports_counted"])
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
