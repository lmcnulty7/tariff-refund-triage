"""IEEPA Chapter 99 schedule used by the generator.

`config/ieepa_synth_schedule.csv` is a simplified view of `data/reference/ieepa_ch99.csv`: one general-purpose
heading per program, country and date range. Every heading in it must exist in the reference table
(tests/test_reference.py enforces this). Product-specific carve-outs (energy, potash, Annex II goods, Section 232
goods) are not modeled; see DECISIONS.md.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

from common.paths import CONFIG


@dataclass(frozen=True)
class Ch99Line:
    heading: str
    rate_pct: float
    program: str
    family: str


def load_schedule(path=None) -> pd.DataFrame:
    df = pd.read_csv(path or CONFIG / "ieepa_synth_schedule.csv", dtype=str, keep_default_na=False)
    for c in ("effective_date", "end_date"):
        df[c] = pd.to_datetime(df[c]).dt.date
    df["usmca_exempt_from"] = df["usmca_exempt_from"].map(lambda s: pd.to_datetime(s).date() if s else None)
    df["rate_pct"] = df["rate_pct"].astype(float)
    df["excluded_countries"] = df["excluded_countries"].map(lambda s: set(filter(None, s.split(";"))))
    return df


def to_line(r: dict, base_rate_pct: float) -> Ch99Line:
    """Resolve one schedule row to the Chapter 99 line a filer reports.

    rate_mode 'topup' implements the all-in structure for the EU, Japan and Korea: additional duty is the
    schedule rate minus the column 1 rate, and goods already at or above it are reported under a 0% heading.
    """
    if r["rate_mode"] == "topup":
        if base_rate_pct >= r["rate_pct"]:
            return Ch99Line(r["heading_if_base_at_or_above"], 0.0, r["program"], r["family"])
        return Ch99Line(r["heading"], round(r["rate_pct"] - base_rate_pct, 4), r["program"], r["family"])
    return Ch99Line(r["heading"], r["rate_pct"], r["program"], r["family"])


class Schedule:
    def __init__(self, df: pd.DataFrame | None = None):
        self.df = load_schedule() if df is None else df
        self._rows = self.df.to_dict("records")

    def _applies(self, r: dict, origin: str) -> bool:
        if r["country"] == origin:
            return True
        return r["country"] == "ALL" and origin not in r["excluded_countries"]

    def lines_for(self, origin: str, entry_date: date, usmca_claimed: bool,
                  base_rate_pct: float = 0.0) -> list[Ch99Line]:
        """Chapter 99 IEEPA lines that apply to one entry line. One heading per program family."""
        best: dict[str, dict] = {}
        for r in self._rows:
            if not self._applies(r, origin) or not (r["effective_date"] <= entry_date <= r["end_date"]):
                continue
            if usmca_claimed and r["usmca_exempt_from"] and entry_date >= r["usmca_exempt_from"]:
                continue
            cur = best.get(r["family"])
            key = (r["country"] != "ALL", r["effective_date"])
            if cur is None or key > (cur["country"] != "ALL", cur["effective_date"]):
                best[r["family"]] = r
        return [to_line(r, base_rate_pct) for r in best.values()]

    def windows_for(self, origin: str) -> list[tuple[date, date, dict]]:
        """(effective, end, row) for every schedule row that can apply to an origin."""
        return [(r["effective_date"], r["end_date"], r) for r in self._rows if self._applies(r, origin)]
