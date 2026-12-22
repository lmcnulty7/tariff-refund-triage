"""One filing calendar across the four lists: every filing that has a last day, in date order.

Nothing is computed again here. The rows come from the refund triage, the correction router, the Section 122
calendar and the drawback ledger, put into one shape so an analyst can answer "what do I file, for which
importer, through which broker, by when" with one filter on one file:

    file_by, days_left, importer, broker, entry and line, list, what_to_file, amount, direction, sequence

direction says what the amount is, because the amounts must never be added across directions:
    to recover      duty that comes back if the filing succeeds
    owed            duty the importer still has to pay
    in dispute      Section 122 duty that is only kept alive, not refunded, by the filing
    no duty change  a correction that moves no money
sequence says where this filing stands against another one on the same entry. "before ..." means file this one
first; "after ..." means the other one goes first. CBP wants a correction filed before a CAPE claim and a CAPE
claim before a drawback claim, and a drawback claim waits for a correction that changes the duty paid. The
flags are the ones the router and the ledger already compute.

What is not here, because it has no last day: IEEPA entries waiting for CBP to open the class phase,
prior disclosures, errors fixed at source, and drawback shipments that still need inventory records.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from common.labels import IMPORTER_NAMES

IEEPA, CORRECTIONS, S122, DRAWBACK = "IEEPA refunds", "Corrections", "Section 122", "Drawback"
LISTS = [CORRECTIONS, IEEPA, S122, DRAWBACK]
TO_RECOVER, OWED, IN_DISPUTE, NO_DUTY = "to recover", "owed", "in dispute", "no duty change"
COLUMNS = ["file_by", "days_left", "importer_id", "importer_name", "broker_name", "entry_number", "line_number",
           "list", "what_to_file", "amount", "direction", "sequence"]
PSC_TOOLS = ("PSC", "EXTENSION_THEN_PSC")  # the corrections CBP wants filed before a CAPE claim
BEFORE_CAPE = "before the IEEPA refund claim on this entry"


def _day(x) -> date | None:
    return None if pd.isna(x) else pd.Timestamp(x).date()


def _by(when: date | None) -> str:
    return f"by {when}" if when else "no date yet"


def build(triage: pd.DataFrame, candidates: pd.DataFrame, s122: pd.DataFrame, ledger: pd.DataFrame,
          entries: pd.DataFrame, brokers: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """triage: refund_triage rows. candidates: correction candidates. s122: the Section 122 calendar.
    ledger: the drawback claim ledger with its flags. entries and brokers give each entry its broker."""
    broker_of = entries.set_index("entry_number").broker_id.map(brokers.set_index("broker_id").broker_name)

    # corrections: every candidate that can still be filed and has a last day
    c = candidates[(candidates.tool != "CLOSED") & candidates.days_remaining.notna() & (candidates.days_remaining >= 0)]
    corr = pd.DataFrame({
        "file_by": c.deadline_date.map(_day), "importer_id": c.importer_id, "broker_name": c.broker_name,
        "entry_number": c.entry_number, "line_number": c.line_number.astype("Int64"), "list": CORRECTIONS,
        "what_to_file": c.tool_label + ": " + c.fix, "amount": c.duty_impact.abs(),
        "direction": c.duty_impact.map(lambda v: TO_RECOVER if v > 0 else OWED if v < 0 else NO_DUTY),
        # the router's own flag: this correction sits on an entry with an IEEPA refund to claim in CAPE
        "sequence": c.note.fillna("").str.contains("CAPE").map({True: BEFORE_CAPE, False: ""})})
    psc = c[c.tool.isin(PSC_TOOLS)]
    psc_first = pd.to_datetime(psc.deadline_date).groupby(psc.entry_number).min().map(_day)  # entry -> first PSC day
    moves_duty = candidates[(candidates.tool != "CLOSED") & (candidates.duty_impact != 0)]
    corr_day = (pd.to_datetime(moves_duty.deadline_date)                             # line -> day, NaT if it has none
                .groupby([moves_duty.entry_number, moves_duty.line_number]).min())

    # IEEPA refunds: every entry whose route has a last day that has not passed
    t = triage[triage.days_remaining.notna() & (triage.days_remaining >= 0)]
    ieepa = pd.DataFrame({
        "file_by": t.deadline_date.map(_day), "importer_id": t.importer_id,
        "broker_name": t.entry_number.map(broker_of), "entry_number": t.entry_number,
        "line_number": pd.array([pd.NA] * len(t), dtype="Int64"), "list": IEEPA, "what_to_file": t.route,
        "amount": t.ieepa_duty, "direction": TO_RECOVER,
        "sequence": [f"after the post summary correction on this entry ({_by(psc_first[e])})"
                     if e in psc_first.index else "" for e in t.entry_number]})
    ieepa_day = t.set_index("entry_number").deadline_date.map(_day).to_dict()
    ieepa_any = set(triage.entry_number)

    # Section 122: the entries in dispute; the ones charged outside the dates are corrections and are listed there
    s = s122[s122.in_dispute & s122.next_date.notna()]
    sec = pd.DataFrame({
        "file_by": s.next_date.map(_day), "importer_id": s.importer_id, "broker_name": s.broker_name,
        "entry_number": s.entry_number, "line_number": pd.array([pd.NA] * len(s), dtype="Int64"), "list": S122,
        "what_to_file": s.next_step_label, "amount": s.s122_duty, "direction": IN_DISPUTE, "sequence": ""})

    # drawback: one row per import entry with claimable designations; the last day is the earliest claim deadline
    d = ledger[ledger.claim_status == "CLAIMABLE"]
    rows = []
    for entry, g in d.groupby("entry_number", sort=True):
        first = []
        if g.cape_first.any() and entry in ieepa_any:
            first.append(f"after the IEEPA refund claim on this entry ({_by(ieepa_day.get(entry))})")
        open_lines = g[g.open_correction]
        if len(open_lines):
            days = [corr_day.get((entry, int(ln)), pd.NaT) for ln in open_lines.line_number.unique()]
            days = [x.date() for x in days if not pd.isna(x)]
            first.append(f"after the correction on this entry ({_by(min(days) if days else None)})")
        n = len(g)
        rows.append({"file_by": _day(g.claim_deadline_date.min()), "importer_id": g.importer_id.iloc[0],
                     "broker_name": broker_of.get(entry), "entry_number": entry, "line_number": pd.NA,
                     "list": DRAWBACK, "what_to_file": f"Drawback claim ({n} designation{'' if n == 1 else 's'})",
                     "amount": float(g.estimated_drawback.sum()), "direction": TO_RECOVER,
                     "sequence": "; ".join(first)})
    dbk = pd.DataFrame(rows, columns=[k for k in COLUMNS if k not in ("days_left", "importer_name")])
    dbk["line_number"] = dbk.line_number.astype("Int64")

    out = pd.concat([corr, ieepa, sec, dbk], ignore_index=True)
    out["days_left"] = out.file_by.map(lambda x: (x - as_of).days)
    out["importer_name"] = out.importer_id.map(IMPORTER_NAMES)
    out["amount"] = out.amount.astype(float).round(2)
    out["_list"] = out["list"].map(LISTS.index)
    out = out.sort_values(["file_by", "importer_name", "broker_name", "entry_number", "_list", "line_number"],
                          kind="mergesort", na_position="first").reset_index(drop=True)
    out["file_by"] = out.file_by.astype(str)  # ISO dates: the same text in the CSV and the warehouse table
    return out[COLUMNS]


def importer_file(importer_id: str) -> str:
    """File name of one importer's calendar in outputs/, for example filing_calendar_imp_a.csv."""
    return f"filing_calendar_{importer_id.lower().replace('-', '_')}.csv"


def window(cal: pd.DataFrame, days: int) -> pd.DataFrame:
    return cal[cal.days_left.between(0, days)]


def by_importer_broker(cal: pd.DataFrame, days: int = 30) -> pd.DataFrame:
    """Filings due within `days`, per importer and broker: a count per list and the dollars per direction."""
    w = window(cal, days)
    rows = []
    for (imp, name, broker), g in w.groupby(["importer_id", "importer_name", "broker_name"], sort=True):
        row = {"importer_id": imp, "importer_name": name, "broker_name": broker, "filings": int(len(g)),
               "earliest": str(g.file_by.min())}
        for lst in LISTS:
            row[lst] = int((g["list"] == lst).sum())
        for direction in (TO_RECOVER, OWED, IN_DISPUTE):
            row[direction] = float(g[g.direction == direction].amount.sum())
        rows.append(row)
    return pd.DataFrame(rows)


def metrics(cal: pd.DataFrame) -> dict:
    """Figures for the filing calendar page. Dollars are kept per direction and never added across them."""
    def block(w: pd.DataFrame) -> dict:
        return {"filings": int(len(w)), "entries": int(w.entry_number.nunique()),
                "by_list": {lst: int((w["list"] == lst).sum()) for lst in LISTS},
                "amount": {d: float(w[w.direction == d].amount.sum()) for d in (TO_RECOVER, OWED, IN_DISPUTE)}}
    w30 = window(cal, 30)
    return {"rows": int(len(cal)), "by_list": {lst: int((cal["list"] == lst).sum()) for lst in LISTS},
            "due_7d": block(window(cal, 7)), "due_30d": block(w30),
            "before_rows": int(cal.sequence.str.startswith("before").sum()),
            "after_rows": int(cal.sequence.str.startswith("after").sum()),
            "sequenced_30d": int((w30.sequence != "").sum()),
            "first_day": str(cal.file_by.min()), "last_day": str(cal.file_by.max()),
            "by_importer_broker_30d": by_importer_broker(cal, 30).to_dict("records")}
