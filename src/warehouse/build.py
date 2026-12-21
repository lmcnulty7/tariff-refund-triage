"""Build the DuckDB warehouse: raw (synthetic parquet) -> ref (researched reference data) -> staging -> marts.

SQL lives in sql/duckdb/<layer>/NN_name.sql and runs in file-name order. Python only loads inputs; every
transform is SQL so it can be transpiled to T-SQL (sql/tsql/) for a SQL Server or Fabric warehouse.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import yaml

from common.paths import CONFIG, REFERENCE, SQL_DUCKDB, SYNTH, WAREHOUSE

RAW_TABLES = ["importer", "broker", "part_master", "entry_header", "entry_line", "entry_tariff", "invoices",
              "exports", "defect_log"]
COUNTRIES = {"CA": "Canada", "MX": "Mexico", "CN": "China", "VN": "Vietnam", "DE": "Germany", "JP": "Japan",
             "IN": "India", "KR": "Korea, South", "TW": "Taiwan", "BR": "Brazil", "HK": "Hong Kong"}


def connect(path: Path = WAREHOUSE, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path), read_only=read_only)


def run_sql_dir(con, layer: str) -> list[str]:
    ran = []
    for f in sorted((SQL_DUCKDB / layer).glob("*.sql")):
        con.execute(f.read_text())
        ran.append(f.name)
    return ran


def load_reference(con) -> None:
    rules = yaml.safe_load((CONFIG / "refund_rules.yaml").read_text())
    w = rules["ieepa_collection_window"]
    stack = yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())
    prog = {p["id"]: p for p in stack["programs"]}
    con.execute("CREATE OR REPLACE TABLE ref.params AS SELECT CAST(? AS DATE) AS as_of_date, "
                "CAST(? AS DATE) AS ieepa_start, CAST(? AS DATE) AS ieepa_end, CAST(? AS DATE) AS s122_start, "
                "CAST(? AS DATE) AS s122_end, CAST(? AS DATE) AS s301fl_start, CAST(? AS DATE) AS s301br_start",
                [rules["as_of_date"], w["start"], w["end"], prog["SECTION_122"]["window"]["start"],
                 prog["SECTION_122"]["window"]["end"], prog["SECTION_301_FL"]["window"]["start"],
                 prog["SECTION_301_BR"]["window"]["start"]])
    load_stack_reference(con, stack)
    ieepa = pd.read_csv(REFERENCE / "ieepa_ch99.csv", dtype=str, keep_default_na=False)
    ieepa["heading_digits"] = ieepa.heading.str.replace(".", "", regex=False)
    ieepa["rate_pct"] = pd.to_numeric(ieepa.rate_pct, errors="coerce")
    for c in ("effective_date", "end_date"):
        ieepa[c] = pd.to_datetime(ieepa[c], errors="coerce").dt.date
    # the reference table records end_date as the first day a heading no longer applied
    ieepa["end_date_inclusive"] = ieepa.end_date.map(lambda d: d - pd.Timedelta(days=1) if pd.notna(d) else d)
    con.register("ieepa_df", ieepa)
    con.execute("CREATE OR REPLACE TABLE ref.ieepa_ch99 AS SELECT * FROM ieepa_df")
    sched = pd.read_csv(CONFIG / "ieepa_synth_schedule.csv", dtype=str, keep_default_na=False)
    sched["heading_digits"] = sched.heading.str.replace(".", "", regex=False)
    sched["rate_pct"] = sched.rate_pct.astype(float)
    for c in ("effective_date", "end_date", "usmca_exempt_from"):
        sched[c] = pd.to_datetime(sched[c].replace("", None)).dt.date
    con.register("sched_df", sched)
    con.execute("CREATE OR REPLACE TABLE ref.ieepa_synth_schedule AS SELECT * FROM sched_df")
    hts = pd.read_csv(REFERENCE / "hts_reference.csv", dtype=str, keep_default_na=False)
    hts["general_rate_pct"] = pd.to_numeric(hts.general_rate_pct, errors="coerce")
    hts["usmca_free"] = hts.usmca_free.eq("True")
    con.register("hts_df", hts)
    con.execute("CREATE OR REPLACE TABLE ref.hts AS SELECT * FROM hts_df")
    con.register("country_df", pd.DataFrame({"country_code": list(COUNTRIES), "country_name": list(COUNTRIES.values())}))
    con.execute("CREATE OR REPLACE TABLE ref.country AS SELECT * FROM country_df")


def load_stack_reference(con, stack: dict) -> None:
    """Duty stack reference for SQL: every heading with its program, product scope, and the forced-labor rule
    per country (so the checks need no Python)."""
    ch99 = pd.read_csv(REFERENCE / "stack_ch99.csv", dtype=str, keep_default_na=False)
    ch99["heading_digits"] = ch99.heading.str.replace(".", "", regex=False)
    ch99["rate_pct"] = ch99.rate_pct.astype(float)
    con.register("stack_ch99_df", ch99[["heading", "heading_digits", "program", "kind", "countries", "rate_pct",
                                         "effective_date", "end_date", "source_url", "confidence"]])
    con.execute("CREATE OR REPLACE TABLE ref.stack_ch99 AS SELECT * FROM stack_ch99_df")
    scope = pd.read_csv(REFERENCE / "stack_scope.csv", dtype=str, keep_default_na=False)
    for c in ("exempt_s122", "exempt_s301_fl", "exempt_s301_br", "on_auto_parts_list"):
        scope[c] = scope[c].eq("True")
    scope["s232_from"] = pd.to_datetime(scope.s232_from.replace("", None)).dt.date
    con.register("stack_scope_df", scope[["hts10", "s232_group", "s232_from", "exempt_s122", "exempt_s301_fl",
                                           "exempt_s301_br"]])
    con.execute("CREATE OR REPLACE TABLE ref.stack_scope AS SELECT * FROM stack_scope_df")
    fl = next(p for p in stack["programs"] if p["id"] == "SECTION_301_FL")
    rows = [{"country_code": iso, "tier": "FLAT", "rate_pct": float(t["rate_pct"]), "cap_pct": None, "heading": h}
            for t in fl["tiers"].values() for iso, h in t["headings"].items()]
    for cap in fl["all_in_caps"]:
        for iso in (stack["eu_member_states"] if cap["countries"] == "EU" else cap["countries"]):
            rows.append({"country_code": iso, "tier": "CAP", "rate_pct": None, "cap_pct": float(cap["cap_pct"]),
                         "heading": cap["heading_below"]})
    con.register("fl_country_df", pd.DataFrame(rows).sort_values("country_code"))
    con.execute("CREATE OR REPLACE TABLE ref.stack_fl_country AS SELECT * FROM fl_country_df")


def build(path: Path = WAREHOUSE) -> dict:
    path.unlink(missing_ok=True)
    con = connect(path)
    for schema in ("raw", "ref", "staging", "marts"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    for t in RAW_TABLES:
        con.execute(f"CREATE OR REPLACE TABLE raw.{t} AS SELECT * FROM read_parquet(?)", [str(SYNTH / f"{t}.parquet")])
    load_reference(con)
    ran = run_sql_dir(con, "10_staging") + run_sql_dir(con, "20_marts")
    counts = {r[0]: r[1] for r in con.execute(
        "SELECT schema_name || '.' || table_name, estimated_size FROM duckdb_tables() "
        "WHERE schema_name IN ('staging', 'marts') ORDER BY 1").fetchall()}
    con.close()
    return {"sql_files": ran, "tables": counts}


if __name__ == "__main__":
    out = build()
    for k, v in out["tables"].items():
        print(f"{k:40s} {v:>8,d}")
