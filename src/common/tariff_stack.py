"""The duty stack: which Chapter 99 rows an entry line carries on a given date.

One function, `Stack.layers_for`, answers for any product, origin and entry date. The rules are data:
config/tariff_stack.yaml (programs, windows, tiers, caps, exemptions, each with its source) and
data/reference/stack_scope.csv (which products are Section 232 goods or on an annex exemption list, built
from CBP's own lists). The generator files what this returns, the validation checks compare filings with
it, and the scenario model re-prices lines with it, so the three cannot drift apart.

Shapes of rule the engine knows:
  flat duty        heading and rate by country (Section 122, forced-labor tiers, Brazil, China by chapter)
  all-in cap       "column 1 inclusive": if the column 1 rate is below the cap, the additional duty is the cap
                   minus the column 1 rate; at or above it the duty is zero and a separate heading is filed
                   (forced-labor caps for the EU, Taiwan, Japan, Korea, Switzerland; auto parts of Japan,
                   the EU and Korea)
  exemption        tested in the order written; the first that matches replaces the duty with a zero-duty
                   filing heading (annex product list, Section 232 goods, USMCA duty-free goods)
Section 232 is decided by product, not country, and switches Section 122 and both 2026 Section 301 duties
off for the goods it covers. IEEPA is delegated unchanged to the round 1 schedule (synth.schedule.Schedule).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd
import yaml

from common.paths import CONFIG, REFERENCE

DUTY, CAPPED_DUTY, ZERO_AT_CAP, EXEMPTION = "DUTY", "CAPPED_DUTY", "ZERO_AT_CAP", "EXEMPTION"
EXEMPTION_TESTS = {"annex_list", "s232_goods", "usmca_duty_free"}
USMCA = {"CA", "MX"}


@dataclass(frozen=True)
class Layer:
    """One Chapter 99 row. rate_pct is the additional ad valorem rate charged on that row (0 for filing-only
    headings). detail carries the IEEPA program for IEEPA rows and the reason for exemption rows."""
    program: str
    heading: str
    rate_pct: float
    kind: str = DUTY
    drawback_eligible: bool = False
    detail: str = ""

    @property
    def is_duty(self) -> bool:
        return self.kind in (DUTY, CAPPED_DUTY) and self.rate_pct > 0


def _d(v) -> date | None:
    return None if v in (None, "") else (v if isinstance(v, date) else date.fromisoformat(str(v)))


def load_stack(path=None) -> dict:
    """Read and check the rules file. A rule the engine cannot interpret is an error, not a silent skip."""
    cfg = yaml.safe_load((path or CONFIG / "tariff_stack.yaml").read_text())
    ids = [p["id"] for p in cfg["programs"]]
    s232 = cfg["section_232"]
    known = set(ids) | {s232["auto_parts"]["id"], s232["metals"]["id"]}
    if set(cfg["reporting_order"]) != known:
        raise ValueError(f"reporting_order must list every program once: {sorted(known ^ set(cfg['reporting_order']))}")
    for p in cfg["programs"]:
        for e in p.get("exemptions") or []:
            if e["when"] not in EXEMPTION_TESTS:
                raise ValueError(f"{p['id']}: unknown exemption test {e['when']!r}")
            if e["when"] == "annex_list" and not e.get("scope_column"):
                raise ValueError(f"{p['id']}: an annex_list exemption needs scope_column")
        for cap in p.get("all_in_caps") or []:
            if not {"countries", "cap_pct", "heading_below", "heading_at_or_above"} <= cap.keys():
                raise ValueError(f"{p['id']}: incomplete all_in_caps entry {cap}")
    if not set(s232["exempts"]) <= set(ids):
        raise ValueError("section_232.exempts names an unknown program")
    return cfg


def load_scope(path=None) -> dict[str, dict]:
    df = pd.read_csv(path or REFERENCE / "stack_scope.csv", dtype=str, keep_default_na=False)
    flags = ["exempt_s122", "exempt_s301_fl", "exempt_s301_br"]
    return {r["hts10"]: {"s232_group": r["s232_group"], "s232_from": _d(r["s232_from"]),
                         **{f: r[f] == "True" for f in flags}} for r in df.to_dict("records")}


class Stack:
    def __init__(self, cfg: dict | None = None, scope: dict[str, dict] | None = None, ieepa=None):
        self.cfg = cfg or load_stack()
        self.scope = load_scope() if scope is None else scope
        self.eu = set(self.cfg["eu_member_states"])
        self.programs = {p["id"]: p for p in self.cfg["programs"]}
        self.s232 = self.cfg["section_232"]
        self.order = {pid: i for i, pid in enumerate(self.cfg["reporting_order"])}
        if ieepa is None:  # the round 1 schedule; imported here so common/ does not depend on synth/ at import time
            from synth.schedule import Schedule
            ieepa = Schedule()
        self.ieepa = ieepa

    # ---------- small helpers ----------

    def _in(self, origin: str, countries) -> bool:
        if countries in (None, "ALL"):
            return True
        if countries == "EU":
            return origin in self.eu
        return origin in countries

    @staticmethod
    def _open(window: dict, d: date) -> bool:
        start, end = _d(window.get("start")), _d(window.get("end"))
        return (start is None or d >= start) and (end is None or d <= end)

    @staticmethod
    def _cap(program: str, cap: dict, base_rate_pct: float, drawback: bool) -> Layer:
        """Column 1 inclusive cap: top up to the cap, or file the zero-duty heading at or above it."""
        if base_rate_pct >= cap["cap_pct"]:
            return Layer(program, cap["heading_at_or_above"], 0.0, ZERO_AT_CAP, drawback, f"column 1 at or above {cap['cap_pct']}%")
        return Layer(program, cap["heading_below"], round(cap["cap_pct"] - base_rate_pct, 4), CAPPED_DUTY, drawback,
                     f"cap {cap['cap_pct']}% less column 1")

    # ---------- Section 232 (by product) ----------

    def section_232(self, hts10: str, origin: str, d: date, base_rate_pct: float, usmca_claimed: bool) -> list[Layer]:
        group = self.scope.get(hts10, {}).get("s232_group", "")
        if not group:
            return []
        if group == "AUTO_PARTS":
            a = self.s232["auto_parts"]
            if not self._open(a["window"], d):
                return []
            dbk = a["drawback_eligible"]
            if usmca_claimed and origin in a["usmca"]["countries"]:
                return [Layer(a["id"], a["usmca"]["heading"], 0.0, EXEMPTION, dbk, "USMCA-eligible part")]
            for cap in a["all_in_caps"]:
                if self._in(origin, cap["countries"]):
                    return [self._cap(a["id"], cap, base_rate_pct, dbk)]
            return [Layer(a["id"], a["duty"]["heading"], float(a["duty"]["rate_pct"]), DUTY, dbk)]
        m = self.s232["metals"]
        start = max(_d(m["window"]["start"]), self.scope[hts10]["s232_from"] or _d(m["window"]["start"]))
        if d < start or not self._open(m["window"], d):
            return []
        g = m["groups"][group]
        return [Layer(m["id"], g["heading"], float(g["rate_pct"]), DUTY, m["drawback_eligible"])]

    # ---------- country programs ----------

    def _exemption(self, p: dict, hts10: str, origin: str, s232_goods: bool, usmca_duty_free: bool) -> Layer | None:
        for e in p.get("exemptions") or []:
            if not self._in(origin, e.get("countries")):
                continue
            hit = ((e["when"] == "annex_list" and self.scope.get(hts10, {}).get(e["scope_column"], False))
                   or (e["when"] == "s232_goods" and s232_goods and p["id"] in self.s232["exempts"])
                   or (e["when"] == "usmca_duty_free" and usmca_duty_free and origin in USMCA))
            if hit:
                return Layer(p["id"], e["heading"], 0.0, EXEMPTION, p["drawback_eligible"], e["when"])
        return None

    def _country_program(self, pid: str, hts10: str, origin: str, d: date, base_rate_pct: float,
                         s232_goods: bool, usmca_duty_free: bool, ignore_window: bool = False) -> list[Layer]:
        p = self.programs[pid]
        if not ignore_window and not self._open(p["window"], d):
            return []
        dbk = p["drawback_eligible"]
        duty: Layer | None = None
        if "duty" in p and self._in(origin, p["duty"]["countries"]):
            duty = Layer(pid, p["duty"]["heading"], float(p["duty"]["rate_pct"]), DUTY, dbk)
        for tier in (p.get("tiers") or {}).values():
            if origin in tier["headings"]:
                duty = Layer(pid, tier["headings"][origin], float(tier["rate_pct"]), DUTY, dbk)
        for cap in p.get("all_in_caps") or []:
            if self._in(origin, cap["countries"]):
                duty = self._cap(pid, cap, base_rate_pct, dbk)
        if duty is None:
            return []  # the origin is outside the program
        ex = self._exemption(p, hts10, origin, s232_goods, usmca_duty_free)
        return [ex or duty]

    def program_layer(self, pid: str, hts10: str, origin: str, d: date, base_rate_pct: float,
                      usmca_duty_free: bool = False, s232_goods: bool = False,
                      ignore_window: bool = False) -> Layer | None:
        """What one country program would file under stated assumptions. The generator uses it to plant wrong
        filings (a forced-labor duty on Section 232 goods, a Section 122 row outside its window)."""
        out = self._country_program(pid, hts10, origin, d, base_rate_pct, s232_goods, usmca_duty_free, ignore_window)
        return out[0] if out else None

    def cap_for(self, pid: str, origin: str) -> dict | None:
        """The all-in cap entry of a program for this origin, if it has one."""
        for cap in self.programs[pid].get("all_in_caps") or []:
            if self._in(origin, cap["countries"]):
                return cap
        return None

    def _china_301(self, hts10: str, origin: str) -> list[Layer]:
        p = self.programs["SECTION_301_CN"]
        if origin not in p["countries"]:
            return []
        by = p["duty_by_chapter"]
        d = by.get(hts10[:2], by["default"])
        return [] if d is None else [Layer(p["id"], d["heading"], float(d["rate_pct"]), DUTY, p["drawback_eligible"])]

    # ---------- the one function ----------

    def layers_for(self, hts10: str, origin: str, entry_date: date, base_rate_pct: float,
                   usmca_claimed: bool = False, usmca_duty_free: bool | None = None) -> list[Layer]:
        """Chapter 99 rows for one line, in reporting order.

        base_rate_pct     the column 1 general rate of the product (what the caps are measured against)
        usmca_claimed     the line claims USMCA (SPI "S"); switches off the auto parts tariff and IEEPA fentanyl
        usmca_duty_free   the line was entered free of duty under USMCA; switches off Section 122 and the
                          forced-labor duty for Canada and Mexico. Defaults to usmca_claimed.
        """
        if usmca_duty_free is None:
            usmca_duty_free = usmca_claimed
        d = entry_date
        s232 = self.section_232(hts10, origin, d, base_rate_pct, usmca_claimed)
        s232_goods = bool(s232)
        out = list(s232) + self._china_301(hts10, origin)
        for pid in ("SECTION_301_BR", "SECTION_301_FL", "SECTION_122"):
            out += self._country_program(pid, hts10, origin, d, base_rate_pct, s232_goods, usmca_duty_free)
        if self._open(self.programs["IEEPA"]["window"], d):
            out += [Layer("IEEPA", x.heading, float(x.rate_pct), DUTY, False, x.program)
                    for x in self.ieepa.lines_for(origin, d, usmca_claimed=usmca_claimed, base_rate_pct=base_rate_pct)]
        return sorted(out, key=lambda x: self.order[x.program])  # stable: keeps the order inside a program

    def additional_rate_pct(self, *args, **kwargs) -> float:
        """Sum of the additional ad valorem rates on a line (used by the scenario model)."""
        return sum(x.rate_pct for x in self.layers_for(*args, **kwargs))
