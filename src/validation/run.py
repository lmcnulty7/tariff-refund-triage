"""Run the validation suite, write one exception report per check, and score it against defect_log.

Line-level checks are scored on (entry_number, line_number). The near-duplicate part check is scored on the
unordered part pair. Precision = flagged and injected / flagged; recall = flagged and injected / injected.
"""
from __future__ import annotations

import json

import pandas as pd

from common.paths import OUTPUTS
from validation.fuzzy_parts import near_duplicates
from warehouse.build import connect, run_sql_dir

CHECK_TO_DEFECT = {
    "V01_MULTI_HTS_PART": "MULTI_HTS_PART", "V02_MISSING_MID": "MISSING_MID",
    "V03_ORIGIN_MISMATCH": "ORIGIN_MISMATCH", "V04_DUPLICATE_LINE": "DUPLICATE_LINE",
    "V05_VALUE_MISMATCH": "VALUE_MISMATCH", "V06_CH99_MISSING": "CH99_MISSING",
    "V07_CH99_OUT_OF_WINDOW": "CH99_OUT_OF_WINDOW", "V08_USMCA_NO_SPI": "USMCA_NO_SPI",
    "V10_NEAR_DUP_PART": "NEAR_DUP_PART",
    # the 2026 duty stack (config/tariff_stack.yaml)
    "V11_S232_S301FL_STACKED": "S232_S301FL_STACKED", "V12_S122_OUT_OF_WINDOW": "S122_OUT_OF_WINDOW",
    "V13_S301FL_CAP_IGNORED": "S301FL_CAP_IGNORED", "V14_S301FL_MISSING": "S301FL_MISSING",
}


def score(exc: pd.DataFrame, truth: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for check, defect in CHECK_TO_DEFECT.items():
        if defect == "NEAR_DUP_PART":
            flagged = {frozenset((a, b)) for a, b in zip(pairs.part_a, pairs.part_b, strict=True)}
            t = truth[truth.defect_type == defect]
            injected = {frozenset((a, b)) for a, b in zip(t.part_number, t.expected_value, strict=True)}
        else:
            e = exc[exc.check_id == check]
            flagged = set(zip(e.entry_number, e.line_number.astype(int), strict=True))
            t = truth[truth.defect_type == defect]
            injected = set(zip(t.entry_number, t.line_number.astype(int), strict=True))
        tp = len(flagged & injected)
        rows.append({"check_id": check, "defect_type": defect, "flagged": len(flagged), "injected": len(injected),
                     "true_positives": tp,
                     "precision": tp / len(flagged) if flagged else float("nan"),
                     "recall": tp / len(injected) if injected else float("nan")})
    return pd.DataFrame(rows)


def main() -> dict:
    OUTPUTS.mkdir(exist_ok=True)
    (OUTPUTS / "exceptions").mkdir(exist_ok=True)
    con = connect()
    run_sql_dir(con, "30_validation")
    parts = con.execute("SELECT * FROM marts.dim_part ORDER BY importer_id, part_number").df()
    pairs_all = near_duplicates(parts)
    pairs = pairs_all[pairs_all.hts_differs].reset_index(drop=True)
    fuzzy_only = near_duplicates(parts, require_model_match=False)
    fuzzy_only = fuzzy_only[fuzzy_only.hts_differs]
    con.register("pairs_df", pairs)
    con.execute("""
        INSERT INTO marts.dq_exceptions
        SELECT 'V10_NEAR_DUP_PART', importer_id, NULL, NULL, part_b,
               'near-duplicate of ' || part_a || ' (score ' || CAST(ROUND(score) AS VARCHAR) || '): '
               || hts_a || ' vs ' || hts_b, 0
        FROM pairs_df""")
    con.execute("CREATE OR REPLACE TABLE marts.dq_near_dup_pairs AS SELECT * FROM pairs_df")
    exc = con.execute("SELECT * FROM marts.dq_exceptions").df()
    truth = con.execute("SELECT * FROM raw.defect_log").df()
    sc = score(exc, truth, pairs)
    t_fuzzy = truth[truth.defect_type == "NEAR_DUP_PART"]
    inj = {frozenset((a, b)) for a, b in zip(t_fuzzy.part_number, t_fuzzy.expected_value, strict=True)}
    fo = {frozenset((a, b)) for a, b in zip(fuzzy_only.part_a, fuzzy_only.part_b, strict=True)}
    fuzzy_only_precision = len(fo & inj) / len(fo) if fo else float("nan")
    con.register("score_df", sc)
    con.execute("CREATE OR REPLACE TABLE marts.dq_scorecard AS SELECT * FROM score_df")
    con.close()
    for check, g in exc.groupby("check_id"):
        # a fixed row order: DuckDB scans in parallel, and four of these files are published as downloads
        order = [c for c in ("importer_id", "entry_number", "line_number", "part_number", "detail") if c in g.columns]
        g.sort_values(order, kind="mergesort").to_csv(OUTPUTS / "exceptions" / f"{check}.csv", index=False)
    sc.to_csv(OUTPUTS / "dq_scorecard.csv", index=False)
    summary = {
        "exceptions_total": int(len(exc)),
        "exceptions_by_check": exc.check_id.value_counts().sort_index().to_dict(),
        "scorecard": sc.to_dict("records"),
        "macro_precision": float(sc.precision.mean()), "macro_recall": float(sc.recall.mean()),
        "near_dup_fuzzy_only_pairs": int(len(fo)), "near_dup_fuzzy_only_precision": fuzzy_only_precision,
    }
    (OUTPUTS / "validation_summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(sc.to_string(index=False))
    return summary


if __name__ == "__main__":
    main()
