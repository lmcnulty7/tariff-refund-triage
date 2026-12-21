# Fabric lakehouse layout (reference, not deployed)

This layout is a reference design only. The Azure Data Factory, ADLS Gen2 and Azure SQL version of the same pipeline is deployed (see [README.md](README.md)); Fabric was not deployed because it needs a work or school account and a Fabric capacity.

Workspace `trade-analytics-dev`, lakehouse `lh_trade`. Synthetic data only in this project.

```
lh_trade/
  Files/
    landing/ace/entry_summary/YYYY-MM-DD/   entry_header.csv, entry_line.csv, entry_tariff.csv (ACE ES-003 style)
    landing/erp/                            part_master.csv, invoices.csv, exports.csv
    reference/                              ieepa_ch99.csv, hts_reference.csv, refund_rules.yaml
  Tables/
    bronze_entry_header, bronze_entry_line, bronze_entry_tariff, bronze_part_master, bronze_invoices, bronze_exports
    silver_entry_header, silver_entry_line, silver_entry_tariff      typed, deduplicated, IEEPA flag joined
    silver_dq_exceptions                                              one row per exception, check_id
    gold_fact_entry_line, gold_fact_tariff_line, gold_fact_refund     star schema facts (same columns as exports/powerbi)
    gold_dim_importer, gold_dim_entry, gold_dim_date, gold_dim_hts, gold_dim_country, gold_dim_part, gold_dim_recovery_path
```

| step | Fabric item | logic source in this repo |
|---|---|---|
| ingest | Data pipeline: Copy activity, schedule weekly (liquidations post on Fridays) | `src/warehouse/build.py` raw load |
| bronze to silver | Notebook (PySpark) or Warehouse T-SQL | `sql/duckdb/10_staging/*.sql` |
| validation | Notebook | `sql/duckdb/30_validation/*.sql`, `src/validation/fuzzy_parts.py` |
| silver to gold | Notebook | `sql/duckdb/20_marts/*.sql`, `src/analytics/refund_triage.py` |
| semantic model | Direct Lake on gold tables | `handoff/powerbi_build_guide.md` (relationships and DAX) |
| approvals | Power Automate on the gold refund table export | `handoff/power_automate_guide.md` |

Design notes: partition `bronze_entry_*` by entry month; keep `refund_rules.yaml` in `Files/reference` and load it into a `silver_refund_rules` table so the rules stay data, not code; set `as_of_date` as a pipeline parameter so a rerun for a past date reproduces a past action list.
