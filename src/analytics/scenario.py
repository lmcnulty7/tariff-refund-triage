"""Tariff scenario model: landed cost what-if on the 12 months of entries ending on the analysis date.

Baseline is today's duty stack: every line is re-priced with the stack in force on the analysis date
(config/tariff_stack.yaml through common.tariff_stack.Stack), so a line entered under the Section 122
surcharge in March is priced as if entered today. Baseline duty = column 1 duty + the stack's additional
rate x entered value; landed cost adds the allocated MPF.

A scenario is one of:
  add           an extra ad valorem rate for selected countries and/or HTS chapters, optionally exempting
                lines with a USMCA claim
  stack_change  a change to the rules themselves (a tier rate, or new products under Section 232); the
                line is re-priced with the changed stack and the difference is the scenario's added duty
  ieepa_as_of   the IEEPA schedule as it stood on a given date, added on top of today's stack
"""
from __future__ import annotations

import copy
from datetime import date, timedelta

import pandas as pd

from common.tariff_stack import Stack
from synth.schedule import Schedule


def window(cfg: dict, as_of: date) -> tuple[date, date]:
    """The scenario window: `window_months` months ending on the analysis date."""
    return as_of - timedelta(days=round(365.25 * cfg["window_months"] / 12)) + timedelta(days=1), as_of


def stack_rate_pct(d: pd.DataFrame, stack: Stack, on: date, hts: pd.DataFrame) -> pd.Series:
    """Additional ad valorem rate of each line under `stack` on date `on` (IEEPA excluded: it has ended)."""
    ref = hts.set_index("hts10")
    general, free = ref.general_rate_pct.astype(float).to_dict(), ref.usmca_free.astype(bool).to_dict()
    cache: dict[tuple, float] = {}
    out = []
    for code, origin, spi in zip(d.hts10, d.country_of_origin, d.spi_code, strict=True):
        key = (code, origin, spi == "S")
        if key not in cache:
            usmca = spi == "S"
            cache[key] = sum(x.rate_pct for x in stack.layers_for(
                code, origin, on, general[code], usmca_claimed=usmca, usmca_duty_free=usmca and free[code])
                if x.program != "IEEPA")
        out.append(cache[key])
    return pd.Series(out, index=d.index, dtype=float)


def base_frame(lines: pd.DataFrame, entries: pd.DataFrame, start: date, end: date, stack: Stack, on: date,
               hts: pd.DataFrame) -> pd.DataFrame:
    d = lines.copy()
    d["entry_date"] = pd.to_datetime(d.entry_date).dt.date
    d = d[(d.entry_date >= start) & (d.entry_date <= end)]
    mpf = entries.set_index("entry_number")
    share = d.entered_value / d.entry_number.map(mpf.line_entered_value)
    d["mpf_alloc"] = share * d.entry_number.map(mpf.mpf_amount).astype(float)
    d["baseline_rate_pct"] = stack_rate_pct(d, stack, on, hts)
    d["baseline_duty"] = d.base_duty.astype(float) + d.entered_value.astype(float) * d.baseline_rate_pct / 100
    d["baseline_landed"] = d.entered_value + d.baseline_duty + d.mpf_alloc
    return d


def changed_stack(stack: Stack, spec: dict) -> Stack:
    """A copy of the stack with the scenario's rule change applied."""
    cfg, scope = copy.deepcopy(stack.cfg), dict(stack.scope)
    fl = next(p for p in cfg["programs"] if p["id"] == "SECTION_301_FL")
    for tier, rate in (spec.get("tier_rates") or {}).items():
        fl["tiers"][tier]["rate_pct"] = rate
    new = spec.get("s232_scope")
    if new:
        chapters = tuple(str(c).zfill(2) for c in new["chapters"])
        for code, row in stack.scope.items():
            if code.startswith(chapters) and not row["s232_group"]:
                scope[code] = {**row, "s232_group": new["group"], "s232_from": None}
    return Stack(cfg=cfg, scope=scope, ieepa=stack.ieepa)


def apply(d: pd.DataFrame, spec: dict, stack: Stack | None = None, on: date | None = None,
          hts: pd.DataFrame | None = None, schedule: Schedule | None = None) -> pd.DataFrame:
    x = d.copy()
    kind = spec.get("type", "add")
    if kind == "ieepa_as_of":
        sched = schedule or Schedule()
        when = date.fromisoformat(spec["date"])
        # column 1 rate actually paid, needed for the 15% all-in (top-up) structures
        x["_base_rate"] = (100 * x.base_duty / x.entered_value.where(x.entered_value > 0)).fillna(0).round(2)
        rate = {}
        keys = x[["country_of_origin", "spi_code", "_base_rate"]].drop_duplicates()
        for c, spi, br in keys.itertuples(index=False):
            rate[(c, spi, br)] = sum(ln.rate_pct for ln in sched.lines_for(
                c, when, usmca_claimed=spi == "S", base_rate_pct=float(br)))
        x["added_rate_pct"] = [rate[k] for k in zip(x.country_of_origin, x.spi_code, x._base_rate, strict=True)]
        x = x.drop(columns="_base_rate")
    elif kind == "stack_change":
        x["added_rate_pct"] = stack_rate_pct(x, changed_stack(stack, spec), on, hts) - x.baseline_rate_pct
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
    x["scenario_key"] = spec.get("key", "custom")
    x["scenario"] = spec["name"]
    return x


def summarize(x: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    g = x.groupby(by, as_index=False).agg(
        entered_value=("entered_value", "sum"), baseline_duty=("baseline_duty", "sum"),
        baseline_landed=("baseline_landed", "sum"), scenario_added_duty=("scenario_added_duty", "sum"),
        scenario_landed=("scenario_landed", "sum"))
    g["landed_cost_change_pct"] = 100 * (g.scenario_landed / g.baseline_landed - 1)
    return g
