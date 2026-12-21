"""Generator: deterministic, shaped like ACE data, defects traceable to the ground truth log."""
import pandas as pd
import pytest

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
    ch = t[t.hts_number.str.startswith("99030")].merge(h[["entry_number", "entry_date"]], on="entry_number")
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
