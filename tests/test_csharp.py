"""The C# LINQ version of check V03 (csharp/OriginCheck) reproduces the SQL check row for row.

`make csharp` writes outputs/exceptions/V03_ORIGIN_MISMATCH_csharp.csv; the test skips when the .NET SDK is not
installed in ./.dotnet (make csharp then prints how to install it).
"""
import pandas as pd
import pytest

from common.paths import OUTPUTS, ROOT

SQL_OUT = OUTPUTS / "exceptions" / "V03_ORIGIN_MISMATCH.csv"
CS_OUT = OUTPUTS / "exceptions" / "V03_ORIGIN_MISMATCH_csharp.csv"
KEY = ["importer_id", "entry_number", "line_number"]


def _load(path):
    df = pd.read_csv(path, dtype={"line_number": "int64"}, keep_default_na=False)
    df["duty_at_stake"] = df.duty_at_stake.astype(float).round(2)
    return df.sort_values(KEY).reset_index(drop=True)


@pytest.mark.skipif(not (ROOT / ".dotnet" / "dotnet").exists() and not CS_OUT.exists(),
                    reason=".NET SDK not installed in ./.dotnet (see make dotnet)")
def test_csharp_origin_check_matches_sql():
    assert CS_OUT.exists(), "run make csharp first"
    assert CS_OUT.stat().st_mtime >= (ROOT / "exports" / "powerbi" / "fact_entry_line.csv").stat().st_mtime, \
        "C# output is older than the exports it reads; rerun make csharp"
    sql, cs = _load(SQL_OUT), _load(CS_OUT)
    assert list(cs.columns) == list(sql.columns)
    assert len(cs) == len(sql) > 0
    pd.testing.assert_frame_equal(cs, sql)
