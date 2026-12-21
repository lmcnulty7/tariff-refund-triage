"""Correction router: turn a filing exception into an action.

For every exception a validation check raises on an entry line, answer four questions:
  1. How much duty does the error move, and in which direction? The line is priced twice with the duty stack
     engine (common.tariff_stack), as filed and with the one field corrected, so the answer isolates that error.
  2. Which tool can still fix it? Rules in config/correction_rules.yaml, by direction of the error and state of
     the entry: post summary correction (PSC), an extension request followed by a PSC, a protest, a
     post-importation USMCA claim under 19 U.S.C. 1520(d), a prior disclosure, a fix at source, or nothing.
  3. Who has to act, and by which day?
  4. Where does it rank? Deadline first, dollars second, the same ordering as the refund action list.

IEEPA duty is left out everywhere: it is recovered through the refund triage, and CBP does not accept a PSC as
an IEEPA refund request. Amounts here are duty other than IEEPA.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import yaml

from analytics.refund_triage import RANK_ORDER, deadline_bucket
from common.labels import CHECK_PHRASES, IMPORTER_NAMES, ROUTE_CAPE
from common.paths import CONFIG
from common.tariff_stack import Stack

OVER, UNDER, NONE = "overpayment", "underpayment", "none"
DIRECTION_LABELS = {OVER: "Overpaid: refund due", UNDER: "Underpaid: duty owed", NONE: "No duty change"}
STACK_OVERPAID = ("V11_S232_S301FL_STACKED", "V12_S122_OUT_OF_WINDOW", "V13_S301FL_CAP_IGNORED")


def load_rules(path=None) -> dict:
    rules = yaml.safe_load((path or CONFIG / "correction_rules.yaml").read_text())
    tools = set(rules["tools"])
    for cls, row in rules["routing"].items():
        if not set(row.values()) <= tools:
            raise ValueError(f"routing.{cls} names an unknown tool: {set(row.values()) - tools}")
    return rules


# ---------- 1. duty impact ----------

class Pricer:
    """Non-IEEPA duty rate of a line: column 1 (zero when entered free under USMCA) plus the duty stack."""

    def __init__(self, stack: Stack, hts: pd.DataFrame):
        ref = hts.set_index("hts10")
        self.stack = stack
        self.general = ref.general_rate_pct.astype(float).to_dict()
        self.usmca_free = ref.usmca_free.astype(bool).to_dict()
        self._cache: dict[tuple, float] = {}

    def rate_pct(self, hts10: str, origin: str, entry_date: date, usmca_claimed: bool) -> float:
        key = (hts10, origin, entry_date, usmca_claimed)
        if key not in self._cache:
            free = usmca_claimed and self.usmca_free[hts10]
            layers = self.stack.layers_for(hts10, origin, entry_date, self.general[hts10],
                                           usmca_claimed=usmca_claimed, usmca_duty_free=free)
            self._cache[key] = (0.0 if free else self.general[hts10]) + sum(
                x.rate_pct for x in layers if x.program != "IEEPA")
        return self._cache[key]

    def duty(self, hts10, origin, entry_date, usmca_claimed, value) -> float:
        return round(float(value) * self.rate_pct(hts10, origin, entry_date, usmca_claimed) / 100, 2)


def duty_impact(check_id: str, line, part, invoice_value, stake: float, pricer: Pricer) -> tuple[float, str, str]:
    """(signed duty impact, value filed, corrected value). Positive = overpaid, negative = underpaid.

    Only the field the check is about is changed between the two prices, so two errors on one line do not
    contaminate each other's amounts."""
    d, usmca = line.entry_date, line.spi_code == "S"
    as_filed = pricer.duty(line.hts10, line.country_of_origin, d, usmca, line.entered_value)
    if check_id == "V01_MULTI_HTS_PART":
        fixed = pricer.duty(part.expected_hts10, line.country_of_origin, d, usmca, line.entered_value)
        return round(as_filed - fixed, 2), line.hts10, part.expected_hts10
    if check_id == "V03_ORIGIN_MISMATCH":
        fixed = pricer.duty(line.hts10, part.origin_country, d, usmca, line.entered_value)
        return round(as_filed - fixed, 2), line.country_of_origin, part.origin_country
    if check_id == "V04_DUPLICATE_LINE":
        return round(float(line.total_duty) - float(line.ieepa_duty), 2), f"line {line.line_number}", "line removed"
    if check_id == "V05_VALUE_MISMATCH":
        fixed = pricer.duty(line.hts10, line.country_of_origin, d, usmca, invoice_value)
        return round(as_filed - fixed, 2), f"{float(line.entered_value):,.0f}", f"{float(invoice_value):,.2f}"
    if check_id == "V08_USMCA_NO_SPI":
        return round(float(line.base_duty), 2), "no claim", "S (USMCA)"
    if check_id in STACK_OVERPAID:
        return round(float(stake), 2), "duty filed", "not owed"
    if check_id == "V14_S301FL_MISSING":
        return -round(float(stake), 2), "no heading", "heading and duty"
    if check_id == "V02_MISSING_MID":
        return 0.0, "blank", str(part.supplier_mid)
    raise KeyError(check_id)


# ---------- 2 and 3. tool, owner, deadline ----------

def psc_last_day(entry_date: date, scheduled_liquidation: date, extended: bool, rules: dict) -> date:
    """Last day a PSC can be filed: the earlier of entry date + 300 days and scheduled liquidation less 15 days.
    With an approved extension the 300-day limit no longer applies and only the 15-day rule remains."""
    w = rules["windows"]
    by_liquidation = scheduled_liquidation - timedelta(days=w["psc_days_before_scheduled_liquidation"]["value"])
    if extended:
        return by_liquidation
    return min(entry_date + timedelta(days=w["psc_days_after_entry"]["value"]), by_liquidation)


def entry_state(e, as_of: date, rules: dict) -> str:
    if e.liquidation_date is not None and not pd.isna(e.liquidation_date):
        days = (as_of - e.liquidation_date).days
        limit = rules["windows"]["protest_days_after_liquidation"]["value"]
        return "LIQUIDATED_PROTESTABLE" if days <= limit else "LIQUIDATED_FINAL"
    last = psc_last_day(e.entry_date, e.scheduled_liquidation_date, bool(e.extension_flag), rules)
    return "IN_PSC_WINDOW" if as_of <= last else "PAST_PSC_WINDOW"


def route(error_class: str, impact: float, e, as_of: date, rules: dict) -> tuple[str, date | None, str]:
    """(tool, deadline, note) for one candidate on entry `e` (a row of fct_entry)."""
    w, note = rules["windows"], ""
    if error_class == "preference":
        deadline = e.entry_date + timedelta(days=w["post_importation_claim_days"]["value"])
        state = "OPEN" if as_of <= deadline else "EXPIRED"
        tool = rules["routing"]["preference"][state]
        return tool, (deadline if state == "OPEN" else None), ""
    state = entry_state(e, as_of, rules)
    direction = "non_revenue" if error_class == "non_revenue" else (OVER if impact > 0 else UNDER if impact < 0 else "non_revenue")
    tool = rules["routing"][direction][state]
    deadline = None
    if tool == "PSC":
        deadline = psc_last_day(e.entry_date, e.scheduled_liquidation_date, bool(e.extension_flag), rules)
    elif tool == "EXTENSION_THEN_PSC":
        deadline = e.scheduled_liquidation_date - timedelta(days=1)
    elif tool == "PROTEST":
        deadline = e.liquidation_date + timedelta(days=w["protest_days_after_liquidation"]["value"])
    elif (tool == "PRIOR_DISCLOSURE" and state.startswith("LIQUIDATED")
          and (as_of - e.liquidation_date).days <= w["cbp_reliquidation_days_after_liquidation"]["value"]):
        note = "Within 90 days of liquidation CBP may still reliquidate on its own (19 CFR 173.3)."
    return tool, deadline, note


# ---------- the whole list ----------

def build(exceptions: pd.DataFrame, lines: pd.DataFrame, entries: pd.DataFrame, parts: pd.DataFrame,
          invoices: pd.DataFrame, brokers: pd.DataFrame, triage: pd.DataFrame, hts: pd.DataFrame, as_of: date,
          rules: dict | None = None, stack: Stack | None = None) -> pd.DataFrame:
    """One row per routable exception: impact, tool, owner, deadline, bucket and what to change."""
    rules = rules or load_rules()
    pricer = Pricer(stack or Stack(), hts)
    for df, cols in ((lines, ["entry_date"]), (entries, ["entry_date", "liquidation_date", "scheduled_liquidation_date"])):
        for c in cols:
            df[c] = pd.to_datetime(df[c]).dt.date
    line_ix = lines.set_index(["entry_number", "line_number"])
    entry_ix = entries.set_index("entry_number")
    part_ix = parts.set_index(["importer_id", "part_number"])
    inv_ix = invoices.set_index(["invoice_number", "invoice_line"]).invoice_value
    broker_name = brokers.set_index("broker_id").broker_name.to_dict()
    cape_open = set(triage.loc[triage.route.eq(ROUTE_CAPE), "entry_number"])
    seq = rules["sequencing"]["psc_before_cape"]["text"]
    rows = []
    x = exceptions[exceptions.check_id.isin(rules["checks"])].sort_values(["entry_number", "line_number", "check_id"])
    for r in x.itertuples(index=False):
        line = line_ix.loc[(r.entry_number, int(r.line_number))]
        line = line.copy()
        line["line_number"] = int(r.line_number)
        e = entry_ix.loc[r.entry_number]
        part = part_ix.loc[(line.importer_id, line.part_number)]
        spec = rules["checks"][r.check_id]
        impact, filed, corrected = duty_impact(r.check_id, line, part, inv_ix.get((line.invoice_number, line.invoice_line)),
                                               r.duty_at_stake, pricer)
        tool, deadline, note = route(spec["error_class"], impact, e, as_of, rules)
        t = rules["tools"][tool]
        if tool == "PSC" and r.entry_number in cape_open:
            note = (note + " " + seq).strip()
        rows.append({
            "entry_number": r.entry_number, "line_number": int(r.line_number), "importer_id": line.importer_id,
            "importer_name": IMPORTER_NAMES.get(line.importer_id, line.importer_id), "broker_id": e.broker_id,
            "broker_name": broker_name.get(e.broker_id, e.broker_id), "part_number": line.part_number,
            "check_id": r.check_id, "issue": CHECK_PHRASES[r.check_id], "field": spec["field"], "value_filed": filed,
            "corrected_value": corrected, "fix": spec["fix"], "duty_impact": impact,
            "direction": OVER if impact > 0 else UNDER if impact < 0 else NONE,
            "entry_date": e.entry_date, "liquidation_status": e.liquidation_status,
            "liquidation_date": e.liquidation_date, "scheduled_liquidation_date": e.scheduled_liquidation_date,
            "tool": tool, "tool_label": t["label"], "owner": t["owner"], "deadline_date": deadline,
            "days_remaining": None if deadline is None else (deadline - as_of).days, "action": t["action"],
            "note": note, "confidence": t["confidence"], "source_url": t["source_url"],
        })
    out = pd.DataFrame(rows)
    out["direction_label"] = out.direction.map(DIRECTION_LABELS)
    out["days_remaining"] = pd.array(out.days_remaining.tolist(), dtype="Int64")
    out["deadline_bucket"] = out.days_remaining.map(deadline_bucket)
    out["abs_impact"] = out.duty_impact.abs()
    return out


def action_list(c: pd.DataFrame) -> pd.DataFrame:
    """Candidates something can still be done about, ranked by deadline bucket, then dollars (as the refund list)."""
    a = c[~c.tool.isin(["CLOSED"])].copy()
    cols, asc = RANK_ORDER
    cols = [k if k != "ieepa_duty" else "abs_impact" for k in cols] + ["line_number", "check_id"]
    a = a.sort_values(cols, ascending=[*asc, True, True], na_position="last", kind="mergesort").reset_index(drop=True)
    a.insert(0, "rank", a.index + 1)
    return a


def summary(c: pd.DataFrame) -> pd.DataFrame:
    return (c.groupby(["importer_id", "broker_id", "broker_name", "tool", "tool_label", "direction"], as_index=False)
             .agg(lines=("line_number", "size"), entries=("entry_number", "nunique"), duty_impact=("duty_impact", "sum"),
                  earliest_deadline=("deadline_date", "min"))
             .sort_values(["importer_id", "broker_id", "tool", "direction"]).reset_index(drop=True))


def psc_requests(a: pd.DataFrame) -> pd.DataFrame:
    """The sheet a client sends its broker: one row per PSC change, soonest last day first."""
    p = a[a.tool.eq("PSC")]
    return p[["broker_name", "importer_name", "entry_number", "line_number", "part_number", "issue", "field",
              "value_filed", "corrected_value", "fix", "duty_impact", "direction_label", "deadline_date",
              "days_remaining", "note"]].sort_values(["broker_name", "deadline_date", "entry_number", "line_number"])


def broker_error_rates(c: pd.DataFrame, entries: pd.DataFrame, lines: pd.DataFrame) -> pd.DataFrame:
    """Correction candidates per 1,000 lines filed, by broker and issue: where the errors come from."""
    filed = lines.merge(entries[["entry_number", "broker_id"]], on="entry_number").groupby("broker_id").size()
    g = c.groupby(["broker_id", "broker_name", "issue"], as_index=False).agg(
        candidates=("line_number", "size"), duty_impact_abs=("abs_impact", "sum"))
    g["lines_filed"] = g.broker_id.map(filed)
    g["per_1000_lines"] = (1000 * g.candidates / g.lines_filed).round(2)
    return g.sort_values(["broker_id", "per_1000_lines"], ascending=[True, False]).reset_index(drop=True)
