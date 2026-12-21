"""Generator: deterministic, shaped like ACE data, defects traceable to the ground truth log."""
import json

import pandas as pd
import pytest

from common.paths import REFERENCE, SYNTH
from common.tariff_stack import Stack
from synth import fingerprint
from synth.generate import generate
from synth.names import entry_number, luhn_digit, mid


@pytest.fixture(scope="module")
def small():
    return generate(target_lines=3000)


def test_deterministic(small):
    again = generate(target_lines=3000)
    for k in small:
        pd.testing.assert_frame_equal(small[k], again[k])


def test_keys_and_shapes(small):
    h, ln, t = small["entry_header"], small["entry_line"], small["entry_tariff"]
    assert h.entry_number.is_unique
    assert not ln.duplicated(["entry_number", "line_number"]).any()
    assert set(ln.entry_number) == set(h.entry_number)
    assert set(zip(t.entry_number, t.line_number, strict=True)) == set(zip(ln.entry_number, ln.line_number,
                                                                         strict=True))
    assert h.entry_type.isin(["01", "11"]).all()
    assert h.liquidation_status.isin(["UNLIQUIDATED", "LIQUIDATED", "EXTENDED"]).all()
    assert (h.liquidation_date.isna() == h.liquidation_status.ne("LIQUIDATED")).all()


def test_spi_only_on_usmca_origins(small):
    ln = small["entry_line"]
    assert ln.loc[ln.spi_code.eq("S"), "country_of_origin"].isin(["CA", "MX"]).all()


def test_ieepa_lines_inside_window_unless_logged(small):
    t, h, dl = small["entry_tariff"], small["entry_header"], small["defect_log"]
    # IEEPA headings are 9903.01 and 9903.02; 9903.03 (Section 122) and 9903.05 (Section 301) are other programs
    ch = t[t.hts_number.str.startswith(("990301", "990302"))].merge(h[["entry_number", "entry_date"]], on="entry_number")
    outside = ch[(ch.entry_date < pd.Timestamp("2025-02-04").date()) | (ch.entry_date > pd.Timestamp("2026-02-23").date())]
    logged = dl[dl.defect_type.isin(["CH99_OUT_OF_WINDOW", "DUPLICATE_LINE"])]
    keys = set(zip(logged.entry_number, logged.line_number, strict=True))
    assert all((e, n) in keys for e, n in zip(outside.entry_number, outside.line_number, strict=True))


def test_defect_log_points_at_real_rows(small):
    dl, ln, pm = small["defect_log"], small["entry_line"], small["part_master"]
    line_level = dl[dl.entry_number.notna()]
    keys = set(zip(ln.entry_number, ln.line_number, strict=True))
    assert all(k in keys for k in zip(line_level.entry_number, line_level.line_number, strict=True))
    assert set(dl.loc[dl.defect_type.eq("NEAR_DUP_PART"), "part_number"]) <= set(pm.part_number)


def test_ids():
    assert luhn_digit("7992739871") == 3
    assert entry_number("NB7", 1234567).startswith("NB7-1234567-")
    assert mid("CN", "Talvor Precision Co., Ltd.", "1234 Harbor Road", "Ningbo") == "CNTALPRE1234NIN"


STACK_DEFECTS = ["S301FL_MISSING", "S301FL_CAP_IGNORED", "S232_S301FL_STACKED", "S122_OUT_OF_WINDOW"]
TARIFF_DEFECTS = ["CH99_MISSING", "CH99_OUT_OF_WINDOW", *STACK_DEFECTS]


def test_filed_chapter_99_rows_equal_the_engine(small):
    """Every line without a planted tariff defect carries exactly the rows the duty stack engine returns."""
    ln, t, h, dl = small["entry_line"], small["entry_tariff"], small["entry_header"], small["defect_log"]
    ref = pd.read_csv(REFERENCE / "hts_reference.csv", dtype=str).set_index("hts10")
    stack = Stack()
    bad = dl[dl.defect_type.isin(TARIFF_DEFECTS)]
    skip = set(zip(bad.entry_number, bad.line_number, strict=True))
    dup = dl[dl.defect_type.eq("DUPLICATE_LINE")]   # a duplicate copies its source line, defects included
    skip |= {(e, int(n)) for e, n, src in zip(dup.entry_number, dup.line_number, dup.expected_value, strict=True)
             if (e, int(src)) in skip}
    filed = {k: sorted(zip(g.hts_number, g.rate_pct.round(4), strict=True))
             for k, g in t[t.hts_number.str.startswith("99")].groupby(["entry_number", "line_number"])}
    dates = h.set_index("entry_number").entry_date
    checked = with_new_program = 0
    for r in ln.itertuples():
        key = (r.entry_number, r.line_number)
        if key in skip:
            continue
        general = float(ref.at[r.hts10, "general_rate_pct"])
        usmca = r.spi_code == "S"
        layers = stack.layers_for(r.hts10, r.country_of_origin, dates[r.entry_number], general, usmca_claimed=usmca,
                                  usmca_duty_free=usmca and ref.at[r.hts10, "usmca_free"] == "True")
        want = sorted((x.heading.replace(".", ""), round(x.rate_pct, 4)) for x in layers)
        assert filed.get(key, []) == want, (key, r.hts10, r.country_of_origin, dates[r.entry_number])
        checked += 1
        with_new_program += any(x.program not in ("IEEPA", "SECTION_301_CN") for x in layers)
    assert checked > 2500 and with_new_program > 200


def test_stack_defects_are_logged_on_real_lines(small):
    dl, t = small["defect_log"], small["entry_tariff"]
    assert set(STACK_DEFECTS) <= set(dl.defect_type)
    miss = dl[dl.defect_type.eq("S301FL_MISSING")]
    fl = t[t.hts_number.str.startswith("990305") & (t.hts_number.astype(int) >= 99030520)]
    filed = set(zip(fl.entry_number, fl.line_number, strict=True))
    assert not any(k in filed for k in zip(miss.entry_number, miss.line_number, strict=True))


def test_later_segment_does_not_move_round_one():
    """The data on disk (make synth) still matches the fingerprint recorded before round 2 changed the generator."""
    if not (SYNTH / "entry_header.parquet").exists():
        pytest.skip("run make synth first")
    want = json.loads(fingerprint.FIXTURE.read_text())
    got = fingerprint.compute(export_rows=want["export_rows"])
    assert got == want, {k: (got[k], want[k]) for k in want if got[k] != want[k]}
    assert want["ieepa_duty_filed"] == 79209927.04
    eh = pd.read_parquet(SYNTH / "entry_header.parquet")
    assert str(eh.entry_date.max()) == "2026-12-18" and len(eh) > want["entries"]
