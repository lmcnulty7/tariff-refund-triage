"""Drawback workbench: hand-worked amounts, the Canada and Mexico rules, ledger integrity, the bridge, the flags.

The hand-built cases use one line that is easy to check by eye: 100 units entered at $5,000 ($50 a unit) with $500
of eligible duty, so $5.00 of duty a unit and a 10% duty rate."""
import json
from datetime import date

import pandas as pd
import pytest

from analytics import drawback as dbk
from common.paths import OUTPUTS

RULES = dbk.load_rules()
AS_OF = date(2026, 1, 1)


def _lines(rows):
    base = {"importer_id": "IMP-X", "entry_type": "01", "entry_date": "2025-01-10", "quantity": 100,
            "entered_value": 5000.0, "hts10": "8708305090", "part_number": "P1", "base_duty": 500.0,
            "s301_duty": 0.0, "ieepa_duty": 0.0, "s232_duty": 0.0, "line_number": 1}
    return pd.DataFrame([{**base, **r} for r in rows])


def _exports(rows):
    base = {"importer_id": "IMP-X", "export_date": "2025-06-01", "part_number": "P1", "schedule_b": "8708305090",
            "destination_country": "DE", "quantity": 30, "unit_value": 60.0, "lot_entry_number": None,
            "lot_line_number": None}
    df = pd.DataFrame([{**base, **r} for r in rows])
    df["lot_line_number"] = df.lot_line_number.astype("Int64")
    return df


def _run(lines, exports, as_of=AS_OF, other=None, cols=("s301_duty",), **kw):
    imp = dbk.import_lines(lines, RULES, as_of, other or set(), cols)
    return dbk.run(imp, exports, RULES, other or set(), **kw)


# ---------- amounts, worked by hand

def test_per_unit_averaging_limit_not_binding():
    """30 of 100 units exported to Germany at $60: 10% of $60 is $6.00, above the $5.00 paid, so the import side
    decides. 0.99 x 30 x 5.00 = $148.50."""
    m, un = _run(_lines([{"entry_number": "E1"}]), _exports([{"export_id": "X1"}]))
    r = m.iloc[0]
    assert (r.method, r.claim_status, r.entry_number) == (dbk.SUBSTITUTION, dbk.CLAIMABLE, "E1")
    assert r.duty_per_unit == pytest.approx(5.0) and r.exported_article_duty_per_unit == pytest.approx(6.0)
    assert r.limited_by == dbk.LIMIT_IMPORT and r.estimated_drawback == pytest.approx(148.50)
    assert r.held_back_by_limit == pytest.approx(0.0) and un.empty


def test_lesser_of_limit_binds_when_the_export_is_worth_less():
    """20 units exported at $40: 10% of $40 is $4.00, below the $5.00 paid. 0.99 x 20 x 4.00 = $79.20, and
    0.99 x 20 x 1.00 = $19.80 is held back."""
    m, _ = _run(_lines([{"entry_number": "E1"}]), _exports([{"export_id": "X1", "quantity": 20, "unit_value": 40.0}]))
    r = m.iloc[0]
    assert r.limited_by == dbk.LIMIT_EXPORT and r.recoverable_per_unit == pytest.approx(4.0)
    assert r.estimated_drawback == pytest.approx(79.20) and r.held_back_by_limit == pytest.approx(19.80)
    assert r.designated_duty == pytest.approx(100.0)                      # the duty paid on the 20 units


def test_other_subheading_matches_at_ten_digits():
    """7318.15.80 begins with "Other": the 10-digit number must match (1313(j)(5))."""
    lines = _lines([{"entry_number": "E1", "hts10": "7318158069"}, {"entry_number": "E2", "hts10": "7318158085"}])
    x = _exports([{"export_id": "X1", "schedule_b": "7318158069", "quantity": 10}])
    m, _ = _run(lines, x, other={"73181580"})
    assert list(m.entry_number) == ["E1"] and m.match_key.iloc[0] == "7318158069"
    m8, _ = _run(lines, x)                                               # without the rule both lines would match
    assert m8.match_key.iloc[0] == "73181580"


def test_only_eligible_programs_count():
    """Section 301 counts when its column is passed; IEEPA and Section 232 duty never do and are reported."""
    lines = _lines([{"entry_number": "E1", "s301_duty": 1250.0, "ieepa_duty": 1000.0, "s232_duty": 2500.0}])
    m, _ = _run(lines, _exports([{"export_id": "X1", "quantity": 10, "unit_value": 1000.0}]))
    r = m.iloc[0]
    assert r.duty_per_unit == pytest.approx(17.5)                         # (500 + 1,250) / 100
    assert r.estimated_drawback == pytest.approx(0.99 * 10 * 17.5)
    assert r.drawback_base_duty == pytest.approx(0.99 * 10 * 5.0) and r.drawback_s301_duty == pytest.approx(0.99 * 10 * 12.5)
    assert r.ieepa_excluded == pytest.approx(100.0) and r.s232_excluded == pytest.approx(250.0)
    m0, _ = _run(lines, _exports([{"export_id": "X1", "quantity": 10, "unit_value": 1000.0}]), cols=())
    assert m0.iloc[0].duty_per_unit == pytest.approx(5.0)


def test_duty_free_lines_are_never_designated():
    lines = _lines([{"entry_number": "E1", "base_duty": 0.0}])
    m, un = _run(lines, _exports([{"export_id": "X1"}]))
    assert m.empty and un.reason.iloc[0] == dbk.NO_IMPORT_FOR_KEY


# ---------- Canada and Mexico

def test_canada_with_a_lot_is_direct_identification_in_full():
    """A shipment to Canada picked from lot E2 line 1 ($2.00 a unit): 0.99 x 10 x 2.00 = $19.80, with no lesser-of
    limit even though the export is worth $1 a unit. The higher-duty line E1 is not touched."""
    lines = _lines([{"entry_number": "E1"}, {"entry_number": "E2", "base_duty": 200.0}])
    x = _exports([{"export_id": "X1", "destination_country": "CA", "quantity": 10, "unit_value": 1.0,
                   "lot_entry_number": "E2", "lot_line_number": 1}])
    m, un = _run(lines, x)
    r = m.iloc[0]
    assert (r.method, r.claim_status, r.entry_number) == (dbk.DIRECT, dbk.CLAIMABLE, "E2")
    assert r.limited_by == dbk.LIMIT_NONE and r.estimated_drawback == pytest.approx(19.80) and un.empty


def test_canada_without_a_lot_needs_records_and_uses_fifo():
    """No lot reference: first-in first-out on the part. The older line E0 goes first whatever its duty."""
    lines = _lines([{"entry_number": "E0", "entry_date": "2024-12-01", "base_duty": 100.0, "quantity": 20,
                     "entered_value": 1000.0},
                    {"entry_number": "E1"}])
    x = _exports([{"export_id": "X1", "destination_country": "MX", "quantity": 30}])
    m, _ = _run(lines, x)
    assert set(m.claim_status) == {dbk.NEEDS_RECORDS} and set(m.method) == {dbk.DIRECT}
    assert list(m.entry_number) == ["E0", "E1"] and list(m.designated_qty) == [20.0, 10.0]
    assert dbk.claimable(m).empty                                         # never in the claimable total
    assert m.estimated_drawback.sum() == pytest.approx(0.99 * (20 * 5.0 + 10 * 5.0))


def test_substitution_never_counts_canada_or_mexico():
    """With no lot and the fallback switched off, a shipment to Canada finds nothing (1313(j)(4)(A))."""
    m, _ = _run(_lines([{"entry_number": "E1"}]), _exports([{"export_id": "X1", "destination_country": "CA"}]), fifo=False)
    assert m.empty


def test_lot_that_paid_no_duty_is_reported_not_claimed():
    lines = _lines([{"entry_number": "E1", "base_duty": 0.0}])
    x = _exports([{"export_id": "X1", "destination_country": "CA", "lot_entry_number": "E1", "lot_line_number": 1}])
    m, un = _run(lines, x)
    assert m.empty and un.reason.iloc[0] == dbk.NO_DUTY_ON_LOT


# ---------- the no-split rule and quantities

def test_line_used_for_direct_identification_is_closed_to_substitution():
    """E1 has the most duty, but a Canada shipment was picked from it, so the Germany shipment must use E2."""
    lines = _lines([{"entry_number": "E1"}, {"entry_number": "E2", "base_duty": 200.0}])
    x = _exports([{"export_id": "X1", "destination_country": "CA", "quantity": 10, "lot_entry_number": "E1",
                   "lot_line_number": 1},
                  {"export_id": "X2", "export_date": "2025-06-02", "quantity": 10}])
    m, _ = _run(lines, x)
    by = m.set_index("export_id")
    assert (by.loc["X1", "method"], by.loc["X1", "entry_number"]) == (dbk.DIRECT, "E1")
    assert (by.loc["X2", "method"], by.loc["X2", "entry_number"]) == (dbk.SUBSTITUTION, "E2")
    assert m.groupby(["entry_number", "line_number"]).method.nunique().max() == 1


def test_no_unit_is_designated_twice():
    lines = _lines([{"entry_number": "E1"}])
    x = _exports([{"export_id": "X1", "quantity": 70}, {"export_id": "X2", "export_date": "2025-06-02", "quantity": 70}])
    m, un = _run(lines, x)
    assert m.designated_qty.sum() == pytest.approx(100.0)
    assert un.quantity_not_placed.sum() == pytest.approx(40.0) and un.export_id.iloc[0] == "X2"


# ---------- windows

def test_years_after():
    assert dbk.years_after(date(2024, 1, 10), 5) == date(2029, 1, 10)
    assert dbk.years_after(date(2024, 2, 29), 5) == date(2029, 2, 28)


@pytest.mark.parametrize("export_date,ok", [("2030-01-09", True), ("2030-01-10", False), ("2025-01-10", True),
                                           ("2025-01-09", False)])
def test_export_window_edges(export_date, ok):
    """Import 2025-01-10. The export must fall in the 5-year period that begins that day: the import day itself
    counts, 2030-01-09 is the last day, and an export before the import never counts."""
    m, _ = _run(_lines([{"entry_number": "E1"}]), _exports([{"export_id": "X1", "export_date": export_date}]),
                as_of=date(2025, 6, 1))
    assert (len(m) == 1) is ok


@pytest.mark.parametrize("as_of,ok", [(date(2030, 1, 10), True), (date(2030, 1, 11), False)])
def test_claim_window_edges(as_of, ok):
    """A claim may be filed not later than 5 years after import: 2030-01-10 is the last day."""
    m, _ = _run(_lines([{"entry_number": "E1"}]), _exports([{"export_id": "X1"}]), as_of=as_of)
    assert (len(m) == 1) is ok
    if ok:
        assert m.claim_deadline_date.iloc[0] == date(2030, 1, 10)


# ---------- designation choices and the bridge

def _two_lines_two_exports():
    # E1 older, $2.00 a unit; E2 newer, $5.00 a unit. One export worth plenty, one worth little.
    lines = _lines([{"entry_number": "E1", "entry_date": "2024-06-01", "base_duty": 200.0}, {"entry_number": "E2"}])
    x = _exports([{"export_id": "X1", "quantity": 100, "unit_value": 20.0},
                  {"export_id": "X2", "export_date": "2025-06-02", "quantity": 100, "unit_value": 60.0}])
    return lines, x


def test_recoverable_order_keeps_high_duty_lines_for_exports_that_can_use_them():
    """X1 at $20 can recover at most 10% x 20 = $2.00 a unit from E2 and 4% x 20 = $0.80 from E1. By recoverable
    duty it takes E2 ($2.00), leaving E1 for X2: 0.99 x (100 x 2.00 + 100 x 2.00) = $396.00.
    By earliest expiry X1 takes E1 ($0.80) and X2 takes E2 ($5.00): 0.99 x (80 + 500) = $574.20.
    The greedy order is a choice, not an optimum, which is why both are reported."""
    lines, x = _two_lines_two_exports()
    rec, _ = _run(lines, x, order=dbk.BY_RECOVERABLE)
    exp, _ = _run(lines, x, order=dbk.BY_EXPIRY)
    assert rec.estimated_drawback.sum() == pytest.approx(396.00)
    assert exp.estimated_drawback.sum() == pytest.approx(574.20)
    assert list(exp.sort_values("export_id").entry_number) == ["E1", "E2"]


def test_bridge_telescopes_to_the_claimable_total():
    lines, x = _two_lines_two_exports()
    x = pd.concat([x, _exports([{"export_id": "X3", "destination_country": "CA", "quantity": 5,
                                 "export_date": "2025-05-01", "lot_entry_number": "E2", "lot_line_number": 1}])])
    imp = dbk.import_lines(lines, RULES, AS_OF, set(), ("s301_duty",))
    final, _ = dbk.run(imp, x, RULES, set())
    b = dbk.bridge(imp, x, RULES, set(), final)
    assert len(b) == 5 and b.change.iloc[0] == 0
    assert b.claimable_drawback.iloc[0] + b.change.sum() == pytest.approx(b.claimable_drawback.iloc[-1])
    assert b.claimable_drawback.iloc[-1] == pytest.approx(dbk.claimable(final).estimated_drawback.sum())
    # first step: no limit, highest duty paid first: X1 takes E2 at $5.00, X2 takes E1 at $2.00
    assert b.claimable_drawback.iloc[0] == pytest.approx(0.99 * (500 + 200))


def test_flags_are_the_joins_they_are_defined_by():
    lines, x = _two_lines_two_exports()
    m, _ = _run(lines, x)
    f = dbk.add_flags(m, {"E1"}, {("E2", 1)})
    assert list(f.cape_first) == list(f.entry_number == "E1")
    assert list(f.open_correction) == list(f.entry_number == "E2")
    g = dbk.proof_gaps(f, RULES)
    assert set(g.gap) == {dbk.GAP_CAPE, dbk.GAP_CORRECTION} and len(g) == len(f)


# ---------- the rules file

def test_every_rule_names_its_source():
    def walk(node, path=""):
        if isinstance(node, dict):
            if "rule" in node or "amount_rule" in node:
                assert any(k.endswith("source_url") for k in node) and any(k.endswith("confidence") for k in node), path
            for k, v in node.items():
                walk(v, f"{path}/{k}")
        elif isinstance(node, list):
            for v in node:
                walk(v, path)
    walk(RULES)
    assert RULES["refund_share"] == 0.99 and RULES["methods"][dbk.SUBSTITUTION]["not_an_exportation_to"] == ["CA", "MX"]
    assert RULES["methods"][dbk.SUBSTITUTION]["exported_article_duty"]["confidence"] == "medium"


# ---------- the generated ledger

@pytest.fixture(scope="module")
def ledger():
    return pd.read_csv(OUTPUTS / "drawback_matches.csv", parse_dates=["export_date", "import_date", "claim_deadline_date"])


def test_ledger_canada_and_mexico_are_direct_identification_only(ledger, con):
    usmca = ledger.destination_country.isin(["CA", "MX"])
    assert usmca.any() and (~usmca).any()
    assert set(ledger[usmca].method) == {dbk.DIRECT} and set(ledger[~usmca].method) == {dbk.SUBSTITUTION}
    dest = con.execute("SELECT export_id, destination_country AS d, lot_entry_number FROM staging.stg_exports").df()
    j = ledger.merge(dest, on="export_id")
    assert (j.destination_country == j.d).all()
    # claimable direct identification is exactly the lot named on the shipment; needs-records rows have no lot
    cl = j[(j.method == dbk.DIRECT) & (j.claim_status == dbk.CLAIMABLE)]
    assert (cl.entry_number == cl.lot_entry_number).all()
    assert j[j.claim_status == dbk.NEEDS_RECORDS].lot_entry_number.isna().all()


def test_ledger_integrity(ledger, con):
    assert (ledger.import_date <= ledger.export_date).all()
    assert (ledger.export_date < ledger.claim_deadline_date).all()        # same 5 years in both windows
    assert ledger.groupby(["entry_number", "line_number"]).method.nunique().max() == 1      # no split
    q = ledger.groupby(["entry_number", "line_number"]).designated_qty.sum().reset_index()
    lines = con.execute("SELECT entry_number, line_number, quantity, entry_type FROM marts.fct_entry_line").df()
    j = q.merge(lines, on=["entry_number", "line_number"], how="left")
    assert j.quantity.notna().all() and (j.designated_qty <= j.quantity + 1e-9).all() and set(j.entry_type) == {"01"}
    per_export = ledger.groupby("export_id").designated_qty.sum().reset_index()
    x = con.execute("SELECT export_id, quantity FROM staging.stg_exports").df()
    assert (per_export.merge(x, on="export_id").eval("designated_qty <= quantity + 1e-9")).all()


def test_ledger_amounts(ledger):
    sub = ledger[ledger.method == dbk.SUBSTITUTION]
    smaller = sub[["duty_per_unit", "exported_article_duty_per_unit"]].min(axis=1)
    assert (sub.estimated_drawback - 0.99 * sub.designated_qty * smaller).abs().max() < 1e-6
    d = ledger[ledger.method == dbk.DIRECT]
    assert (d.estimated_drawback - 0.99 * d.designated_qty * d.duty_per_unit).abs().max() < 1e-6
    cl = ledger[ledger.claim_status == dbk.CLAIMABLE]
    assert (cl.duty_per_unit > 0).all()
    prog = [c for c in ledger.columns if c.startswith("drawback_")]
    assert len(prog) == 5 and (ledger[prog].sum(axis=1) - ledger.estimated_drawback).abs().max() < 1e-6


def test_ledger_flags_match_their_sources(ledger):
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    assert (ledger.cape_first == ledger.entry_number.isin(set(t.entry_number))).all()
    c = pd.read_csv(OUTPUTS / "correction_candidates.csv")
    c = c[(c.tool != "CLOSED") & (c.duty_impact != 0)]
    keys = set(zip(c.entry_number, c.line_number, strict=True))
    assert (ledger.open_correction == [k in keys for k in zip(ledger.entry_number, ledger.line_number, strict=True)]).all()
    assert ledger.cape_first.any() and ledger.open_correction.any()


def test_outputs_reconcile(ledger):
    d = json.loads((OUTPUTS / "metrics.json").read_text())["analytics"]["drawback"]
    cl = ledger[ledger.claim_status == dbk.CLAIMABLE]
    assert d["claimable"] == pytest.approx(cl.estimated_drawback.sum())
    assert d["claimable"] == pytest.approx(d["substitution"] + d["direct"])
    assert d["needs_records"] == pytest.approx(ledger[ledger.claim_status == dbk.NEEDS_RECORDS].estimated_drawback.sum())
    b = pd.read_csv(OUTPUTS / "drawback_bridge.csv")
    assert b.claimable_drawback.iloc[-1] == pytest.approx(d["claimable"])
    assert b.claimable_drawback.iloc[0] + b.change.sum() == pytest.approx(d["claimable"])
    assert b.change.iloc[1] < 0 < b.change.iloc[-1]                       # the limit costs, direct identification adds
    s = pd.read_csv(OUTPUTS / "drawback_summary.csv")
    assert s.estimated_drawback.sum() == pytest.approx(ledger.estimated_drawback.sum())
    p = pd.read_csv(OUTPUTS / "drawback_by_program.csv")
    assert p.estimated_drawback.sum() == pytest.approx(ledger.estimated_drawback.sum())
    o = pd.read_csv(OUTPUTS / "drawback_order_comparison.csv")
    assert o.claimable_drawback.iloc[0] == pytest.approx(d["claimable"]) and len(o) == 3
    cal = pd.read_csv(OUTPUTS / "drawback_calendar.csv")
    assert cal.estimated_drawback.sum() == pytest.approx(ledger.estimated_drawback.sum()) and cal.deadline_year.min() >= 2029
    g = pd.read_csv(OUTPUTS / "drawback_proof_gaps.csv")
    assert set(g.gap) == {dbk.GAP_LOT, dbk.GAP_CORRECTION, dbk.GAP_CAPE}
    assert len(g[g.gap == dbk.GAP_LOT]) == (ledger.claim_status == dbk.NEEDS_RECORDS).sum()


def test_ieepa_duty_is_never_in_the_drawback_base(ledger, con):
    """The refund routes recover IEEPA duty; counting it here too would double it."""
    lines = con.execute("""SELECT entry_number, line_number, quantity,
                                  base_duty + s301_duty + s122_duty + s301br_duty + s301fl_duty AS eligible
                           FROM marts.fct_entry_line""").df()
    j = ledger.merge(lines, on=["entry_number", "line_number"])
    assert (j.duty_per_unit - j.eligible.astype(float) / j.quantity).abs().max() < 1e-6
