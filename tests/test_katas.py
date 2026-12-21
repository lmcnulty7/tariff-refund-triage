"""Every SQL kata solution in docs/learn/sql_katas.md runs and returns the documented row count."""
import re

from common.paths import ROOT

TEXT = (ROOT / "docs" / "learn" / "sql_katas.md").read_text()
BLOCKS = re.findall(r"```sql\n(.*?)```\n\nExpected: ([\d,]+) row", TEXT, flags=re.S)


def test_fifteen_katas():
    assert len(BLOCKS) == 15


def test_kata_solutions_run(con):
    for sql, n in BLOCKS:
        rows = con.execute(sql).fetchall()
        assert len(rows) == int(n.replace(",", "")), sql[:80]
