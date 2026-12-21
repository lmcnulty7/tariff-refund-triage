"""The duty stack engine reproduces the hand-worked examples in docs/domain/10_tariff_stack_2026.md.

Every case is a $10,000 line. `rows` maps each Chapter 99 heading the engine returns to the additional duty on
it, so an expected dict states both which headings are filed and what each costs. Base (column 1) rates are
the ones in data/reference/hts_reference.csv for these codes.
"""
from datetime import date, timedelta

import pandas as pd
import pytest

from common.paths import REFERENCE
from common.tariff_stack import CAPPED_DUTY, EXEMPTION, ZERO_AT_CAP, Stack, load_stack

STACK = Stack()
VALUE = 10_000
COFFEE_MAKER, LAMP, LAPTOP, BOLT = "8516710060", "9405216010", "8471300100", "7318158069"
SWEATER, MUG, FOOTWEAR, TOY = "6110202069", "6912004400", "6404193760", "9503000090"
BRAKE_PART, CAMSHAFT, SHELVING = "8708305090", "8483101010", "9403200075"
BASE = {COFFEE_MAKER: 3.7, LAMP: 6.0, LAPTOP: 0.0, BOLT: 8.5, SWEATER: 16.5, MUG: 10.0, FOOTWEAR: 12.5, TOY: 0.0,
        BRAKE_PART: 2.5, CAMSHAFT: 2.5, SHELVING: 0.0}
MARCH, MAY, AUGUST = date(2026, 3, 10), date(2026, 5, 1), date(2026, 8, 15)


def rows(hts, origin, d, usmca=False):
    layers = STACK.layers_for(hts, origin, d, BASE[hts], usmca_claimed=usmca)
    return {x.heading: round(VALUE * x.rate_pct / 100, 2) for x in layers}


def test_base_rates_match_the_hts_reference():
    ref = pd.read_csv(REFERENCE / "hts_reference.csv", dtype=str).set_index("hts10").general_rate_pct.astype(float)
    assert {c: ref[c] for c in BASE} == BASE


# ---------- Section 122 ----------

def test_01_section_122_on_a_china_line():
    # base $370 (not a Chapter 99 row); China 301 25% $2,500; Section 122 10% $1,000; additional $3,500
    assert rows(COFFEE_MAKER, "CN", MARCH) == {"9903.88.01": 2500.0, "9903.03.01": 1000.0}


def test_02_to_04_window_edges():
    last_ieepa_day = rows(COFFEE_MAKER, "CN", date(2026, 2, 23))
    assert "9903.03.01" not in last_ieepa_day and any(h.startswith(("9903.01", "9903.02")) for h in last_ieepa_day)
    for d in (date(2026, 2, 24), date(2026, 7, 23)):           # first and last day of the surcharge
        r = rows(COFFEE_MAKER, "CN", d)
        assert r == {"9903.88.01": 2500.0, "9903.03.01": 1000.0}
    # 2026-07-24: Section 122 has ended and the forced-labor duty starts (China 12.5% = $1,250)
    assert rows(COFFEE_MAKER, "CN", date(2026, 7, 24)) == {"9903.88.01": 2500.0, "9903.05.31": 1250.0}


def test_05_06_mexico_with_and_without_the_usmca_claim():
    assert rows(LAMP, "MX", MARCH, usmca=True) == {"9903.03.08": 0.0}     # entered free under USMCA: exempt
    assert rows(LAMP, "MX", MARCH) == {"9903.03.01": 1000.0}              # no claim: the surcharge applies
    assert rows(LAMP, "CA", MARCH, usmca=True) == {"9903.03.07": 0.0}


def test_07_annex_product_is_exempt():
    assert rows(LAPTOP, "VN", MAY) == {"9903.03.03": 0.0}


def test_08_section_232_metals_switch_section_122_off():
    # steel bolt: 50% of $10,000 = $5,000 under 9903.82.02; 9903.03.06 instead of the surcharge
    assert rows(BOLT, "DE", MAY) == {"9903.82.02": 5000.0, "9903.03.06": 0.0}


# ---------- Section 301, forced labor ----------

def test_09_10_flat_tiers():
    assert rows(SWEATER, "VN", AUGUST) == {"9903.05.84": 1250.0}          # 12.5%
    assert rows(MUG, "IN", AUGUST) == {"9903.05.44": 1000.0}              # 10%


def test_11_to_13_eu_cap_of_10_percent():
    assert rows(LAMP, "DE", AUGUST) == {"9903.05.39": 400.0}              # 10% less base 6% = 4%
    assert rows(SWEATER, "DE", AUGUST) == {"9903.05.38": 0.0}             # base 16.5% is above the cap
    assert rows(MUG, "DE", AUGUST) == {"9903.05.38": 0.0}                 # base exactly 10%: at the cap, nothing due
    assert rows(LAMP, "FR", AUGUST) == rows(LAMP, "DE", AUGUST)           # any EU member state


def test_14_15_japan_and_korea_cap_of_12_5_percent():
    assert rows(LAMP, "JP", AUGUST) == {"9903.05.49": 650.0}              # 12.5% less 6% = 6.5%
    assert rows(FOOTWEAR, "KR", AUGUST) == {"9903.05.70": 0.0}            # base exactly 12.5%
    assert rows(COFFEE_MAKER, "KR", AUGUST) == {"9903.05.71": 880.0}      # 12.5% less 3.7% = 8.8%
    assert rows(LAMP, "CH", AUGUST) == {"9903.05.74": 650.0}


def test_16_taiwan_cap_on_a_duty_free_product():
    assert rows(TOY, "TW", AUGUST) == {"9903.05.76": 1000.0}              # 10% less 0%
    assert rows(FOOTWEAR, "TW", AUGUST) == {"9903.05.75": 0.0}


def test_17_18_brazil_pays_both_section_301_duties():
    assert rows(MUG, "BR", AUGUST) == {"9903.05.01": 2500.0, "9903.05.27": 1250.0}
    # 2026-07-22 and 23: Brazil 301 has started, Section 122 has two days left, forced labor has not started
    assert rows(MUG, "BR", date(2026, 7, 22)) == {"9903.05.01": 2500.0, "9903.03.01": 1000.0}
    assert rows(MUG, "BR", date(2026, 7, 21)) == {"9903.03.01": 1000.0}


def test_19_20_mexico_forced_labor_and_usmca():
    assert rows(LAMP, "MX", AUGUST, usmca=True) == {"9903.05.94": 0.0}
    assert rows(LAMP, "MX", AUGUST) == {"9903.05.55": 1000.0}             # the missed claim costs 10%
    assert rows(LAMP, "CA", AUGUST, usmca=True) == {"9903.05.93": 0.0}


def test_21_annex_product_is_exempt_from_forced_labor_and_brazil():
    assert rows(LAPTOP, "VN", AUGUST) == {"9903.05.86": 0.0}
    assert rows(LAPTOP, "BR", AUGUST) == {"9903.05.03": 0.0, "9903.05.86": 0.0}


def test_32_economy_outside_the_sixty():
    assert rows(MUG, "KE", AUGUST) == {}


# ---------- Section 232 ----------

def test_22_auto_part_from_china():
    # China 301 25% $2,500; auto parts 25% $2,500; 9903.05.90 instead of the forced-labor duty
    assert rows(BRAKE_PART, "CN", AUGUST) == {"9903.88.03": 2500.0, "9903.05.90": 0.0, "9903.94.05": 2500.0}


def test_23_24_auto_part_caps_for_japan_and_the_eu():
    assert rows(BRAKE_PART, "JP", AUGUST) == {"9903.05.90": 0.0, "9903.94.43": 1250.0}    # 15% less 2.5%
    assert rows(BRAKE_PART, "DE", MARCH) == {"9903.03.06": 0.0, "9903.94.53": 1250.0}
    assert rows(BRAKE_PART, "KR", AUGUST) == {"9903.05.90": 0.0, "9903.94.63": 1250.0}


def test_25_26_auto_part_from_mexico():
    assert rows(BRAKE_PART, "MX", AUGUST, usmca=True) == {"9903.05.90": 0.0, "9903.94.06": 0.0}
    assert rows(BRAKE_PART, "MX", AUGUST) == {"9903.05.90": 0.0, "9903.94.05": 2500.0}    # the missed claim costs 25%


def test_27_28_metals():
    assert rows(BOLT, "IN", AUGUST) == {"9903.05.90": 0.0, "9903.82.02": 5000.0}
    assert rows(CAMSHAFT, "CN", AUGUST) == {"9903.88.01": 2500.0, "9903.05.90": 0.0, "9903.82.09": 2500.0}


def test_29_30_product_added_to_the_metals_list_in_june():
    assert rows(SHELVING, "CN", date(2026, 5, 15)) == {"9903.88.03": 2500.0, "9903.03.01": 1000.0}
    assert rows(SHELVING, "CN", date(2026, 6, 15)) == {"9903.88.03": 2500.0, "9903.03.06": 0.0, "9903.82.09": 2500.0}


def test_31_metals_before_the_april_proclamation_are_not_modeled():
    assert rows(BOLT, "DE", MARCH) == {"9903.03.01": 1000.0}              # stated simplification (D077)
    assert rows(BOLT, "DE", date(2026, 4, 5)) == {"9903.03.01": 1000.0}
    assert "9903.82.02" in rows(BOLT, "DE", date(2026, 4, 6))


def test_nothing_new_before_2026_02_24():
    """Round 1 entries are untouched: before the stack starts, only China 301 and IEEPA rows come back."""
    for hts in BASE:
        for origin in ("CN", "MX", "DE", "JP", "VN", "BR"):
            for d in (date(2024, 6, 1), date(2025, 9, 1), date(2026, 2, 23)):
                layers = STACK.layers_for(hts, origin, d, BASE[hts])
                assert {x.program for x in layers} <= {"SECTION_301_CN", "IEEPA"}, (hts, origin, d)


# ---------- properties over every product in the reference, every origin and many dates ----------

ORIGINS = ["CN", "VN", "TW", "KR", "JP", "MX", "CA", "DE", "IN", "BR", "GB", "CH", "KE"]
DATES = [date(2026, 2, 24) + timedelta(days=17 * i) for i in range(18)]   # 2026-02-24 to 2026-12-10


@pytest.fixture(scope="module")
def grid():
    ref = pd.read_csv(REFERENCE / "hts_reference.csv", dtype=str)
    ref = ref[ref.rate_kind.isin(["ad_valorem", "free"])].drop_duplicates("hts8")
    out = []
    for r in ref.itertuples():
        for origin in ORIGINS:
            for d in DATES:
                for usmca in ((False, True) if origin in ("MX", "CA") else (False,)):
                    base = float(r.general_rate_pct)
                    out.append((r.hts10, origin, d, base, usmca, STACK.layers_for(r.hts10, origin, d, base, usmca)))
    return out


def test_properties(grid):
    cfg = load_stack()
    order = {p: i for i, p in enumerate(cfg["reporting_order"])}
    s122 = cfg["programs"][2]["window"]
    assert cfg["programs"][2]["id"] == "SECTION_122"
    for hts, origin, d, base, usmca, layers in grid:
        key = (hts, origin, d, usmca)
        progs = [x.program for x in layers]
        assert progs == sorted(progs, key=order.get), key                      # reporting order
        assert len({x.heading for x in layers}) == len(layers), key            # no heading twice
        duty = {x.program for x in layers if x.is_duty}
        s232 = duty & {"SECTION_232_AUTO_PARTS", "SECTION_232_METALS"}
        # a Section 232 duty never sits with Section 122 or either 2026 Section 301 duty
        assert not (s232 and duty & {"SECTION_122", "SECTION_301_FL", "SECTION_301_BR"}), key
        assert len(s232) <= 1, key                                             # auto parts exclude metals
        if "SECTION_122" in progs:
            assert s122["start"] <= d.isoformat() <= s122["end"], key
        if "SECTION_301_FL" in progs:
            assert d >= date(2026, 7, 24), key
        assert "IEEPA" not in progs, key                                       # IEEPA ended the day before
        for x in layers:
            if x.kind in (EXEMPTION, ZERO_AT_CAP):
                assert x.rate_pct == 0, key
            if x.kind == CAPPED_DUTY:                                          # base plus top-up equals the cap exactly
                cap = 15 if x.program == "SECTION_232_AUTO_PARTS" else (10 if origin in ("DE", "TW") else 12.5)
                assert abs(base + x.rate_pct - cap) < 1e-9 and x.rate_pct > 0, key
        if usmca:                                                              # USMCA-claimed goods pay none of the new duties
            assert not duty - {"SECTION_232_METALS"}, key
