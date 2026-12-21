"""Correction router: PSC window edges, the decision table, duty impact, and reconciliation of the outputs."""
from datetime import date, timedelta
from types import SimpleNamespace

import pandas as pd
import pytest

from analytics.corrections import Pricer, duty_impact, entry_state, load_rules, psc_last_day, route
from common.paths import OUTPUTS, REFERENCE
from common.tariff_stack import Stack

RULES = load_rules()
AS_OF = date(2026, 12, 20)


def entry(entry_date, scheduled, liquidated=None, extended=False):
    return SimpleNamespace(entry_date=entry_date, scheduled_liquidation_date=scheduled, liquidation_date=liquidated,
                           extension_flag=extended)


# ---------- the PSC window ----------

def test_psc_last_day_is_the_earlier_of_the_two_limits():
    e = date(2026, 3, 2)
    # scheduled liquidation 320 days after entry: less 15 is day 305, so the 300-day limit binds
    assert psc_last_day(e, e + timedelta(320), False, RULES) == e + timedelta(300)
    # scheduled liquidation 310 days after entry: less 15 is day 295, so the liquidation limit binds
    assert psc_last_day(e, e + timedelta(310), False, RULES) == e + timedelta(295)
    # exactly equal: day 315 less 15 is day 300
    assert psc_last_day(e, e + timedelta(315), False, RULES) == e + timedelta(300)


def test_extension_lifts_the_300_day_limit_only():
    e = date(2026, 1, 5)
    sched = e + timedelta(314 + 365)                      # liquidation extended by a year
    assert psc_last_day(e, sched, True, RULES) == sched - timedelta(15)
    assert psc_last_day(e, sched, False, RULES) == e + timedelta(300)


def test_last_day_itself_is_inside_the_window_and_the_next_day_is_not():
    e = date(2026, 3, 2)
    x = entry(e, e + timedelta(320))
    last = e + timedelta(300)
    assert entry_state(x, last, RULES) == "IN_PSC_WINDOW"
    assert entry_state(x, last + timedelta(1), RULES) == "PAST_PSC_WINDOW"


def test_protest_period_edges():
    liq = date(2026, 6, 26)
    x = entry(date(2025, 8, 15), liq, liquidated=liq)
    assert entry_state(x, liq + timedelta(180), RULES) == "LIQUIDATED_PROTESTABLE"
    assert entry_state(x, liq + timedelta(181), RULES) == "LIQUIDATED_FINAL"
    tool, deadline, _ = route("revenue", 500.0, x, liq + timedelta(180), RULES)
    assert tool == "PROTEST" and deadline == liq + timedelta(180)


# ---------- the decision table, cell by cell ----------

IN_WINDOW = entry(date(2026, 9, 1), date(2027, 7, 16))                                     # day 110 on the analysis date
PAST_WINDOW = entry(date(2026, 2, 2), date(2026, 12, 25))                                  # last PSC day was 2026-11-29
LIQ_60 = entry(date(2025, 12, 5), date(2026, 10, 21), liquidated=date(2026, 10, 21))       # liquidated 60 days ago
LIQ_150 = entry(date(2025, 9, 5), date(2026, 7, 23), liquidated=date(2026, 7, 23))         # 150 days ago
LIQ_300 = entry(date(2025, 4, 10), date(2026, 2, 23), liquidated=date(2026, 2, 23))        # 300 days ago

TABLE = [
    # error class, impact, entry, tool expected
    ("revenue", 800.0, IN_WINDOW, "PSC"), ("revenue", 800.0, PAST_WINDOW, "EXTENSION_THEN_PSC"),
    ("revenue", 800.0, LIQ_60, "PROTEST"), ("revenue", 800.0, LIQ_150, "PROTEST"), ("revenue", 800.0, LIQ_300, "CLOSED"),
    ("revenue", -800.0, IN_WINDOW, "PSC"), ("revenue", -800.0, PAST_WINDOW, "PRIOR_DISCLOSURE"),
    ("revenue", -800.0, LIQ_60, "PRIOR_DISCLOSURE"), ("revenue", -800.0, LIQ_150, "PRIOR_DISCLOSURE"),
    ("revenue", -800.0, LIQ_300, "PRIOR_DISCLOSURE"),
    ("non_revenue", 0.0, IN_WINDOW, "PSC"), ("non_revenue", 0.0, PAST_WINDOW, "FIX_AT_SOURCE"),
    ("non_revenue", 0.0, LIQ_60, "FIX_AT_SOURCE"), ("non_revenue", 0.0, LIQ_300, "FIX_AT_SOURCE"),
    ("revenue", 0.0, IN_WINDOW, "PSC"),                   # a revenue field with no duty effect still gets corrected
]


@pytest.mark.parametrize("error_class,impact,e,expected", TABLE)
def test_decision_table(error_class, impact, e, expected):
    assert route(error_class, impact, e, AS_OF, RULES)[0] == expected


def test_deadlines_per_tool():
    assert route("revenue", 800.0, IN_WINDOW, AS_OF, RULES)[1] == date(2026, 9, 1) + timedelta(300)
    assert route("revenue", 800.0, PAST_WINDOW, AS_OF, RULES)[1] == date(2026, 12, 24)      # day before liquidation
    assert route("revenue", 800.0, LIQ_150, AS_OF, RULES)[1] == date(2026, 7, 23) + timedelta(180)
    assert route("revenue", -800.0, LIQ_300, AS_OF, RULES)[1] is None                       # prior disclosure: no date
    _, _, note = route("revenue", -800.0, LIQ_60, AS_OF, RULES)
    assert "90 days" in note and route("revenue", -800.0, LIQ_150, AS_OF, RULES)[2] == ""


def test_missed_usmca_claim_is_a_1520d_claim_never_a_psc():
    # the state of the entry does not matter, only the year since importation: unliquidated inside the PSC
    # window, unliquidated past it, and liquidated 23 days ago all get the same tool
    liquidated = entry(date(2026, 1, 15), date(2026, 11, 27), liquidated=date(2026, 11, 27))
    for e in (IN_WINDOW, PAST_WINDOW, liquidated):
        assert route("preference", 300.0, e, AS_OF, RULES)[0] == "CLAIM_1520D"
    assert route("preference", 300.0, liquidated, AS_OF, RULES)[1] == date(2027, 1, 15)
    assert route("preference", 300.0, LIQ_150, AS_OF, RULES)[0] == "CLOSED"                  # imported 2025-09-05
    imported = date(2025, 12, 20)
    x = entry(imported, date(2026, 11, 6), liquidated=date(2026, 11, 6))
    tool, deadline, _ = route("preference", 300.0, x, AS_OF, RULES)                          # day 365: still open
    assert tool == "CLAIM_1520D" and deadline == AS_OF
    assert route("preference", 300.0, x, AS_OF + timedelta(1), RULES)[0] == "CLOSED"         # day 366


# ---------- duty impact: one field changed at a time ----------

@pytest.fixture(scope="module")
def pricer():
    hts = pd.read_csv(REFERENCE / "hts_reference.csv", dtype=str)
    hts["usmca_free"] = hts.usmca_free.eq("True")
    return Pricer(Stack(), hts)


def line(**kw):
    base = {"hts10": "9405216010", "country_of_origin": "VN", "entry_date": date(2026, 8, 15), "spi_code": None,
            "entered_value": 10_000, "total_duty": 0.0, "ieepa_duty": 0.0, "base_duty": 600.0, "line_number": 1}
    base.update(kw)
    return SimpleNamespace(**base)


def part(**kw):
    base = {"expected_hts10": "9405216010", "origin_country": "VN", "supplier_mid": "VNABCDEF123HAN"}
    base.update(kw)
    return SimpleNamespace(**base)


def test_wrong_origin(pricer):
    # a lamp (base 6%) declared as Vietnam (forced labor 12.5%) that is really from India (10%): 2.5 points overpaid
    imp, filed, fixed = duty_impact("V03_ORIGIN_MISMATCH", line(), part(origin_country="IN"), None, 0, pricer)
    assert (imp, filed, fixed) == (250.0, "VN", "IN")
    # declared as India, really China (Section 301 25% on Chapter 94 plus forced labor 12.5%): 27.5 points underpaid
    imp, _, _ = duty_impact("V03_ORIGIN_MISMATCH", line(country_of_origin="IN"), part(origin_country="CN"), None, 0, pricer)
    assert imp == -2750.0


def test_wrong_hts(pricer):
    # filed as a lamp (base 6%) but the part master says a mug (base 10%), Vietnam: 4 points underpaid
    imp, filed, fixed = duty_impact("V01_MULTI_HTS_PART", line(), part(expected_hts10="6912004400"), None, 0, pricer)
    assert (imp, filed, fixed) == (-400.0, "9405216010", "6912004400")


def test_duplicate_and_value(pricer):
    dup = line(total_duty=4_350.0, ieepa_duty=2_500.0)                    # IEEPA stays with the refund triage
    assert duty_impact("V04_DUPLICATE_LINE", dup, part(), None, 0, pricer)[0] == 1850.0
    # entered at $10,000 against an invoice of $12,000, Vietnam lamp at 6% + 12.5%: 18.5% of $2,000 underpaid
    assert duty_impact("V05_VALUE_MISMATCH", line(), part(), 12_000.0, 0, pricer)[0] == -370.0
    assert duty_impact("V05_VALUE_MISMATCH", line(entered_value=12_000), part(), 10_000.0, 0, pricer)[0] == 370.0


def test_stack_checks_and_preference(pricer):
    for check in ("V11_S232_S301FL_STACKED", "V12_S122_OUT_OF_WINDOW", "V13_S301FL_CAP_IGNORED"):
        assert duty_impact(check, line(), part(), None, 1250.0, pricer)[0] == 1250.0       # paid, not owed
    assert duty_impact("V14_S301FL_MISSING", line(), part(), None, 1250.0, pricer)[0] == -1250.0   # owed, not paid
    assert duty_impact("V08_USMCA_NO_SPI", line(base_duty=600.0), part(), None, 0, pricer)[0] == 600.0
    assert duty_impact("V02_MISSING_MID", line(), part(), None, 0, pricer)[0] == 0.0


# ---------- the outputs ----------

def test_every_routable_exception_appears_once(con):
    c = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    checks = tuple(RULES["checks"])
    n = con.execute(f"SELECT COUNT(*) FROM marts.dq_exceptions WHERE check_id IN {checks}").fetchone()[0]
    assert len(c) == n and not c.duplicated(["entry_number", "line_number", "check_id"]).any()
    assert set(c.tool) <= set(RULES["tools"])
    assert not c.check_id.isin(["V06_CH99_MISSING", "V07_CH99_OUT_OF_WINDOW", "V09_HEADER_LINE_RECON"]).any()


def test_action_list_order_and_dates():
    a = pd.read_csv(OUTPUTS / "correction_action_list.csv", parse_dates=["entry_date", "scheduled_liquidation_date",
                                                                         "deadline_date", "liquidation_date"])
    assert (a["rank"].diff().dropna() == 1).all() and "CLOSED" not in set(a.tool)
    assert a.deadline_bucket.is_monotonic_increasing                       # deadline first
    for _, g in a.groupby("deadline_bucket"):
        assert g.duty_impact.abs().is_monotonic_decreasing                  # then dollars
    psc = a[a.tool == "PSC"]
    assert len(psc) and psc.liquidation_date.isna().all() and (psc.days_remaining >= 0).all()
    plain = psc[psc.liquidation_status == "UNLIQUIDATED"]                   # not extended: both limits apply
    earlier = pd.concat([plain.entry_date + pd.Timedelta(days=300),
                         plain.scheduled_liquidation_date - pd.Timedelta(days=15)], axis=1).min(axis=1)
    assert (plain.deadline_date == earlier).all()
    protest = a[a.tool == "PROTEST"]
    assert (protest.deadline_date == protest.liquidation_date + pd.Timedelta(days=180)).all()
    assert (a[a.tool == "CLAIM_1520D"].issue == "USMCA claim not made").all()
    assert a[a.issue == "USMCA claim not made"].tool.eq("CLAIM_1520D").all()   # never a PSC


def test_no_ieepa_dollar_in_the_corrections():
    """Duplicate lines are priced without their IEEPA duty; IEEPA checks are not candidates at all."""
    c = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    assert not c.issue.str.contains("IEEPA").any()


def test_summary_and_psc_sheet_reconcile():
    c = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    s = pd.read_csv(OUTPUTS / "corrections_summary.csv")
    assert s.lines.sum() == len(c) and abs(s.duty_impact.sum() - c.duty_impact.sum()) < 0.01
    p = pd.read_csv(OUTPUTS / "psc_requests_by_broker.csv")
    a = pd.read_csv(OUTPUTS / "correction_action_list.csv")
    assert len(p) == (c.tool == "PSC").sum() or len(p) == (a.tool == "PSC").sum()
    assert p.broker_name.nunique() == 6 and p.deadline_date.notna().all()
