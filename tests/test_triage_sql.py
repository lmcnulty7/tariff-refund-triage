"""The SQL rendering of the refund rules (run by Azure SQL) agrees with the Python rule engine on every entry."""
import pandas as pd

from analytics import triage_sql
from warehouse.build import connect

KEY_COLS = ["entry_number", "path_id", "route", "deadline_date", "days_remaining", "deadline_bucket", "ieepa_duty"]


def test_rendered_file_is_current():
    assert triage_sql.OUT.read_text() == triage_sql.render(), "run make transpile"


def test_sql_triage_matches_python():
    con = connect(read_only=True)
    sql = triage_sql.OUT.read_text().replace("CREATE OR REPLACE TABLE marts.refund_triage AS",
                                             "CREATE TEMP TABLE triage_sql AS")
    con.execute(sql)
    s = con.execute("SELECT * FROM triage_sql").df()
    p = con.execute("SELECT * FROM marts.refund_triage").df()
    con.close()
    assert len(s) == len(p) == p.entry_number.nunique()
    s, p = (d[KEY_COLS].sort_values("entry_number").reset_index(drop=True) for d in (s, p))
    for d in (s, p):
        d["deadline_date"] = pd.to_datetime(d.deadline_date)
        d["days_remaining"] = d.days_remaining.astype("Int64")
        d["ieepa_duty"] = d.ieepa_duty.astype(float).round(2)
    pd.testing.assert_frame_equal(s, p, check_dtype=False)
