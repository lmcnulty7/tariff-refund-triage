# Tariff Refund Triage: one command rebuilds everything from a clean clone.
#   make all     env, reference data, synthetic data, warehouse, validations, analytics, deliverables, tests
SHELL := /bin/bash
VENV  := .venv
PY    := $(VENV)/bin/python
DOTNET := .dotnet/dotnet
# Azure CLI from the project-local venv (.azcli); the az launcher breaks on the space in this folder's path
AZ    := ./.azcli/bin/python -m azure.cli
export DOTNET_CLI_TELEMETRY_OPTOUT := 1
export DOTNET_NOLOGO := 1
export DOTNET_CLI_HOME := $(CURDIR)/.dotnet/home
export NUGET_PACKAGES := $(CURDIR)/.dotnet/nuget
export PYTHONPATH := src:.

.PHONY: all env fetch synth warehouse validate analytics transpile report exports docs site public deliverables csharp dotnet azure-up azure-pipeline azure-down azure-reconcile test lint app clean

all: env fetch synth warehouse validate analytics transpile deliverables csharp lint test

$(PY):
	@if command -v uv >/dev/null 2>&1; then uv venv $(VENV); else python3 -m venv $(VENV); fi

env: $(PY)
	@if command -v uv >/dev/null 2>&1; then uv pip install --python $(PY) -q -r requirements.txt; \
	else $(PY) -m pip install -q --upgrade pip && $(PY) -m pip install -q -r requirements.txt; fi

fetch:        ## HTS (USITC REST API) and Census trade pulls, cached under data/raw (falls back to cache offline)
	$(PY) -m refdata.fetch_all

synth:        ## seeded synthetic ACE-style entry data plus client ERP tables and defect_log
	$(PY) -m synth.generate

warehouse:    ## DuckDB staging and marts from sql/duckdb
	$(PY) -m warehouse.build

validate:     ## validation suite, exception reports, precision and recall vs defect_log
	$(PY) -m validation.run

analytics:    ## refund triage, drawback, FTA utilization, tariff scenarios
	$(PY) -m analytics.run

transpile:    ## sql/duckdb -> sql/tsql via sqlglot
	$(PY) -m warehouse.transpile

report:       ## static plotly reports in reports/: home, four topic pages, full report
	$(PY) -m deliver.report

exports:      ## Power BI star schema as CSV and parquet
	$(PY) -m deliver.powerbi_export

docs:         ## render README, memo, one-pager and handoff guides with numbers from outputs/metrics.json
	$(PY) -m deliver.render_docs

site:         ## static site for Cloudflare Pages (site/), derived from the reports, with the list downloads
	$(PY) -m deliver.site

deliverables: report exports docs site

public:       ## filtered public snapshot in dist/public (one commit, noreply author); never pushes
	PY="$(PY)" bash scripts/make_public_snapshot.sh

csharp:       ## V03 origin check in C# with LINQ (csharp/OriginCheck); skipped if the .NET SDK is not in ./.dotnet
	@if [ -x "$(DOTNET)" ]; then "$(DOTNET)" run --project csharp/OriginCheck -c Release -- "$(CURDIR)"; \
	else echo "csharp: skipped, no .NET SDK in ./.dotnet (run make dotnet to install .NET 8 locally)"; fi

dotnet:       ## install the .NET 8 SDK into ./.dotnet with Microsoft's dotnet-install.sh (no sudo)
	mkdir -p .dotnet && curl -sSL https://dot.net/v1/dotnet-install.sh -o .dotnet/dotnet-install.sh
	bash .dotnet/dotnet-install.sh --channel 8.0 --install-dir "$(CURDIR)/.dotnet" --no-path

azure-up:     ## create or update the Azure resources (idempotent), load Azure SQL, deploy and run ADF (docs/azure_deployment.md)
	AZ="$(AZ)" bash scripts/azure_up.sh

azure-pipeline: ## trigger the ADF pipeline once, wait, record the run, reconcile (costs a few cents)
	AZ="$(AZ)" bash scripts/azure_up.sh run reconcile

azure-reconcile: ## compare Azure SQL results with outputs/metrics.json -> outputs/azure_reconciliation.csv
	$(PY) -m azure_deploy.reconcile

azure-down:   ## delete the whole resource group (not part of make all)
	AZ="$(AZ)" bash scripts/azure_down.sh

lint:
	$(PY) -m ruff check src app tests

test:
	$(PY) -m pytest

app:
	$(VENV)/bin/streamlit run app/main.py

clean:        ## generated outputs (keeps the tracked Azure run record and reconciliation)
	find outputs -mindepth 1 -maxdepth 1 ! -name 'azure_reconciliation.csv' ! -name 'azure_pipeline_run.json' -exec rm -rf {} +
	rm -rf data/synthetic data/warehouse.duckdb
