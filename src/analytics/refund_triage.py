"""IEEPA refund triage.

1. IEEPA duty per line: tariff rows whose Chapter 99 number is in the researched IEEPA reference table.
2. Recovery path per entry: rules from config/refund_rules.yaml, evaluated top to bottom, first match wins.
3. Totals per importer and path, and a ranked action list: deadline bucket first (due within 7 days, 8 to 30,
   31 to 90, over 90, no deadline yet, deadline passed), then IEEPA duty descending within each bucket.

The rule engine is deliberately small and generic: a rule is a set of conditions on five entry attributes
(liquidation status, days since liquidation, protest filed, CIT action filed), so a change in CBP practice is a
YAML edit, not a code change.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import yaml

from common.labels import (
    ROUTE_CLASS,
    ROUTE_REVIEW,
    STATE_CLOSED,
    STATE_READY,
    STATE_STEP,
    STATE_WAITING,
    importer_name,
    issue_text,
    route,
)
from common.paths import CONFIG

ALLOWED_CONDITIONS = {"liquidation_status_in", "max_days_since_liquidation", "min_days_since_liquidation",
                      "protest_filed", "cit_action_filed"}
# Deadline buckets, in ranking order. The "n:" prefix makes string order equal priority order (D041).
DEADLINE_BUCKETS = [(7, "1: due within 7 days"), (30, "2: due in 8 to 30 days"), (90, "3: due in 31 to 90 days"),
                    (None, "4: due in over 90 days")]
NO_DEADLINE = "5: no deadline yet"
DEADLINE_PASSED = "6: deadline passed"
BUCKET_ORDER = [label for _, label in DEADLINE_BUCKETS] + [NO_DEADLINE, DEADLINE_PASSED]


CLASS_RULE = "CLASS_MEMBER_CAPE_PHASE_3"  # added for the 2026-12-18 class relief order (D081)


def load_rules(path=None, disable: tuple[str, ...] = ()) -> dict:
    """Rules in file order. A rule with `enabled: false`, or named in `disable`, is left out: that is how the
    position before a rule change is recomputed on the same data (refund_what_moved.csv)."""
    rules = yaml.safe_load((path or CONFIG / "refund_rules.yaml").read_text())
    rules["recovery_paths"] = [r for r in rules["recovery_paths"]
                               if r.get("enabled", True) and r["id"] not in disable]
    for r in rules["recovery_paths"]:
        bad = set(r.get("conditions") or {}) - ALLOWED_CONDITIONS
        if bad:
            raise ValueError(f"rule {r['id']} uses unsupported conditions {bad}")
    return rules


def matches(cond: dict, e: dict) -> bool:
    if "liquidation_status_in" in cond and e["liquidation_status"] not in cond["liquidation_status_in"]:
        return False
    days = e.get("days_since_liquidation")
    if "max_days_since_liquidation" in cond and (days is None or days > cond["max_days_since_liquidation"]):
        return False
    if "min_days_since_liquidation" in cond and (days is None or days < cond["min_days_since_liquidation"]):
        return False
    if "protest_filed" in cond and bool(e["protest_filed"]) != cond["protest_filed"]:
        return False
    return not ("cit_action_filed" in cond and bool(e["cit_action_filed"]) != cond["cit_action_filed"])


def deadline_for(rule: dict, e: dict, as_of: date) -> date | None:
    d = rule.get("deadline")
    if not d:
        return None
    if d["basis"] == "fixed":
        return date.fromisoformat(d["fixed_date"])
    base = {"liquidation_date": e.get("liquidation_date"), "entry_date": e.get("entry_date"),
            "as_of_date": as_of}[d["basis"]]
    return None if base is None else base + timedelta(days=int(d["days"]))


OUTSIDE_WINDOW_RULE = {
    "id": "REVIEW_OUTSIDE_WINDOW",
    "label": "IEEPA heading on an entry dated outside the IEEPA collection window",
    "action": "Duty was not owed: correct by post summary correction if unliquidated, otherwise protest within "
              "180 days of liquidation; confirm with CBP whether CAPE will accept the entry.",
    "confidence": "medium",
    "source_url": "https://www.law.cornell.edu/uscode/text/19/1514",
}


def assign_path(e: dict, rules: dict) -> tuple[dict, date | None]:
    as_of = date.fromisoformat(rules["as_of_date"])
    w = rules["ieepa_collection_window"]
    if not (date.fromisoformat(w["start"]) <= e["entry_date"] <= date.fromisoformat(w["end"])):
        # Not an IEEPA refund case: a filing error. Protest deadline applies once liquidated.
        dl = e["liquidation_date"] + timedelta(days=rules["timelines"]["protest_days_after_liquidation"]["value"]) \
            if e.get("liquidation_date") else None
        return OUTSIDE_WINDOW_RULE, dl
    for rule in rules["recovery_paths"]:
        if matches(rule.get("conditions") or {}, e):
            return rule, deadline_for(rule, e, as_of)
    raise ValueError("no rule matched; the last rule should be a catch-all")


def deadline_bucket(days_remaining) -> str:
    """Bucket for ranking. No deadline yet (unliquidated, CAPE Phase 3) ranks after every open deadline, and a
    passed deadline ranks last because no filing can still meet it."""
    if days_remaining is None or pd.isna(days_remaining):
        return NO_DEADLINE
    if days_remaining < 0:
        return DEADLINE_PASSED
    for limit, label in DEADLINE_BUCKETS:
        if limit is None or days_remaining <= limit:
            return label
    raise AssertionError("unreachable: the last bucket has no limit")


def _clean(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    return v.date() if isinstance(v, pd.Timestamp) else v


def triage(entries: pd.DataFrame, rules: dict, dq_flags: pd.DataFrame | None = None) -> pd.DataFrame:
    """entries: marts.fct_entry rows. Returns one row per entry that carried IEEPA duty."""
    as_of = date.fromisoformat(rules["as_of_date"])
    e = entries[entries.ieepa_duty > 0].copy()
    out = []
    for rec in e.to_dict("records"):
        rec = {k: _clean(v) for k, v in rec.items()}
        rule, dl = assign_path(rec, rules)
        out.append({
            "entry_number": rec["entry_number"], "importer_id": rec["importer_id"],
            "entry_date": rec["entry_date"], "liquidation_status": rec["liquidation_status"],
            "liquidation_date": rec["liquidation_date"], "days_since_liquidation": rec["days_since_liquidation"],
            "protest_filed": bool(rec["protest_filed"]), "cit_action_filed": bool(rec["cit_action_filed"]),
            "entered_value": float(rec["line_entered_value"]), "ieepa_duty": float(rec["ieepa_duty"]),
            "path_id": rule["id"], "path_label": rule["label"], "path_confidence": rule.get("confidence"),
            "deadline_date": dl, "days_remaining": None if dl is None else (dl - as_of).days,
            "action": rule.get("action", "").strip(), "path_source_url": rule.get("source_url"),
        })
    df = pd.DataFrame(out)
    # whole days: nullable integers, so CSVs read "15" (not "15.0") and blanks stay blank
    for c in ("days_remaining", "days_since_liquidation"):
        df[c] = pd.array(df[c].tolist(), dtype="Int64")
    df["deadline_bucket"] = df.days_remaining.map(deadline_bucket)
    if dq_flags is not None and not dq_flags.empty:
        df = df.merge(dq_flags, on="entry_number", how="left")
        df["dq_review_flags"] = df.dq_review_flags.fillna("")
    else:
        df["dq_review_flags"] = ""
    # reader-facing labels next to the codes (the codes stay for joins and filters)
    df.insert(2, "importer_name", df.importer_id.map(importer_name))
    df.insert(df.columns.get_loc("path_id") + 1, "route", df.path_id.map(route))
    df["issue"] = df.dq_review_flags.map(issue_text)
    df["state"] = [state_of(r, d, f) for r, d, f in zip(df.route, df.days_remaining, df.dq_review_flags, strict=True)]
    return df


def state_of(route_label: str, days_remaining, flags: str) -> str:
    """Where an entry's IEEPA refund stands (the four states of common.labels), from fields the triage already
    has. Closed: the last day has passed. Waiting: the class phase, which CBP has not opened. Needs a step first:
    the IEEPA line was itself filed in error, or the entry carries a filing error the project settles before a
    claim. Ready: everything else."""
    if not pd.isna(days_remaining) and days_remaining < 0:
        return STATE_CLOSED
    if route_label == ROUTE_CLASS:
        return STATE_WAITING
    if route_label == ROUTE_REVIEW or flags:
        return STATE_STEP
    return STATE_READY


RANK_ORDER = (["deadline_bucket", "ieepa_duty", "days_remaining", "entry_number"], [True, False, True, True])


def action_list(t: pd.DataFrame) -> pd.DataFrame:
    """Rank by deadline bucket first, then IEEPA duty descending within the bucket.

    An entry due in 3 days always ranks above one due in 15 days, however large the second refund is: missing a
    near deadline moves an entry to a slower, costlier route, while a large refund with time left can wait a week.
    Ties on duty break on the nearer deadline, then entry number, so the order is deterministic.
    sql/duckdb/40_analytics/03_refund_action_rank.sql computes the same order in SQL (tested to agree).
    """
    cols, asc = RANK_ORDER
    a = t.sort_values(cols, ascending=asc, na_position="last", kind="mergesort").reset_index(drop=True)
    a.insert(0, "rank", a.index + 1)
    return a


def what_moved(before: pd.DataFrame, after: pd.DataFrame) -> pd.DataFrame:
    """Entries and IEEPA duty by (route before, route after) for the same entries under two rule sets."""
    j = before[["entry_number", "route", "ieepa_duty"]].merge(
        after[["entry_number", "route"]], on="entry_number", suffixes=("_before", "_after"), validate="1:1")
    return (j.groupby(["route_before", "route_after"], as_index=False)
             .agg(entries=("entry_number", "count"), ieepa_duty=("ieepa_duty", "sum"))
             .sort_values(["route_before", "route_after"]).reset_index(drop=True))


def summary(t: pd.DataFrame) -> pd.DataFrame:
    return (t.groupby(["importer_id", "path_id"], as_index=False)
             .agg(entries=("entry_number", "count"), ieepa_duty=("ieepa_duty", "sum"),
                  earliest_deadline=("deadline_date", "min"))
             .sort_values(["importer_id", "ieepa_duty"], ascending=[True, False]))
