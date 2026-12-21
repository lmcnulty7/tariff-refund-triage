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
    assert set(t.route) <= {"Claim in CAPE", "File protest", "File at CIT", "Review filing first"}
    assert t.route.notna().all()
