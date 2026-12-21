"""Section 122 refund-preservation calendar.

The Court of International Trade held the Section 122 surcharge unlawful (Slip Op. 26-47), but ordered refunds
for three importers only, and that judgment is stayed on appeal. No refund process exists for anyone else. So
this module does not size a refund. For every entry that paid the surcharge it lists the dates on which the
importer can still act to keep a possible refund alive, and picks the next one:

  not liquidated          ask CBP to extend liquidation, by the day before the scheduled liquidation date
  liquidated <= 180 days  file a protective protest, by liquidation date + 180 days
  liquidated > 180 days   court action only, by entry date + 2 years

Surcharge charged on an entry outside its window is a different thing: a filing error that was never owed. Those
entries are handed to the correction router and are not counted as duty in dispute.

Rules, sources and confidence: config/s122_rules.yaml. The dates are arithmetic; whether each step works is
uncertain and the rules file says how uncertain.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yaml

from analytics.drawback import CLAIMABLE, years_after
from analytics.refund_triage import deadline_bucket
from common.labels import IMPORTER_NAMES
from common.paths import CONFIG

NOT_LIQUIDATED, EXTENDED, LIQUIDATION_DUE = "NOT_LIQUIDATED", "EXTENDED", "LIQUIDATION_DUE"
LIQUIDATED_PROTESTABLE, LIQUIDATED_FINAL, OUTSIDE_WINDOW = "LIQUIDATED_PROTESTABLE", "LIQUIDATED_FINAL", "OUTSIDE_WINDOW"
EXTENSION, PROTEST, COURT_ACTION, CORRECT_FILING = "EXTENSION", "PROTEST", "COURT_ACTION", "CORRECT_FILING"
OUT_OF_WINDOW_CHECK = "V12_S122_OUT_OF_WINDOW"
NOTE_IEEPA_PENDING = "IEEPA refund pending: an accepted CAPE declaration sets liquidation 45 days out"
NOTE_IEEPA_REVIEW = ("IEEPA duty was filed on this entry after the IEEPA period ended: review that filing first; "
                     "an accepted CAPE declaration would set liquidation 45 days out")
RANK_ORDER = (["deadline_bucket", "s122_duty", "days_remaining", "entry_number"], [True, False, True, True])


def _dig(d: dict, dotted: str):
    for k in dotted.split("."):
        d = d[k]
    return d


def load_rules(path: Path | None = None) -> dict:
    """The rules, with each window resolved from the file that already holds its sourced value, and the
    surcharge window read from config/tariff_stack.yaml."""
    r = yaml.safe_load((path or CONFIG / "s122_rules.yaml").read_text())
    for name, ref in r["windows"].items():
        r["windows"][name] = _dig(yaml.safe_load((CONFIG / ref["file"]).read_text()), ref["key"])
    prog = {p["id"]: p for p in yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())["programs"]}["SECTION_122"]
    r["surcharge_window"] = (date.fromisoformat(prog["window"]["start"]), date.fromisoformat(prog["window"]["end"]))
    return r


def _d(v) -> date | None:
    return None if v is None or pd.isna(v) else pd.Timestamp(v).date()


def entry_state(entry_date: date, status: str, liquidation: date | None, scheduled: date | None, as_of: date,
                rules: dict) -> str:
    start, end = rules["surcharge_window"]
    if not start <= entry_date <= end:
        return OUTSIDE_WINDOW
    if status == "LIQUIDATED":
        days = (as_of - liquidation).days
        return LIQUIDATED_PROTESTABLE if days <= rules["windows"]["protest_days_after_liquidation"] else LIQUIDATED_FINAL
    if scheduled is not None and scheduled - timedelta(days=1) < as_of:
        return LIQUIDATION_DUE                      # too late to ask for an extension
    return EXTENDED if status == "EXTENDED" else NOT_LIQUIDATED


def dates_for(entry_date: date, liquidation: date | None, scheduled: date | None, rules: dict) -> dict:
    """Every date on the row. The protest deadline is projected from the scheduled date until the entry liquidates."""
    w = rules["windows"]
    base = liquidation or scheduled
    return {
        "extension_request_by": None if liquidation or scheduled is None else scheduled - timedelta(days=1),
        "protest_deadline_date": None if base is None else base + timedelta(days=w["protest_days_after_liquidation"]),
        "protest_deadline_is_projected": liquidation is None,
        "court_action_deadline_date": years_after(entry_date, w["court_action_years"]),
    }


def build(entries: pd.DataFrame, corrections: pd.DataFrame, ledger: pd.DataFrame, ieepa_entries: set[str],
          brokers: pd.DataFrame, as_of: date, rules: dict | None = None,
          ieepa_review: set[str] | None = None) -> pd.DataFrame:
    """One row per entry that paid Section 122 duty.

    corrections: the correction router's candidates (for entries charged outside the window).
    ledger: the drawback claim ledger (for the Section 122 duty already designated for drawback).
    ieepa_entries: entries with an IEEPA refund to claim (a CAPE declaration would pull liquidation forward).
    ieepa_review: those of them whose IEEPA duty line was filed outside the IEEPA dates ("Review filing first").
        The IEEPA period ended the day before the surcharge began, so an entry that owes the surcharge and also
        carries IEEPA duty is always one of these."""
    rules = rules or load_rules()
    ieepa_review = ieepa_review or set()
    opts, steps, labels = rules["options"], rules["next_step"], rules["state_labels"]
    broker_name = dict(zip(brokers.broker_id, brokers.broker_name, strict=True))
    fix = corrections[corrections.check_id == OUT_OF_WINDOW_CHECK]
    fix_by = (fix.sort_values(["entry_number", "deadline_date", "line_number"])       # the soonest correction on the entry
                 .groupby("entry_number").agg(tool=("tool_label", "first"), deadline=("deadline_date", "first")))
    dbk = ledger[ledger.claim_status == CLAIMABLE].groupby("entry_number").drawback_s122_duty.sum()
    rows = []
    for e in entries[entries.s122_duty > 0].itertuples():
        edate, liq, sched = _d(e.entry_date), _d(e.liquidation_date), _d(e.scheduled_liquidation_date)
        state = entry_state(edate, e.liquidation_status, liq, sched, as_of, rules)
        step = steps[state]
        dts = dates_for(edate, liq, sched, rules)
        note = ""
        if step == EXTENSION:
            next_date = dts["extension_request_by"]
        elif step == PROTEST:
            next_date = dts["protest_deadline_date"]
        elif step == COURT_ACTION:
            next_date = dts["court_action_deadline_date"]
        else:                                       # filing error: the router's tool and its deadline
            f = fix_by.loc[e.entry_number] if e.entry_number in fix_by.index else None
            next_date = None if f is None else _d(f.deadline)
            note = "Router: no open correction" if f is None else f"Router: {f.tool}"
        if state != OUTSIDE_WINDOW and e.entry_number in ieepa_entries and not liq:
            note = (NOTE_IEEPA_REVIEW if e.entry_number in ieepa_review else NOTE_IEEPA_PENDING)
        days = None if next_date is None else (next_date - as_of).days
        duty = float(e.s122_duty)
        rows.append({
            "entry_number": e.entry_number, "importer_id": e.importer_id,
            "importer_name": IMPORTER_NAMES.get(e.importer_id, e.importer_id), "broker_id": e.broker_id,
            "broker_name": broker_name.get(e.broker_id, ""), "entry_date": edate,
            "liquidation_status": e.liquidation_status, "liquidation_date": liq, "scheduled_liquidation_date": sched,
            "s122_duty": duty, "in_dispute": state != OUTSIDE_WINDOW,
            "state": state, "state_label": labels[state], "next_step": step, "next_step_label": opts[step]["label"],
            "owner": opts[step]["owner"], "next_date": next_date, "days_remaining": days,
            "deadline_bucket": deadline_bucket(days), **dts,
            "drawback_s122_refund": float(dbk.get(e.entry_number, 0.0)),
            "ieepa_refund_pending": e.entry_number in ieepa_entries,
            "confidence": opts[step]["confidence"], "note": note,
        })
    return pd.DataFrame(rows)


def action_list(cal: pd.DataFrame) -> pd.DataFrame:
    """Ranked like the refund list: deadline bucket, then duty."""
    a = cal.sort_values(RANK_ORDER[0], ascending=RANK_ORDER[1]).reset_index(drop=True)
    a.insert(0, "rank", range(1, len(a) + 1))
    return a


def liquidating_soon(cal: pd.DataFrame, as_of: date, days: int = 30) -> pd.DataFrame:
    """The weekly sheet: entries in dispute that are scheduled to liquidate within `days`."""
    s = cal[cal.in_dispute & cal.liquidation_date.isna() & cal.scheduled_liquidation_date.notna()].copy()
    s["days_to_liquidation"] = s.scheduled_liquidation_date.map(lambda d: (d - as_of).days)
    s = s[s.days_to_liquidation.between(0, days)]
    cols = ["entry_number", "importer_name", "broker_name", "entry_date", "scheduled_liquidation_date",
            "days_to_liquidation", "s122_duty", "extension_request_by", "protest_deadline_date",
            "drawback_s122_refund", "note"]
    return s.sort_values(["scheduled_liquidation_date", "s122_duty"], ascending=[True, False])[cols]


def summary(cal: pd.DataFrame) -> pd.DataFrame:
    return (cal.groupby(["importer_id", "importer_name", "in_dispute", "state", "state_label", "next_step_label"],
                        as_index=False)
               .agg(entries=("entry_number", "size"), s122_duty=("s122_duty", "sum"),
                    earliest_next_date=("next_date", "min"), drawback_s122_refund=("drawback_s122_refund", "sum")))


def by_month(cal: pd.DataFrame) -> pd.DataFrame:
    """Duty in dispute by the month of its next date and the step due then."""
    d = cal[cal.in_dispute & cal.next_date.notna()].copy()
    d["month"] = pd.to_datetime(d.next_date).dt.strftime("%Y-%m")
    return d.groupby(["month", "next_step_label"], as_index=False).agg(entries=("entry_number", "size"),
                                                                      s122_duty=("s122_duty", "sum"))
