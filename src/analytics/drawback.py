"""Duty drawback workbench: unused merchandise drawback (19 U.S.C. 1313(j)) as a claim ledger.

Every export shipment is placed on import lines under one provision (unused merchandise) and one of two methods.
The rules, each with its source, are config/drawback_rules.yaml.

  direct identification, 1313(j)(1)
      The exported units are the imported units. Shown by the shipment's lot reference; without one, by
      first-in first-out on the same part (19 CFR 190.14), which needs complete inventory records, so those
      rows are sized but not counted as claimable. Refund: 99% of the duty paid on the units. Exports to Canada
      and Mexico in the same condition qualify in full (19 CFR 182.45(b)).
  substitution, 1313(j)(2)
      Merchandise of the same 8-digit HTS (10-digit under an "other" description) stands in for the import.
      Refund: 99% of the lesser of the duty paid on the import, averaged per unit over the entry line, and the
      duty the exported article would pay if imported (19 CFR 190.32). Exports to Canada or Mexico do not count
      (1313(j)(4)(A)).

One entry line is never used under both methods (19 CFR 190.51(a)(3)) and no unit is designated twice.
Only duty-paid lines are designated. Eligible duty is column 1 duty plus the programs marked drawback_eligible
in config/tariff_stack.yaml. IEEPA duty is left out because the refund routes recover it, and Section 232 duty
because it comes back, if at all, only on manufacturing claims; both are reported per row.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import yaml

from common.labels import STATE_READY, STATE_STEP
from common.paths import CONFIG

DIRECT, SUBSTITUTION = "DIRECT_IDENTIFICATION", "SUBSTITUTION"
CLAIMABLE, NEEDS_RECORDS = "CLAIMABLE", "NEEDS_RECORDS"
BY_RECOVERABLE, BY_EXPIRY, BY_DUTY_PAID = "recoverable", "expiry", "duty_paid"   # substitution designation orders
LIMIT_IMPORT, LIMIT_EXPORT, LIMIT_NONE = "duty paid on the import", "duty on the exported article", "no limit applies"
GAP_LOT, GAP_CORRECTION, GAP_CAPE = "LOT_REFERENCE_MISSING", "OPEN_CORRECTION", "CAPE_FIRST"
# why a shipment, or part of one, found no import line
NO_DUTY_ON_LOT = "the lot paid no eligible duty"
LOT_NOT_OPEN = "the lot is not open to a direct identification claim"
LOT_USED_UP = "the lot's quantity is already designated"
NO_IMPORT_FOR_KEY = "no duty-paid import of the same HTS inside the windows"
NO_IMPORT_FOR_PART = "no earlier import of the same part inside the windows"
UNPLACED_COLUMNS = ["export_id", "importer_id", "method", "claim_status", "quantity_not_placed", "reason"]
BASE_COLUMNS = ["export_id", "importer_id", "export_date", "destination_country", "part_number", "match_key",
                "entry_number", "line_number", "import_date", "import_part_number", "provision", "method",
                "claim_status", "designated_qty", "export_unit_value", "import_unit_value", "duty_per_unit",
                "exported_article_duty_per_unit", "recoverable_per_unit", "limited_by", "designated_duty",
                "estimated_drawback", "held_back_by_limit", "ieepa_excluded", "s232_excluded", "claim_deadline_date"]


def load_rules(path: Path | None = None) -> dict:
    return yaml.safe_load((path or CONFIG / "drawback_rules.yaml").read_text())


def years_after(d: date, years: int) -> date:
    """The same calendar day `years` later (28 February for a 29 February start)."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def match_key(code10: str, other_8digit: set[str]) -> str:
    """8-digit HTS, or the full 10 digits when the 8-digit description begins with "Other" (1313(j)(5))."""
    return code10 if code10[:8] in other_8digit else code10[:8]


def import_lines(lines: pd.DataFrame, rules: dict, as_of: date, other_8digit: set[str] | None = None,
                 eligible_cols: tuple[str, ...] = ("s301_duty",)) -> pd.DataFrame:
    """Formal-entry lines that can still be designated on the analysis date, with the per-unit amounts.

    eligible_cols: duty columns that count besides base_duty (run.py passes one per program marked
    drawback_eligible). duty_per_unit is per unit averaging: the line's eligible duty spread equally over its
    units (19 CFR 190.2)."""
    w = rules["windows"]
    other_8digit = other_8digit or set()
    imp = lines[lines.entry_type.eq("01") & lines.quantity.gt(0)].copy()
    imp["entry_date"] = pd.to_datetime(imp.entry_date).dt.date
    imp["claim_deadline_date"] = imp.entry_date.map(lambda d: years_after(d, w["claim_within_years_of_import"]))
    imp = imp[imp.claim_deadline_date >= as_of]                 # a claim can still be filed today
    imp["export_before_date"] = imp.entry_date.map(lambda d: years_after(d, w["export_within_years_of_import"]))
    cols = ("base_duty", *eligible_cols)
    imp["eligible_duty"] = sum(imp[c].astype(float) for c in cols)
    for c in cols:
        imp[f"{c}_per_unit"] = imp[c].astype(float) / imp.quantity
    imp["duty_per_unit"] = imp.eligible_duty / imp.quantity
    imp["duty_rate"] = (imp.eligible_duty / imp.entered_value.astype(float)).where(imp.entered_value > 0, 0.0)
    imp["import_unit_value"] = imp.entered_value.astype(float) / imp.quantity
    imp["ieepa_per_unit"] = imp.ieepa_duty.astype(float) / imp.quantity
    s232 = imp.s232_duty.astype(float) if "s232_duty" in imp else 0.0
    imp["s232_per_unit"] = s232 / imp.quantity
    imp["match_key"] = imp.hts10.map(lambda c: match_key(c, other_8digit))
    imp.attrs["program_cols"] = cols
    return imp.sort_values(["entry_date", "entry_number", "line_number"]).reset_index(drop=True)


class Ledger:
    """Import lines, the quantity still free on each, and the method each line is committed to."""

    def __init__(self, imp: pd.DataFrame, rules: dict):
        self.rules, self.share = rules, float(rules["refund_share"])
        self.cols = imp.attrs.get("program_cols", ("base_duty",))
        self.n = len(imp)
        a = {c: imp[c].to_numpy() for c in imp.columns}
        self.a = a
        self.rem = imp.quantity.to_numpy(dtype=float).copy()
        self.method = [""] * self.n                 # "", DIRECT or SUBSTITUTION: the no-split rule
        self.rows: list[dict] = []
        self.unplaced: list[dict] = []
        self.by_lot = {(e, int(ln)): i for i, (e, ln) in enumerate(zip(a["entry_number"], a["line_number"], strict=True))}
        self.by_key: dict[tuple, list[int]] = {}
        self.by_part: dict[tuple, list[int]] = {}
        for i in range(self.n):                     # imp is sorted oldest first, so each list is too
            self.by_key.setdefault((a["importer_id"][i], a["match_key"][i]), []).append(i)
            self.by_part.setdefault((a["importer_id"][i], a["part_number"][i]), []).append(i)

    # ---- one designation
    def _in_window(self, i: int, xdate: date) -> bool:
        """The import precedes the export, and the export falls inside the period that begins at import."""
        return self.a["entry_date"][i] <= xdate < self.a["export_before_date"][i]

    def recoverable(self, i: int, unit_value: float, limit: bool) -> tuple[float, float]:
        """(recoverable duty per unit, duty per unit on the exported article). With the limit, the smaller of the
        duty paid per unit on the import and the import's duty rate applied to the export's unit value."""
        paid = float(self.a["duty_per_unit"][i])
        if not limit:
            return paid, float("nan")
        exported = float(self.a["duty_rate"][i]) * unit_value
        return min(paid, exported), exported

    def _take(self, x, i: int, q: float, method: str, status: str, limit: bool) -> None:
        a = self.a
        paid = float(a["duty_per_unit"][i])
        rec, exported = self.recoverable(i, float(x.unit_value), limit)
        factor = rec / paid if paid > 0 else 0.0
        self.rem[i] -= q
        self.method[i] = method
        row = {
            "export_id": x.export_id, "importer_id": x.importer_id, "export_date": pd.Timestamp(x.export_date).date(),
            "destination_country": x.destination_country, "part_number": x.part_number, "match_key": a["match_key"][i],
            "entry_number": a["entry_number"][i], "line_number": int(a["line_number"][i]),
            "import_date": a["entry_date"][i], "import_part_number": a["part_number"][i],
            "provision": self.rules["provision"]["id"], "method": method, "claim_status": status,
            "designated_qty": q, "export_unit_value": float(x.unit_value),
            "import_unit_value": float(a["import_unit_value"][i]), "duty_per_unit": paid,
            "exported_article_duty_per_unit": exported, "recoverable_per_unit": rec,
            "limited_by": LIMIT_NONE if not limit else (LIMIT_EXPORT if exported < paid else LIMIT_IMPORT),
            "designated_duty": q * paid, "estimated_drawback": self.share * q * rec,
            "held_back_by_limit": self.share * q * (paid - rec),
            "ieepa_excluded": q * float(a["ieepa_per_unit"][i]), "s232_excluded": q * float(a["s232_per_unit"][i]),
            "claim_deadline_date": a["claim_deadline_date"][i],
        }
        for c in self.cols:                          # the refund split by duty program, scaled when the limit binds
            row[f"drawback_{c}"] = self.share * q * float(a[f"{c}_per_unit"][i]) * factor
        self.rows.append(row)

    def _fill(self, x, candidates: list[int], method: str, status: str, limit: bool, reason: str) -> None:
        need = float(x.quantity)
        for i in candidates:
            if need <= 0:
                break
            q = min(need, self.rem[i])
            if q > 0:
                self._take(x, i, q, method, status, limit)
                need -= q
        if need > 0:
            self.unplaced.append({"export_id": x.export_id, "importer_id": x.importer_id, "method": method,
                                  "claim_status": status, "quantity_not_placed": need, "reason": reason})

    @staticmethod
    def _in_order(exports: pd.DataFrame):
        return exports.sort_values(["export_date", "export_id"]).itertuples()

    # ---- the three passes
    def designate_direct(self, exports: pd.DataFrame) -> None:
        """Shipments with a lot reference: the import line named by the lot, nothing else."""
        for x in self._in_order(exports):
            i = self.by_lot.get((x.lot_entry_number, int(x.lot_line_number)))
            open_ = (i is not None and self.a["importer_id"][i] == x.importer_id
                     and self.a["part_number"][i] == x.part_number and self.method[i] != SUBSTITUTION
                     and self._in_window(i, pd.Timestamp(x.export_date).date()))
            paid = open_ and float(self.a["duty_per_unit"][i]) > 0
            reason = (NO_DUTY_ON_LOT if open_ and not paid else LOT_NOT_OPEN if not open_ else LOT_USED_UP)
            self._fill(x, [i] if paid else [], DIRECT, CLAIMABLE, limit=False, reason=reason)

    def designate_substitution(self, exports: pd.DataFrame, order: str = BY_RECOVERABLE, limit: bool = True) -> None:
        """Shipments matched on the HTS key. The claimant chooses the import line; `order` is that choice."""
        a = self.a
        for x in self._in_order(exports):
            xdate, uv = pd.Timestamp(x.export_date).date(), float(x.unit_value)
            cand = [i for i in self.by_key.get((x.importer_id, x.match_key), [])
                    if self.rem[i] > 0 and self.method[i] != DIRECT and float(a["duty_per_unit"][i]) > 0
                    and self._in_window(i, xdate)]
            if order == BY_RECOVERABLE:      # most recoverable first; among equals keep high-duty lines for later
                cand.sort(key=lambda i: (-self.recoverable(i, uv, limit)[0], a["duty_per_unit"][i],
                                         a["entry_date"][i], a["entry_number"][i], a["line_number"][i]))
            elif order == BY_DUTY_PAID:      # the order the first published screen used
                cand.sort(key=lambda i: (-a["duty_per_unit"][i], a["entry_number"][i], a["line_number"][i]))
            elif order != BY_EXPIRY:         # BY_EXPIRY is the stored order: oldest import, earliest claim deadline
                raise ValueError(order)
            self._fill(x, cand, SUBSTITUTION, CLAIMABLE, limit, reason=NO_IMPORT_FOR_KEY)

    def designate_fifo(self, exports: pd.DataFrame) -> None:
        """Shipments to be identified with no lot reference: first-in first-out on the same part (19 CFR 190.14).
        The oldest units go first whatever duty they carry. Not claimable until inventory records support it."""
        for x in self._in_order(exports):
            xdate = pd.Timestamp(x.export_date).date()
            cand = [i for i in self.by_part.get((x.importer_id, x.part_number), [])
                    if self.rem[i] > 0 and self.method[i] != SUBSTITUTION and self._in_window(i, xdate)]
            self._fill(x, cand, DIRECT, NEEDS_RECORDS, limit=False, reason=NO_IMPORT_FOR_PART)

    def frame(self) -> pd.DataFrame:
        cols = BASE_COLUMNS + [f"drawback_{c}" for c in self.cols]
        return pd.DataFrame(self.rows, columns=cols)


def run(imp: pd.DataFrame, exports: pd.DataFrame, rules: dict, other_8digit: set[str] | None = None, *,
        order: str | None = None, limit: bool = True, direct: bool = True, direct_everywhere: bool = False,
        fifo: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One pass over every shipment. Returns (ledger, quantities that found no import line).

    Default: lot-identified shipments to Canada and Mexico by direct identification; every other destination by
    substitution; Canada and Mexico shipments without a lot by first-in first-out as "needs records".
    direct_everywhere uses the lot wherever one exists, for the comparison of designation choices."""
    sub = rules["methods"][SUBSTITUTION]
    order = order or sub["designation_order"]
    other_8digit = other_8digit or set()
    x = exports.assign(match_key=exports.schedule_b.map(lambda c: match_key(c, other_8digit)))
    to_usmca = x.destination_country.isin(set(sub["not_an_exportation_to"]))
    has_lot = x.lot_entry_number.notna() if "lot_entry_number" in x else pd.Series(False, index=x.index)
    by_lot = has_lot & (to_usmca | direct_everywhere) & direct
    led = Ledger(imp, rules)
    led.designate_direct(x[by_lot])                       # first: these lines close to substitution
    led.designate_substitution(x[~to_usmca & ~by_lot], order, limit)
    if fifo:
        led.designate_fifo(x[to_usmca & ~by_lot])
    return led.frame(), pd.DataFrame(led.unplaced, columns=UNPLACED_COLUMNS)


def claimable(m: pd.DataFrame) -> pd.DataFrame:
    return m[m.claim_status == CLAIMABLE]


def bridge(imp: pd.DataFrame, exports: pd.DataFrame, rules: dict, other_8digit: set[str], final: pd.DataFrame) -> pd.DataFrame:
    """From the first published estimate to the ledger's claimable total, one rule at a time."""
    def subst(m):
        return float(m[(m.method == SUBSTITUTION)].estimated_drawback.sum())
    kw = {"direct": False, "fifo": False}
    first = subst(run(imp, exports, rules, other_8digit, order=BY_DUTY_PAID, limit=False, **kw)[0])
    limited = subst(run(imp, exports, rules, other_8digit, order=BY_DUTY_PAID, limit=True, **kw)[0])
    reordered = subst(run(imp, exports, rules, other_8digit, order=BY_RECOVERABLE, limit=True, **kw)[0])
    fin = claimable(final)
    steps = [("First published estimate: substitution, highest duty paid first, no limit", first),
             ("Lesser-of limit: duty on the exported article caps the refund", limited),
             ("Designation by highest recoverable duty instead of highest duty paid", reordered),
             ("No-split rule: lines used for direct identification are closed to substitution", subst(fin)),
             ("Direct identification of lot-traced shipments to Canada and Mexico", float(fin.estimated_drawback.sum()))]
    out = pd.DataFrame(steps, columns=["step", "claimable_drawback"])
    out["change"] = out.claimable_drawback.diff().fillna(0.0)
    return out


def compare_orders(imp: pd.DataFrame, exports: pd.DataFrame, rules: dict, other_8digit: set[str]) -> pd.DataFrame:
    """The same shipments under three designation choices. Only the claimable rows are counted."""
    choices = [("Substitution by highest recoverable duty; lots to Canada and Mexico", {"order": BY_RECOVERABLE}),
               ("Substitution by earliest expiry; lots to Canada and Mexico", {"order": BY_EXPIRY}),
               ("Direct identification wherever a lot is known; substitution for the rest",
                {"order": BY_RECOVERABLE, "direct_everywhere": True})]
    rows = []
    for label, kw in choices:
        c = claimable(run(imp, exports, rules, other_8digit, **kw)[0])
        rows.append({"choice": label, "claimable_drawback": float(c.estimated_drawback.sum()),
                     "substitution": float(c[c.method == SUBSTITUTION].estimated_drawback.sum()),
                     "direct_identification": float(c[c.method == DIRECT].estimated_drawback.sum()),
                     "import_lines_designated": int(c[["entry_number", "line_number"]].drop_duplicates().shape[0]),
                     "earliest_import_designated": str(c.import_date.min()) if len(c) else ""})
    return pd.DataFrame(rows)


def add_flags(m: pd.DataFrame, ieepa_entries: set[str], open_corrections: set[tuple[str, int]]) -> pd.DataFrame:
    """cape_first: the entry has an IEEPA refund to claim, and CBP wants the CAPE declaration before a drawback
    claim. open_correction: the line has an open correction that changes its duty."""
    m = m.copy()
    m["cape_first"] = m.entry_number.isin(ieepa_entries)
    m["open_correction"] = [(e, int(ln)) in open_corrections for e, ln in zip(m.entry_number, m.line_number, strict=True)]
    # ready to file: claimable with nothing ahead of it. Needs a step first: a CAPE claim, a correction or the
    # inventory records come before the claim (common.labels).
    waits = m.cape_first | m.open_correction | (m.claim_status != CLAIMABLE)
    m["state"] = waits.map({True: STATE_STEP, False: STATE_READY})
    return m


def summary(m: pd.DataFrame, exports: pd.DataFrame, unplaced: pd.DataFrame) -> pd.DataFrame:
    """Per importer, method and status."""
    s = (m.groupby(["importer_id", "method", "claim_status"], as_index=False)
          .agg(exports=("export_id", "nunique"), designations=("export_id", "size"),
               import_lines=("line_number", lambda s: int(m.loc[s.index, ["entry_number", "line_number"]].drop_duplicates().shape[0])),
               designated_qty=("designated_qty", "sum"), designated_duty=("designated_duty", "sum"),
               estimated_drawback=("estimated_drawback", "sum"), held_back_by_limit=("held_back_by_limit", "sum"),
               ieepa_excluded=("ieepa_excluded", "sum"), s232_excluded=("s232_excluded", "sum")))
    s["exports_total"] = s.importer_id.map(exports.groupby("importer_id").size())
    s["exports_not_fully_placed"] = s.importer_id.map(unplaced.groupby("importer_id").export_id.nunique()).fillna(0).astype(int)
    return s


def by_program(m: pd.DataFrame, labels: dict[str, str]) -> pd.DataFrame:
    """Refund by duty program, method and status. labels: duty column -> program name."""
    cols = [c for c in m.columns if c.startswith("drawback_")]
    long = (m[["method", "claim_status", *cols]]
            .melt(id_vars=["method", "claim_status"], var_name="duty_column", value_name="estimated_drawback"))
    long["duty_column"] = long.duty_column.str.removeprefix("drawback_")
    long["program"] = long.duty_column.map(labels)
    return (long.groupby(["duty_column", "program", "method", "claim_status"], as_index=False)
                .estimated_drawback.sum().sort_values(["duty_column", "method", "claim_status"]))


def calendar(m: pd.DataFrame) -> pd.DataFrame:
    """Refund by the year its claim deadline falls in (import date plus the claim window)."""
    d = m.assign(deadline_year=pd.to_datetime(m.claim_deadline_date).dt.year)
    return (d.groupby(["deadline_year", "claim_status"], as_index=False)
             .agg(estimated_drawback=("estimated_drawback", "sum"), designations=("export_id", "size"),
                  earliest_deadline=("claim_deadline_date", "min")))


def proof_gaps(m: pd.DataFrame, rules: dict) -> pd.DataFrame:
    """One row per ledger row and gap. Needs add_flags first."""
    g = rules["proof_gaps"]
    parts = [m[m.claim_status == NEEDS_RECORDS].assign(gap=GAP_LOT),
             m[(m.claim_status == CLAIMABLE) & m.open_correction].assign(gap=GAP_CORRECTION),
             m[(m.claim_status == CLAIMABLE) & m.cape_first].assign(gap=GAP_CAPE)]
    out = pd.concat(parts, ignore_index=True)
    out["gap_label"] = out.gap.map(lambda k: g[k]["label"])
    out["what_to_do"] = out.gap.map(lambda k: " ".join(g[k]["what_to_do"].split()))
    return out[["gap", "gap_label", "importer_id", "export_id", "entry_number", "line_number", "method",
                "claim_status", "designated_qty", "estimated_drawback", "what_to_do"]]


def gap_summary(gaps: pd.DataFrame) -> pd.DataFrame:
    return (gaps.groupby(["gap", "gap_label"], as_index=False)
                .agg(designations=("export_id", "size"), exports=("export_id", "nunique"),
                     entries=("entry_number", "nunique"), estimated_drawback=("estimated_drawback", "sum"),
                     what_to_do=("what_to_do", "first")))
