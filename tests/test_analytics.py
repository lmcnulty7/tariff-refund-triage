"""Analytics outputs: triage completeness, drawback timing, FTA and scenario sanity."""
import pandas as pd

from analytics.refund_triage import action_list
from common.paths import OUTPUTS


def test_every_ieepa_entry_has_one_path(con):
    n_ieepa = con.execute("SELECT COUNT(*) FROM marts.fct_entry WHERE ieepa_duty > 0").fetchone()[0]
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    assert len(t) == n_ieepa and t.entry_number.is_unique
    assert "NOT_ELIGIBLE" not in set(t.path_id)
    # only the outside-window review path can carry an expired (protest) deadline
    assert (t.loc[t.path_id != "REVIEW_OUTSIDE_WINDOW", "days_remaining"].dropna() >= 0).all()


def test_triage_total_equals_warehouse_ieepa(con):
    w = con.execute("SELECT SUM(ieepa_duty) FROM marts.fct_entry_line").fetchone()[0]
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv").ieepa_duty.sum()
    assert abs(float(w) - t) < 1


def test_drawback_imports_precede_exports_and_within_qty(con):
    m = pd.read_csv(OUTPUTS / "drawback_matches.csv", parse_dates=["export_date", "import_date"])
    assert (m.import_date <= m.export_date).all()
    q = m.groupby(["entry_number", "line_number"]).designated_qty.sum().reset_index()
    lines = con.execute("SELECT entry_number, line_number, quantity FROM marts.fct_entry_line").df()
    j = q.merge(lines, on=["entry_number", "line_number"])
    assert (j.designated_qty <= j.quantity + 1e-9).all()


def test_fta_recoverable_not_above_overpaid():
    f = pd.read_csv(OUTPUTS / "fta_summary.csv")
    assert (f.base_duty_recoverable <= f.base_duty_overpaid + 1e-6).all()
    assert f.utilization_rate.between(0, 1).all()


def test_scenarios_never_reduce_cost():
    s = pd.read_csv(OUTPUTS / "scenario_by_importer.csv")
    assert (s.scenario_landed >= s.baseline_landed - 1e-6).all()


def test_action_list_ranks_by_deadline_bucket_then_duty():
    a = pd.read_csv(OUTPUTS / "refund_action_list.csv")
    assert list(a["rank"]) == list(range(1, len(a) + 1))
    # bucket never goes backwards down the list; inside a bucket, duty never goes up
    assert a.deadline_bucket.is_monotonic_increasing
    for _, g in a.groupby("deadline_bucket"):
        assert g.ieepa_duty.is_monotonic_decreasing
    # nothing due within 7 days ranks below anything due in 8 or more days
    soon, later = a[a.days_remaining.between(0, 7)], a[a.days_remaining >= 8]
    assert soon["rank"].max() < later["rank"].min()


def test_days_are_integers_in_csv():
    raw = pd.read_csv(OUTPUTS / "refund_triage_entries.csv", dtype=str, keep_default_na=False)
    for col in ("days_remaining", "days_since_liquidation"):
        assert raw[col].str.fullmatch(r"-?\d*").all(), col  # "15" or blank, never "15.0"


def test_sql_ranking_matches_python(con):
    """sql/duckdb/40_analytics/03_refund_action_rank.sql and refund_triage.action_list give the same order."""
    sql = con.execute("SELECT entry_number FROM marts.refund_action_rank ORDER BY action_rank").df().entry_number
    t = con.execute("SELECT * FROM marts.refund_triage").df()
    py = action_list(t).entry_number
    assert list(sql) == list(py)


def test_every_path_has_a_plain_route():
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    assert set(t.route) <= {"Claim in CAPE", "Wait for CAPE class phase", "Review filing first"}  # D081
    assert t.route.notna().all()


def test_drawback_excludes_usmca_destinations(con):
    """19 U.S.C. 1313(j)(4)(A): an export to Canada or Mexico is not an exportation for substitution drawback."""
    m = pd.read_csv(OUTPUTS / "drawback_matches.csv")
    assert not m.destination_country.isin(["CA", "MX"]).any()
    dest = con.execute("SELECT export_id, destination_country FROM staging.stg_exports").df()
    joined = m.merge(dest, on="export_id", suffixes=("", "_export"))
    assert (joined.destination_country == joined.destination_country_export).all()
    assert dest.destination_country.isin(["CA", "MX"]).any() and (~dest.destination_country.isin(["CA", "MX"])).any()


def test_drawback_screen_hand_worked():
    """Three exports of one importer: Germany matches, Canada is left out, an "Other" code matches at 10 digits."""
    from datetime import date

    from analytics.drawback import screen
    lines = pd.DataFrame({
        "entry_number": ["E1", "E2", "E3"], "line_number": [1, 1, 1], "importer_id": ["IMP-X"] * 3,
        "entry_type": ["01"] * 3, "entry_date": ["2025-01-10"] * 3, "quantity": [100, 100, 100],
        "hts10": ["8708305090", "8708305090", "7318158069"], "base_duty": [200.0, 100.0, 850.0],
        "s301_duty": [0.0, 0.0, 0.0], "ieepa_duty": [50.0, 0.0, 0.0]})
    exports = pd.DataFrame({
        "export_id": ["X1", "X2", "X3"], "importer_id": ["IMP-X"] * 3,
        "export_date": ["2025-06-01", "2025-06-02", "2025-06-03"], "destination_country": ["DE", "CA", "JP"],
        "schedule_b": ["8708305040", "8708305090", "7318158069"], "quantity": [50, 50, 10]})
    cfg = {"substitution_export_window_years": 5, "claim_filing_window_years": 5, "refund_share": 0.99,
           "usmca_countries": ["CA", "MX"]}
    m, s = screen(lines, exports, cfg, date(2026, 1, 1), other_8digit={"73181580"})
    by = m.set_index("export_id")
    # X1 to Germany: same 8-digit 8708.30.50, highest duty per unit first (E1 at $2.00): 50 x 2.00 x 0.99 = $99.00
    assert by.loc["X1", "entry_number"] == "E1" and abs(by.loc["X1", "estimated_drawback"] - 99.0) < 1e-9
    assert abs(by.loc["X1", "ieepa_excluded"] - 25.0) < 1e-9                    # 50 units x $0.50 of IEEPA duty
    assert "X2" not in by.index                                                 # Canada: not an exportation
    # X3 to Japan: 7318.15.80 begins with "Other", so the match is at 10 digits: 10 x 8.50 x 0.99 = $84.15
    assert by.loc["X3", "match_key"] == "7318158069" and abs(by.loc["X3", "estimated_drawback"] - 84.15) < 1e-9
    r = s.iloc[0]
    assert r.exports_to_usmca_excluded == 1 and r.exports_total == 3 and r.exports_matched == 2
    # if Canada counted, X2 would take the remaining 50 units of E1: 50 x 2.00 x 0.99 = $99.00 more
    assert abs(r.estimate_if_all_exports_counted - (99.0 + 99.0 + 84.15)) < 1e-9
    assert abs(r.estimated_drawback - (99.0 + 84.15)) < 1e-9


def test_class_order_moved_routes_not_dollars():
    """D081: the 2026-12-18 order changes route and deadline only; every dollar and entry is still there."""
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    w = pd.read_csv(OUTPUTS / "refund_what_moved.csv")
    assert w.entries.sum() == len(t) and abs(w.ieepa_duty.sum() - t.ieepa_duty.sum()) < 0.01
    moved = w[w.route_before != w.route_after]
    assert set(moved.route_before) <= {"File protest", "File at CIT"} and set(moved.route_after) == {"Wait for CAPE class phase"}
    cls = t[t.route == "Wait for CAPE class phase"]
    assert len(cls) == moved.entries.sum() and cls.deadline_date.isna().all()
    assert not cls.cit_action_filed.any() and (cls.days_since_liquidation > 80).all()      # class members only
    assert cls.fallback_route.isin(["File protest", "File at CIT"]).all() and cls.fallback_deadline_date.notna().all()
    assert t[t.route != "Wait for CAPE class phase"].fallback_route.isna().all()
    # the importer with its own CIT case is a plaintiff, not a class member
    own_case = t[t.cit_action_filed]
    assert len(own_case) and "Wait for CAPE class phase" not in set(own_case.route)
