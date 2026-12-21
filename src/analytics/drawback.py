"""Duty drawback screen: substitution unused merchandise drawback (19 U.S.C. 1313(j)(2)).

Exports are matched to imports of the same 8-digit HTS (the TFTEA substitution standard; 10-digit when the
8-digit description begins with "Other") inside the
statutory windows in config/analytics.yaml. Within a match set the import lines with the highest duty per unit
are designated first, as claimants usually do. Estimated refund = refund_share x designated duty.

IEEPA duty is excluded from the drawback base because it is being recovered in full through the refund
paths; counting it twice would overstate recovery. The excluded amount is reported separately.

Exports to USMCA countries are left out: exporting merchandise substituted for the import to Canada or Mexico
"shall not constitute an exportation" for substitution drawback (19 U.S.C. 1313(j)(4)(A)). The summary also
carries what the estimate would be if every export counted, so the effect of that rule is visible (D080).
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd


def match_key(code10: str, other_8digit: set[str]) -> str:
    """8-digit HTS, or the full 10 digits when the 8-digit description begins with "Other" (1313(j)(5))."""
    return code10 if code10[:8] in other_8digit else code10[:8]


def _designate(imp: pd.DataFrame, exports: pd.DataFrame, share: float, years_export: int) -> pd.DataFrame:
    """Match exports (oldest first) to import lines of the same key, highest duty per unit first."""
    imp = imp.copy()
    groups = {k: g.index.tolist() for k, g in imp.groupby(["importer_id", "match_key"])}
    rows = []
    for x in exports.sort_values(["export_date", "export_id"]).itertuples():
        xdate = pd.Timestamp(x.export_date).date()
        need = float(x.quantity)
        for idx in groups.get((x.importer_id, x.match_key), []):
            if need <= 0:
                break
            r = imp.loc[idx]
            if r.remaining <= 0 or r.entry_date > xdate:
                continue
            if xdate > r.entry_date + timedelta(days=int(365.25 * years_export)):
                continue
            q = min(need, r.remaining)
            imp.at[idx, "remaining"] = r.remaining - q
            need -= q
            rows.append({
                "export_id": x.export_id, "importer_id": x.importer_id, "export_date": xdate,
                "destination_country": x.destination_country, "match_key": x.match_key,
                "entry_number": r.entry_number, "line_number": r.line_number, "import_date": r.entry_date,
                "designated_qty": q, "duty_per_unit": r.duty_per_unit,
                "designated_duty": q * r.duty_per_unit, "estimated_drawback": share * q * r.duty_per_unit,
                "ieepa_excluded": q * r.ieepa_per_unit,
            })
    return pd.DataFrame(rows)


def screen(lines: pd.DataFrame, exports: pd.DataFrame, cfg: dict, as_of: date,
           other_8digit: set[str] | None = None, eligible_cols: tuple[str, ...] = ("s301_duty",),
           ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """lines: fct_entry_line (formal entries). exports: stg_exports. Returns (matches, summary).
    other_8digit: 8-digit codes whose description begins with "Other" (matched at 10 digits).
    eligible_cols: duty columns that count toward drawback besides base duty. run.py passes the columns of
    every program marked drawback_eligible in config/tariff_stack.yaml; IEEPA and Section 232 are not."""
    other_8digit = other_8digit or set()
    years_export = cfg["substitution_export_window_years"]
    years_claim = cfg["claim_filing_window_years"]
    share = cfg["refund_share"]
    usmca = set(cfg.get("usmca_countries", []))
    imp = lines[lines.entry_type.eq("01") & lines.quantity.gt(0)].copy()
    imp["entry_date"] = pd.to_datetime(imp.entry_date).dt.date
    imp["eligible_duty"] = imp.base_duty + sum(imp[c] for c in eligible_cols)
    imp["duty_per_unit"] = imp.eligible_duty / imp.quantity
    imp["ieepa_per_unit"] = imp.ieepa_duty / imp.quantity
    imp["remaining"] = imp.quantity.astype(float)
    imp["match_key"] = imp.hts10.map(lambda c: match_key(c, other_8digit))
    exports = exports.assign(match_key=exports.schedule_b.map(lambda c: match_key(c, other_8digit)))
    # claims must be filed within the window from import; imports past it cannot be designated
    imp = imp[imp.entry_date.map(lambda d: d + timedelta(days=int(365.25 * years_claim)) >= as_of)]
    imp = imp.sort_values(["duty_per_unit", "entry_number", "line_number"], ascending=[False, True, True])
    to_usmca = exports.destination_country.isin(usmca)
    m = _designate(imp, exports[~to_usmca], share, years_export)
    if m.empty:
        return m, pd.DataFrame()
    # the same screen with every export counted: what the estimate was before the USMCA rule was applied
    every = _designate(imp, exports, share, years_export)
    matched_exports = m.groupby("importer_id").export_id.nunique()
    s = (m.groupby("importer_id", as_index=False)
          .agg(designated_import_lines=("line_number", "size"), designated_qty=("designated_qty", "sum"),
               designated_duty=("designated_duty", "sum"), estimated_drawback=("estimated_drawback", "sum"),
               ieepa_excluded=("ieepa_excluded", "sum")))
    s["exports_matched"] = s.importer_id.map(matched_exports)
    s["exports_total"] = s.importer_id.map(exports.groupby("importer_id").size())
    s["exports_to_usmca_excluded"] = s.importer_id.map(exports[to_usmca].groupby("importer_id").size()).fillna(0).astype(int)
    s["estimate_if_all_exports_counted"] = s.importer_id.map(every.groupby("importer_id").estimated_drawback.sum())
    return m, s
