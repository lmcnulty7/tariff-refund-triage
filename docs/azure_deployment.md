# Azure deployment

> **Dated record.** This page describes the deployment and run of 2026-11-23 on the dataset with analysis date 2026-11-22 (git tag `v1-2026-11-22`). The figures below matched that dataset exactly. The data and rules have changed since (DECISIONS.md D079 to D081) and the Azure resources were deleted before the repository was published; `make azure-up` recreates them.

**The pipeline runs on Azure and gives the same answer as the local run, to the cent.** The ADF pipeline loaded 11 files from ADLS Gen2 into Azure SQL, rebuilt the warehouse with the transpiled T-SQL, and computed IEEPA duty per line in a mapping data flow: 15,458 lines and $79,209,927.04, the same as `outputs/metrics.json`. All 41 reconciled figures match exactly. Estimated spend: about $0.45 of the $200 free credit. All entry-level data is synthetic.

## Architecture

```
 data/synthetic/*.parquet ─┐  azure_deploy/prepare.py
 data/reference/*.csv ─────┴─> CSV ──(az storage, Entra ID)──> ADLS Gen2  sttrt460db6 / raw
                                                                   │
                     ADF  adf-trt-460db6  (system-assigned managed identity)
                     pipeline pl_ieepa_refund_triage               │
                       1. ForEach: 11 x Copy  CSV ─────────────────┴──> Azure SQL raw.*  (all text)
                       2a. Stored procedure marts.usp_build_marts:    raw -> ref -> staging -> marts
                           (transpiled sql/tsql + sql/tsql_overrides)     -> validation -> triage -> analytics
                       2b. Data flow df_ieepa_line_duty:               raw -> marts.adf_ieepa_line_duty
                       3. Lookup: totals into the run record
                                                                   │
                     Azure SQL Database  sql-trt-460db6-westus3 / sqldb-tariff-refund (free offer)
                                                                   │
                     azure_deploy/reconcile.py  vs  outputs/metrics.json  ->  outputs/azure_reconciliation.csv
```

ADF reaches Storage and SQL with its managed identity: an Azure role (Storage Blob Data Contributor) on the storage account, which accepts no shared keys, and a contained database user. No key or password exists in ADF or in git.

## Resources

Subscription "Azure subscription 1" (free account). Everything is in one resource group; nothing outside it was created or changed, apart from registering the Storage, SQL and Data Factory resource providers (a subscription setting with no cost).

| resource | name | region | notes |
|---|---|---|---|
| resource group | `rg-tariff-refund-triage` | westus2 | tag `project=tariff-refund-triage` on every resource |
| budget | `budget-tariff-refund-triage` | | $10 a month on the group; email at 50% and 100% actual, 100% forecast |
| storage account | `sttrt460db6` | westus2 | ADLS Gen2 (hierarchical namespace), Standard LRS, TLS 1.2, no public blob access, shared keys disabled; containers `raw` and `curated` |
| SQL server | `sql-trt-460db6-westus3` | westus3 | westus2 refused new SQL servers (`RegionDoesNotAllowProvisioning`, DECISIONS.md D048); Entra admin is the deploying account; firewall: Azure services plus the deploying machine's IP |
| SQL database | `sqldb-tariff-refund` | westus3 | free offer, serverless GP_S_Gen5_2, auto-pause after 60 minutes, pauses (does not bill) when the monthly free allowance is used |
| data factory | `adf-trt-460db6` | westus2 | system-assigned managed identity; definitions in `handoff/adf_fabric/` |

Name suffix `460db6` is the first six hex characters of the SHA-256 of the subscription id, so a rerun finds the same names.

## How to rerun

```bash
make azure-up        # scripts/azure_up.sh: create what is missing, upload, build Azure SQL, deploy ADF, reconcile
make azure-pipeline  # trigger the pipeline once, wait, write outputs/azure_pipeline_run.json, reconcile
make azure-reconcile # only the comparison with outputs/metrics.json
make azure-down      # delete the resource group and everything in it (asks for the group name first)
```

Single steps: `bash scripts/azure_up.sh sql adf` (steps: providers, group, budget, storage, upload, sql, sqlbuild, adf, deploy, run, reconcile). Prerequisites: the project-local Azure CLI in `.azcli/` (logged in), `.venv` from `make all`; the script installs `requirements-azure.txt` (pymssql). The az launcher breaks on the space in this folder's path, so everything calls `./.azcli/bin/python -m azure.cli`. The generated SQL admin password is in `.env` (gitignored); losing `.env` is harmless, the next run generates a new password and sets it on the server.

## Pipeline run record

Run `f8f683c3-276a-4eb9-b463-92e057a2d086`, 2026-11-23 03:59:44 to 04:04:09 UTC, **Succeeded in 265 seconds**. Full record: `outputs/azure_pipeline_run.json`.

| activity | type | status | seconds | rows |
|---|---|---|---:|---|
| Load raw files | ForEach (11 Copy, parallel) | Succeeded | 43 | see below |
| Build staging and marts | Stored procedure | Succeeded | 30 | rebuilds ref, staging and marts (validation, triage, analytics included) |
| IEEPA line duty data flow | Data flow, 8 general-purpose cores | Succeeded | 192 | read 86,064 tariff rows and 171 reference rows, wrote 15,458 lines |
| Read results for reconciliation | Lookup | Succeeded | 20 | 15,458 lines, $79,209,927.04; triage 3,808 entries, $79,209,927.04; due within 90 days $26,150,093.65 |

Copy activities (2 DIUs each; rows read = rows written = rows in the file):

| raw table | rows | raw table | rows |
|---|---:|---|---:|
| entry_tariff | 86,064 | hts_reference | 1,756 |
| entry_line | 50,009 | part_master | 510 |
| invoices | 49,713 | ieepa_ch99 | 171 |
| entry_header | 10,139 | ieepa_synth_schedule | 21 |
| exports | 2,661 | country | 11 |
| importer | 3 | | |

The first run (`15b301fe-fc96-40f8-ba6a-54331471bceb`) failed after 211 seconds: all copies and the procedure succeeded, but the data flow sink stopped with `DF-Executor-InvalidOutputColumns` ("The result has 0 output columns"). The sink's dataset is parameterized and has no fixed schema, and the sink had schema drift off with an explicit column map, so it saw no columns. The fix lets the sink map incoming columns by name (DECISIONS.md D055). That record is in `outputs/azure/pipeline_run_1_failed.json` (not tracked).

## Reconciliation

`outputs/azure_reconciliation.csv`, 41 of 41 exact. The local side is read from `outputs/metrics.json`, not recomputed. Money is compared to the cent, counts exactly.

| figure | local and Azure |
|---|---:|
| entries / entry lines | 10,139 / 50,009 |
| total duty | $190,496,458.20 |
| IEEPA entries / lines with IEEPA duty | 3,808 / 15,458 |
| IEEPA duty (T-SQL triage and ADF data flow) | $79,209,927.04 |
| deadline within 90 days | 1,275 entries, $26,150,093.65 |
| Claim in CAPE / File protest / File at CIT / Review filing first | 2,246 / 515 / 870 / 177 entries |
| all seven recovery paths | entries and duty each match (14 figures) |
| validation exceptions, V01 to V09 | each check matches (9 figures); V10 is Python fuzzy matching and does not run in SQL |

How the logic stayed identical: the T-SQL is transpiled from the same DuckDB SQL; the triage rules are rendered into SQL from the same `refund_rules.yaml`, and a local test proves that SQL agrees with the Python engine on all 3,808 entries before Azure is involved.

## T-SQL that parsed but did not run

The transpile step already had a parse test; running the output on Azure SQL found what a parse cannot. Details and fixes in DECISIONS.md D050.

| construct from sqlglot | Azure SQL error | fix |
|---|---|---|
| `SELECT * INTO t` for `CREATE OR REPLACE TABLE` | Msg 2714, object already exists (on any rerun) | `DROP TABLE IF EXISTS` first (transpile step) |
| `CREATE OR ALTER TABLE` | Msg 156 | `DROP` plus `CREATE TABLE` (transpile step) |
| `THEN (1 = 1) ELSE (1 = 0)` | Msg 102 | `CAST(1 AS BIT)` (transpile step) |
| `date + INTERVAL '80' DAY` | Msg 102 | `DATEADD(DAY, 80, date)` (transpile step) |
| `GENERATE_SERIES(date, date, INTERVAL '1' DAY)` | Msg 102 | integer series plus `DATEADD` (`sql/tsql_overrides/20_marts/05_dim_date.sql`) |
| `DATEPART(ISODOW, d)` | Msg 155 | day count from Monday 1900-01-01 (same override) |
| `STRING_AGG(DISTINCT ...)` | Msg 102 (sqlglot dropped DISTINCT instead) | de-duplicate first (`sql/tsql_overrides/30_validation/06_ch99_missing.sql`) |

## Cost controls and spend

Target under $5 of the $200 credit (which expires 30 days after sign-up). Estimated spend so far about **$0.45**, from list prices (Azure Retail Prices API, westus2, 2026-11-23) and the two runs' durations. Cost Management lags by up to a day; check the group's Cost analysis page for the billed figure.

| item | basis | estimate |
|---|---|---:|
| Data flow | 8 vCores x about 364 s over two runs x $0.25725 per vCore-hour | $0.21 |
| Copy | 22 copies x 2 DIUs x 1 billed minute x $0.25 per DIU-hour | $0.18 |
| Orchestration | about 29 activity runs x $1 per 1,000 | $0.03 |
| Azure SQL | free offer (pauses rather than bills at the monthly limit) | $0.00 |
| Storage | about 15 MB plus a few hundred transactions | < $0.01 |
| **Total** | | **about $0.45** |

Controls: one resource group with a $10 monthly budget and email alerts; Azure SQL free offer with auto-pause; no trigger and no always-on compute (the data flow cluster exists only during a run, time to live 0); no data flow debug session was ever started; copies at the minimum 2 DIUs; two pipeline runs in total. Left running, the deployment costs a few cents a month for storage plus $0.80 for each month without a pipeline run (ADF's inactive-pipeline charge). `make azure-down` deletes it all.

## Demo script (about five minutes)

1. **Resource group** (portal, search "rg-tariff-refund-triage"): storage account, SQL server and database, data factory, all tagged, and Cost Management > Budgets for the $10 budget. Say: one group, one delete.
2. **Storage account** `sttrt460db6` > Storage browser > Blob containers > `raw`: the `synthetic/` and `reference/` CSVs. Settings > Configuration shows "Allow storage account key access: Disabled"; Access control (IAM) shows the factory's identity as Storage Blob Data Contributor.
3. **Data factory** `adf-trt-460db6` > Launch studio (adf.azure.com):
   - Author > Pipelines > `pl_ieepa_refund_triage`: the ForEach, the stored procedure and data flow in parallel, the Lookup. Open the data flow to walk the graph (source, derive, aggregate, join, aggregate, filter, sink).
   - Monitor > Pipeline runs: run `f8f683c3...`, activity durations, a Copy's rows read and written, the data flow's per-stage row counts, the Lookup's output totals. Show the failed first run too and explain the sink fix.
   - Manage > Linked services: `ls_azure_sql` uses "System-assigned managed identity", no password field.
4. **SQL database** `sqldb-tariff-refund` > Query editor (sign in with Entra ID), then run:
   ```sql
   SELECT route, COUNT(*) AS entries, SUM(ieepa_duty) AS ieepa_duty FROM marts.refund_triage GROUP BY route;
   SELECT TOP 10 action_rank, entry_number, path_id, ieepa_duty, days_remaining FROM marts.refund_action_rank ORDER BY action_rank;
   ```
   Then Overview > Compute + storage shows the free offer and auto-pause. If the database is paused, the first query takes about a minute to resume it.
5. **Back in the repo**: `outputs/azure_reconciliation.csv` (41 of 41) and `handoff/adf_fabric/` (the deployed JSON).

Fabric is not deployed: `handoff/adf_fabric/fabric_lakehouse_layout.md` is a reference layout only.
