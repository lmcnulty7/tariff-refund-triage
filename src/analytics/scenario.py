"""Tariff scenario model: landed cost what-if on the last 12 months of entries.

Baseline is the post-ruling regime: base duty + Section 301 + MPF (IEEPA duties no longer collected).
A scenario adds an ad valorem rate for selected countries and/or HTS chapters, optionally exempting lines with a
USMCA claim, or re-applies the IEEPA schedule as it stood on a given date.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from synth.schedule import Schedule


def base_frame(lines: pd.DataFrame, entries: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    d = lines.copy()
    d["entry_date"] = pd.to_datetime(d.entry_date).dt.date
    d = d[(d.entry_date >= start) & (d.entry_date <= end)]
    mpf = entries.set_index("entry_number")
    share = d.entered_value / d.entry_number.map(mpf.line_entered_value)
    d["mpf_alloc"] = share * d.entry_number.map(mpf.mpf_amount).astype(float)
    d["baseline_duty"] = d.base_duty + d.s301_duty
    d["baseline_landed"] = d.entered_value + d.baseline_duty + d.mpf_alloc
    return d


def apply(d: pd.DataFrame, spec: dict, schedule: Schedule | None = None) -> pd.DataFrame:
    x = d.copy()
    if spec.get("type") == "ieepa_as_of":
        sched = schedule or Schedule()
        on = date.fromisoformat(spec["date"])
        # column 1 rate actually paid, needed for the 15% all-in (top-up) structures
        x["_base_rate"] = (100 * x.base_duty / x.entered_value.where(x.entered_value > 0)).fillna(0).round(2)
        rate = {}
        keys = x[["country_of_origin", "spi_code", "_base_rate"]].drop_duplicates()
        for c, spi, br in keys.itertuples(index=False):
            rate[(c, spi, br)] = sum(ln.rate_pct for ln in sched.lines_for(
                c, on, usmca_claimed=spi == "S", base_rate_pct=float(br)))
        x["added_rate_pct"] = [rate[k] for k in zip(x.country_of_origin, x.spi_code, x._base_rate, strict=True)]
        x = x.drop(columns="_base_rate")
    else:
        mask = pd.Series(True, index=x.index)
        if spec.get("countries") not in (None, "ALL"):
            mask &= x.country_of_origin.isin(spec["countries"])
        if spec.get("chapters") not in (None, "ALL"):
            mask &= x.hts_chapter.isin([str(c).zfill(2) for c in spec["chapters"]])
        if spec.get("exempt_usmca_claimed"):
            mask &= ~x.spi_code.eq("S")
        x["added_rate_pct"] = mask.astype(float) * float(spec["add_rate_pct"])
    x["scenario_added_duty"] = x.entered_value.astype(float) * x.added_rate_pct / 100
    x["scenario_landed"] = x.baseline_landed + x.scenario_added_duty
    x["scenario"] = spec["name"]
    return x


def summarize(x: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    g = x.groupby(by, as_index=False).agg(
        entered_value=("entered_value", "sum"), baseline_duty=("baseline_duty", "sum"),
        baseline_landed=("baseline_landed", "sum"), scenario_added_duty=("scenario_added_duty", "sum"),
        scenario_landed=("scenario_landed", "sum"))
    g["landed_cost_change_pct"] = 100 * (g.scenario_landed / g.baseline_landed - 1)
    return g
