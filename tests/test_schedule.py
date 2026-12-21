"""The IEEPA schedule resolves to the right Chapter 99 lines (rates and dates from the researched table)."""
from datetime import date

import pytest

from refdata.hts import parse_rate, usmca_free
from synth.schedule import Schedule


@pytest.fixture(scope="module")
def s():
    return Schedule()


def total(lines):
    return sum(x.rate_pct for x in lines)


def test_china_stacks_fentanyl_and_reciprocal(s):
    lines = s.lines_for("CN", date(2025, 4, 15), usmca_claimed=False)
    assert {x.heading for x in lines} == {"9903.01.24", "9903.01.63"}
    assert total(lines) == 145
    assert total(s.lines_for("CN", date(2025, 12, 1), usmca_claimed=False)) == 20


def test_usmca_claim_exempts_fentanyl_after_march_7(s):
    assert s.lines_for("MX", date(2025, 6, 2), usmca_claimed=True) == []
    assert total(s.lines_for("MX", date(2025, 3, 5), usmca_claimed=True)) == 25
    assert total(s.lines_for("MX", date(2025, 6, 2), usmca_claimed=False)) == 25
    assert total(s.lines_for("CA", date(2025, 9, 1), usmca_claimed=False)) == 35


def test_country_rate_overrides_baseline(s):
    assert total(s.lines_for("VN", date(2025, 6, 2), False)) == 10
    assert total(s.lines_for("VN", date(2025, 9, 2), False)) == 20
    assert total(s.lines_for("IN", date(2025, 9, 2), False)) == 50
    assert total(s.lines_for("BR", date(2025, 9, 2), False)) == 50


def test_topup_structure(s):
    low = s.lines_for("DE", date(2025, 9, 2), False, base_rate_pct=2.5)
    assert [(x.heading, x.rate_pct) for x in low] == [("9903.02.20", 12.5)]
    high = s.lines_for("DE", date(2025, 9, 2), False, base_rate_pct=20.0)
    assert [(x.heading, x.rate_pct) for x in high] == [("9903.02.19", 0.0)]


def test_window_edges(s):
    assert s.lines_for("CN", date(2025, 2, 3), False) == []
    assert s.lines_for("CN", date(2026, 2, 23), False) != []
    assert s.lines_for("CN", date(2026, 2, 24), False) == []


def test_rate_parser():
    assert parse_rate("2.5% ") == (2.5, "ad_valorem")
    assert parse_rate("Free") == (0.0, "free")
    assert parse_rate("37.5¢/kg + 2%")[1] == "specific_or_compound"
    assert usmca_free("Free (A*,AU,B,S,SG)") and not usmca_free("Free (A,AU)")


def test_hts_flatten_uses_rate_on_10_digit_rows():
    from refdata.hts import flatten
    rows = [
        {"htsno": "4202", "indent": "0", "description": "Trunks", "general": ""},
        {"htsno": "", "indent": "1", "description": "Handbags:", "general": ""},
        {"htsno": "4202.21", "indent": "2", "description": "With outer surface of leather:", "general": ""},
        {"htsno": "4202.21.30.00", "indent": "3", "description": "Valued not over $20 each", "general": "10%",
         "special": "Free (AU,S)"},
        {"htsno": "4202.21.60.00", "indent": "3", "description": "Valued over $20 each", "general": "9%",
         "special": "Free (AU)"},
        {"htsno": "4202.22", "indent": "2", "description": "With outer surface of textile", "general": ""},
        {"htsno": "4202.22.15", "indent": "3", "description": "Of vegetable fibers", "general": "17.6%",
         "special": "Free (S)"},
        {"htsno": "4202.22.15.00", "indent": "4", "description": "Other", "general": ""},
        {"htsno": "4203", "indent": "0", "description": "Next heading", "general": ""},
    ]
    d = flatten(rows, "4202").set_index("hts10")
    assert d.loc["4202213000", "general_rate_pct"] == 10.0 and d.loc["4202213000", "usmca_free"]
    assert d.loc["4202216000", "general_rate_pct"] == 9.0 and not d.loc["4202216000", "usmca_free"]
    assert d.loc["4202221500", "general_rate_pct"] == 17.6
    assert "Handbags:" in d.loc["4202216000", "description"]
    assert len(d) == 3
