"""Export the Power BI star schema (CSV and parquet) to exports/powerbi/.

Facts:      fact_entry_line (line grain), fact_tariff_line (HTS-number grain), fact_refund (entry grain, IEEPA only)
Dimensions: dim_importer, dim_entry, dim_date, dim_hts, dim_country, dim_part, dim_recovery_path
Single-column surrogate keys (line_key, part_key) keep Power BI relationships simple.
"""
from __future__ import annotations

import json

import duckdb
import pandas as pd

from common.labels import route
from common.paths import EXPORTS_PBI, OUTPUTS, WAREHOUSE
from deliver.metrics import usd

QUERIES = {
    "dim_importer": "SELECT importer_id, importer_name, importer_number, industry, cit_action_filed FROM marts.dim_importer",
    "dim_entry": """SELECT entry_number, importer_id, broker_id, entry_type, entry_date, port_code,
                    mode_of_transport, liquidation_status, liquidation_date, scheduled_liquidation_date,
                    extension_flag, protest_filed, days_since_liquidation
                    FROM marts.fct_entry""",
    "dim_date": """SELECT date_key, year, quarter, month, year_month, in_ieepa_window FROM marts.dim_date
                   WHERE date_key BETWEEN DATE '2024-01-01' AND DATE '2028-12-31'""",
    "dim_hts": "SELECT hts_number, is_chapter99, chapter, heading, description, general_rate_pct, duty_program FROM marts.dim_hts",
    "dim_country": "SELECT country_code, country_name, usmca_partner, section_301_country FROM marts.dim_country",
    "dim_part": """SELECT importer_id || '|' || part_number AS part_key, importer_id, part_number, description,
                   product_family, expected_hts10, origin_country, usmca_eligible FROM marts.dim_part""",
    "fact_entry_line": """SELECT entry_number || '|' || CAST(line_number AS VARCHAR) AS line_key, entry_number,
                          line_number, importer_id, entry_date, importer_id || '|' || part_number AS part_key,
                          hts10 AS hts_number, country_of_origin AS country_code, spi_code, quantity, entered_value,
                          base_duty, s301_duty, ieepa_duty, s122_duty, s301br_duty, s301fl_duty, s232_duty,
                          total_duty FROM marts.fct_entry_line""",
    "fact_tariff_line": """SELECT t.entry_number || '|' || CAST(t.line_number AS VARCHAR) AS line_key, t.entry_number,
                           t.tariff_seq, t.hts_number, t.duty_program, t.filing_kind, t.ieepa_program, t.rate_pct,
                           t.duty_amount
                           FROM marts.fct_entry_tariff AS t""",
    "dim_broker": "SELECT broker_id, broker_name, importer_id, mode_of_transport FROM marts.dim_broker",
    "fact_correction": """SELECT entry_number || '|' || CAST(line_number AS VARCHAR) AS line_key, entry_number,
                          line_number, importer_id, broker_id, check_id, issue, field, value_filed, corrected_value,
                          duty_impact, direction, tool, tool_label, owner, deadline_date, days_remaining,
                          deadline_bucket FROM marts.correction_candidates""",
    "fact_drawback": """SELECT export_id, entry_number || '|' || CAST(line_number AS VARCHAR) AS line_key, entry_number,
                        line_number, importer_id, export_date, destination_country, provision, method, claim_status,
                        designated_qty, duty_per_unit, exported_article_duty_per_unit, recoverable_per_unit,
                        limited_by, designated_duty, estimated_drawback, held_back_by_limit, claim_deadline_date,
                        cape_first, open_correction FROM marts.drawback_matches""",
    "fact_refund": """SELECT entry_number, importer_id, entry_date, path_id, route, deadline_date, days_remaining,
                      deadline_bucket, ieepa_duty, entered_value, dq_review_flags, issue, fallback_route,
                      fallback_deadline_date FROM marts.refund_triage""",
}


ORDER = {'dim_importer': 'importer_id', 'dim_entry': 'entry_number', 'dim_date': 'date_key', 'dim_hts': 'hts_number', 'dim_country': 'country_code', 'dim_part': 'part_key', 'fact_entry_line': 'line_key', 'fact_tariff_line': 'line_key, tariff_seq', 'fact_refund': 'entry_number', 'dim_broker': 'broker_id', 'fact_correction': 'line_key, check_id', 'fact_drawback': 'export_id, line_key'}


def recovery_path_dim() -> pd.DataFrame:
    from analytics.refund_triage import OUTSIDE_WINDOW_RULE, load_rules
    rules = load_rules()["recovery_paths"] + [OUTSIDE_WINDOW_RULE]
    return pd.DataFrame([{"path_id": r["id"], "path_label": r["label"], "route": route(r["id"]),
                          "evaluation_order": i + 1, "confidence": r.get("confidence"),
                          "action": (r.get("action") or "").strip(), "source_url": r.get("source_url")}
                         for i, r in enumerate(rules)])


def main() -> dict:
    EXPORTS_PBI.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    # explicit ORDER BY: DuckDB scans in parallel, so row order is otherwise not stable between runs
    tables = {name: con.execute(f"SELECT * FROM ({sql}) ORDER BY {ORDER[name]}").df() for name, sql in QUERIES.items()}
    con.close()
    tables["dim_recovery_path"] = recovery_path_dim()
    counts = {}
    for name, df in tables.items():
        df.to_csv(EXPORTS_PBI / f"{name}.csv", index=False)
        df.to_parquet(EXPORTS_PBI / f"{name}.parquet", index=False)
        counts[name] = len(df)
    tot = totals(tables)
    (EXPORTS_PBI / "expected_totals.json").write_text(json.dumps({"row_counts": counts, **tot}, indent=1))
    print(json.dumps(counts, indent=1))
    return counts


def totals(t: dict[str, pd.DataFrame]) -> dict:
    line, tar, ref = t["fact_entry_line"], t["fact_tariff_line"], t["fact_refund"]
    def r2(x):
        return round(float(x), 2)
    return {
        "entered_value": r2(line.entered_value.sum()), "total_duty": r2(line.total_duty.sum()),
        "ieepa_duty": r2(line.ieepa_duty.sum()), "s301_duty": r2(line.s301_duty.sum()),
        "base_duty": r2(line.base_duty.sum()), "tariff_duty": r2(tar.duty_amount.sum()),
        "s122_duty": r2(line.s122_duty.sum()), "s301br_duty": r2(line.s301br_duty.sum()),
        "s301fl_duty": r2(line.s301fl_duty.sum()), "s232_duty": r2(line.s232_duty.sum()),
        "duty_by_program": tar.groupby("duty_program").duty_amount.sum().round(2).to_dict(),
        "refund_by_path": ref.groupby("path_id").ieepa_duty.sum().round(2).to_dict(),
        "refund_by_importer": ref.groupby("importer_id").ieepa_duty.sum().round(2).to_dict(),
        "refund_entries": len(ref),
    }


def expected_totals() -> dict:
    """Formatted values for the handoff guide templates (exact figures, for reconciliation)."""
    p = EXPORTS_PBI / "expected_totals.json"
    if not p.exists():
        raise FileNotFoundError(p)
    j = json.loads(p.read_text())
    out = {f"pbi_rows_{k}": f"{v:,}" for k, v in j["row_counts"].items()}
    for k in ("entered_value", "total_duty", "ieepa_duty", "s301_duty", "base_duty", "tariff_duty", "s122_duty",
              "s301br_duty", "s301fl_duty", "s232_duty"):
        out[f"pbi_{k}"] = f"{j[k]:,.2f}"
    out["pbi_refund_entries"] = f"{j['refund_entries']:,}"
    out["pbi_refund_by_path_table"] = "\n".join(
        ["| path_id | IEEPA duty |", "|---|---:|"]
        + [f"| {k} | {v:,.2f} |" for k, v in sorted(j["refund_by_path"].items(), key=lambda x: -x[1])])
    out["pbi_duty_by_program_table"] = "\n".join(
        ["| duty_program | duty |", "|---|---:|"]
        + [f"| {k} | {v:,.2f} |" for k, v in sorted(j["duty_by_program"].items(), key=lambda x: -x[1])])
    out["pbi_refund_by_importer_table"] = "\n".join(
        ["| importer_id | IEEPA duty |", "|---|---:|"]
        + [f"| {k} | {v:,.2f} |" for k, v in sorted(j["refund_by_importer"].items())])
    out["pbi_ieepa_duty_short"] = usd(j["ieepa_duty"])
    out.update(alteryx_counts())
    # high-value threshold count for Power Automate
    ref = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    out["pa_high_value_entries"] = f"{int((ref.ieepa_duty >= 50000).sum()):,}"
    out["pa_high_value_duty"] = usd(ref.loc[ref.ieepa_duty >= 50000, "ieepa_duty"].sum())
    return out


def alteryx_counts() -> dict:
    """Expected row counts after each step of the Alteryx rebuild (handoff/alteryx_build_guide.md)."""
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    q = {
        "ax_header": "SELECT COUNT(*) FROM raw.entry_header",
        "ax_line": "SELECT COUNT(*) FROM raw.entry_line",
        "ax_tariff": "SELECT COUNT(*) FROM raw.entry_tariff",
        "ax_ref_rows": "SELECT COUNT(*) FROM ref.ieepa_ch99",
        "ax_ref_unique": "SELECT COUNT(DISTINCT heading_digits) FROM ref.ieepa_ch99",
        "ax_join_j": "SELECT COUNT(*) FROM raw.entry_tariff t WHERE t.hts_number IN (SELECT heading_digits FROM ref.ieepa_ch99)",
        "ax_join_l": "SELECT COUNT(*) FROM raw.entry_tariff t WHERE t.hts_number NOT IN (SELECT heading_digits FROM ref.ieepa_ch99)",
        "ax_ieepa_lines": """SELECT COUNT(*) FROM (SELECT DISTINCT entry_number, line_number FROM raw.entry_tariff
                             WHERE hts_number IN (SELECT heading_digits FROM ref.ieepa_ch99))""",
        "ax_ieepa_entries_any": """SELECT COUNT(DISTINCT entry_number) FROM raw.entry_tariff
                                   WHERE hts_number IN (SELECT heading_digits FROM ref.ieepa_ch99)""",
        "ax_ieepa_entries_pos": """SELECT COUNT(*) FROM (SELECT entry_number, SUM(duty_amount) d FROM raw.entry_tariff
                                   WHERE hts_number IN (SELECT heading_digits FROM ref.ieepa_ch99)
                                   GROUP BY 1 HAVING SUM(duty_amount) > 0)""",
        "ax_liquidated": """SELECT COUNT(*) FROM marts.refund_triage WHERE liquidation_status = 'LIQUIDATED'""",
    }
    out = {k: f"{con.execute(v).fetchone()[0]:,}" for k, v in q.items()}
    paths = con.execute("SELECT path_id, COUNT(*), SUM(ieepa_duty) FROM marts.refund_triage GROUP BY 1 ORDER BY 1").fetchall()
    con.close()
    out["ax_path_table"] = "\n".join(["| path_id | entries | IEEPA duty |", "|---|---:|---:|"]
                                     + [f"| {p} | {n:,} | {d:,.2f} |" for p, n, d in paths])
    return out


if __name__ == "__main__":
    main()
