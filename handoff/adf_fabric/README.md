# Azure Data Factory (deployed) and Fabric (reference)

> **Dated record.** These definitions are what was deployed and run on 2026-11-23 against the 2026-11-22 dataset. The deployment has since been deleted; the figures quoted here are from that run.

**The ADF definitions here are deployed and have run.** They are the JSON read back from factory `adf-trt-460db6` after deployment, in the folder layout ADF Git integration uses. Pipeline run `f8f683c3-276a-4eb9-b463-92e057a2d086` succeeded on 2026-11-23 in 265 seconds, and its output reconciles exactly to the local run (`outputs/azure_pipeline_run.json`, `outputs/azure_reconciliation.csv`). Architecture, costs and a demo script: [../../docs/azure_deployment.md](../../docs/azure_deployment.md). All entry-level data is synthetic.

**Fabric is not deployed.** `fabric_lakehouse_layout.md` stays a reference layout (Fabric needs a work or school account and a Fabric capacity, so it was out of scope for this deployment).

| file | what it is |
|---|---|
| `linkedService/ls_adls.json` | ADLS Gen2 account `sttrt460db6`; no credential, so ADF uses its system-assigned managed identity (Storage Blob Data Contributor) |
| `linkedService/ls_azure_sql.json` | Azure SQL database `sqldb-tariff-refund`; `authenticationType: SystemAssignedManagedIdentity` (a contained database user) |
| `dataset/ds_raw_csv.json` | any CSV in the `raw` container, folder and file as parameters; empty field read as NULL |
| `dataset/ds_sql_table.json` | any Azure SQL table, schema and table as parameters |
| `dataflow/df_ieepa_line_duty.json` | mapping data flow: IEEPA duty per entry line from `raw.entry_tariff` and `raw.ieepa_ch99` into `marts.adf_ieepa_line_duty` |
| `pipeline/pl_ieepa_refund_triage.json` | ForEach of 11 Copy activities (CSV to `raw.*`), then in parallel the stored procedure `marts.usp_build_marts` (transpiled T-SQL: ref, staging, marts, validation, triage, analytics) and the data flow, then a Lookup that reads the totals |
| `fabric_lakehouse_layout.md` | the same flow as a Fabric lakehouse (bronze, silver, gold) with a Direct Lake semantic model; reference only |

## Redeploy or rerun

```bash
make azure-up        # scripts/azure_up.sh: create what is missing, reload Azure SQL, redeploy these definitions
make azure-pipeline  # trigger the pipeline once, wait, write the run record, reconcile (a few cents)
```

Deployment puts each file through the ARM REST API (`az rest`), then reads the definition back from the factory and overwrites the file, so what is in git is what runs. The storage URL and SQL server are set from the current deployment's names.

## Mapping from this repo

| local | Azure |
|---|---|
| `make synth`, `data/synthetic/*.parquet` | CSVs in the `raw` container (`src/azure_deploy/prepare.py`) |
| `warehouse/build.py` raw load | Copy activities into all-text `raw.*` tables |
| `warehouse/build.py` reference load (pandas) | `sql/tsql_overrides/05_ref_from_raw.sql` inside the procedure |
| `sql/duckdb/10_staging` to `40_analytics` | `sql/tsql/` (with `sql/tsql_overrides/`) inside `marts.usp_build_marts` |
| `analytics/refund_triage.py` (Python rules) | `sql/tsql/35_triage/01_refund_triage.sql`, rendered from the same YAML |
| `marts.fct_entry_line.ieepa_duty` | the data flow's `marts.adf_ieepa_line_duty` (15,458 lines, reconciled) |
| `validation/run.py` V10 (rapidfuzz) | not ported: fuzzy matching stays in Python |

## Not done

No trigger (the pipeline runs on demand, which keeps cost near zero), no CI/CD (ARM or Bicep export, Git integration), no alerts on failed runs. The refund rules are rendered into SQL at build time; a production version would load `refund_rules.yaml` into a rules table so a rule change needs no redeploy.
