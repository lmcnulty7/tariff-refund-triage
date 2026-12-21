"""Warehouse transforms: row counts preserved, duties reconcile, IEEPA identification via reference."""


def scalar(con, q):
    return con.execute(q).fetchone()[0]


def test_row_counts_preserved(con):
    assert scalar(con, "SELECT COUNT(*) FROM raw.entry_line") == scalar(con, "SELECT COUNT(*) FROM marts.fct_entry_line")
    assert scalar(con, "SELECT COUNT(*) FROM raw.entry_tariff") == scalar(con, "SELECT COUNT(*) FROM marts.fct_entry_tariff")
    assert scalar(con, "SELECT COUNT(*) FROM raw.entry_header") == scalar(con, "SELECT COUNT(*) FROM marts.fct_entry")


def test_duty_reconciles_across_grains(con):
    t = scalar(con, "SELECT SUM(duty_amount) FROM marts.fct_entry_tariff")
    line = scalar(con, "SELECT SUM(total_duty) FROM marts.fct_entry_line")
    ent = scalar(con, "SELECT SUM(line_total_duty) FROM marts.fct_entry")
    assert abs(t - line) < 0.01 and abs(line - ent) < 0.01


def test_every_9903_01_02_line_is_ieepa(con):
    assert scalar(con, """SELECT COUNT(*) FROM marts.fct_entry_tariff
                          WHERE SUBSTRING(hts_number, 1, 6) IN ('990301', '990302') AND NOT is_ieepa""") == 0


def test_header_mismatch_only_with_duplicates(con):
    n = scalar(con, """SELECT COUNT(*) FROM marts.fct_entry e WHERE header_line_mismatch AND NOT EXISTS (
                         SELECT 1 FROM raw.defect_log d WHERE d.entry_number = e.entry_number
                         AND d.defect_type = 'DUPLICATE_LINE')""")
    assert n == 0


def test_days_since_liquidation(con):
    assert scalar(con, """SELECT COUNT(*) FROM marts.fct_entry
                          WHERE liquidation_status = 'LIQUIDATED' AND days_since_liquidation < 0""") == 0
