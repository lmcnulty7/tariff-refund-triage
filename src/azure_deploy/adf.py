"""Deploy the ADF definitions in handoff/adf_fabric to the factory, run the pipeline once, record the run.

    python -m azure_deploy.adf deploy --factory F --rg G --sub S --storage ST --sql-server H --database D
    python -m azure_deploy.adf run --factory F --rg G --sub S

deploy: PUT every linked service, dataset, data flow and pipeline (in dependency order) through the ARM REST API
with the project-local Azure CLI (`az rest`), so no ADF CLI extension is needed. The environment-specific values
(storage URL, SQL server, database) are set from the arguments; then each definition is read back from the
factory and written to its file, so the JSON in git is exactly what is deployed.
run: createRun, poll until it finishes, then queryActivityruns; writes outputs/azure_pipeline_run.json.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime, timedelta

from azure_deploy.common import ADF_DIR, az
from common.paths import OUTPUTS

API = "api-version=2018-06-01"
KINDS = [("linkedService", "linkedservices"), ("dataset", "datasets"), ("dataflow", "dataflows"),
         ("pipeline", "pipelines")]
RUN_RECORD = OUTPUTS / "azure_pipeline_run.json"


def _base(a) -> str:
    return (f"https://management.azure.com/subscriptions/{a.sub}/resourceGroups/{a.rg}"
            f"/providers/Microsoft.DataFactory/factories/{a.factory}")


def _rest(method: str, url: str, body: dict | None = None):
    args = ["rest", "--method", method, "--url", url]
    if body is not None:
        args += ["--body", json.dumps(body)]
    return az(*args)


def deploy(a) -> None:
    for folder, kind in KINDS:
        for f in sorted((ADF_DIR / folder).glob("*.json")):
            d = json.loads(f.read_text())
            p = d["properties"]
            if d["name"] == "ls_adls":
                p["typeProperties"]["url"] = f"https://{a.storage}.dfs.core.windows.net/"
            if d["name"] == "ls_azure_sql":
                p["typeProperties"].update(server=a.sql_server, database=a.database)
            url = f"{_base(a)}/{kind}/{d['name']}?{API}"
            _rest("put", url, {"properties": p})
            live = _rest("get", url)
            f.write_text(json.dumps({"name": live["name"], "properties": live["properties"]}, indent=2) + "\n")
            print(f"deployed {kind[:-1]} {d['name']}")


def _activity_record(r: dict) -> dict:
    out = r.get("output") or {}
    rec = {"activity": r["activityName"], "type": r["activityType"], "status": r["status"],
           "duration_s": round((r.get("durationInMs") or 0) / 1000, 1)}
    if r["activityType"] == "Copy":
        sink = ((r.get("input") or {}).get("sink") or {})
        rec.update(table=str(sink.get("preCopyScript", "")).replace("TRUNCATE TABLE ", ""),
                   rows_read=out.get("rowsRead"), rows_copied=out.get("rowsCopied"),
                   diu=out.get("usedDataIntegrationUnits"))
    elif r["activityType"] == "ExecuteDataFlow":
        metrics = (out.get("runStatus") or {}).get("metrics") or {}
        rec["sinks"] = {k: {"rows_written": v.get("rowsWritten"),
                            "sources": {s: x.get("rowsRead") for s, x in (v.get("sources") or {}).items()}}
                        for k, v in metrics.items()}
    elif r["activityType"] == "Lookup":
        rec["first_row"] = out.get("firstRow")
    if r["status"] != "Succeeded":
        rec["error"] = r.get("error")
    return rec


def run(a) -> dict:
    started = datetime.now(UTC)
    run_id = _rest("post", f"{_base(a)}/pipelines/pl_ieepa_refund_triage/createRun?{API}", {})["runId"]
    print(f"run {run_id} started")
    while True:
        time.sleep(30)
        pr = _rest("get", f"{_base(a)}/pipelineruns/{run_id}?{API}")
        print(f"  {datetime.now(UTC):%H:%M:%S} {pr['status']}")
        if pr["status"] not in ("Queued", "InProgress", "Canceling"):
            break
    window = {"lastUpdatedAfter": (started - timedelta(minutes=5)).isoformat(),
              "lastUpdatedBefore": (datetime.now(UTC) + timedelta(minutes=5)).isoformat()}
    acts = _rest("post", f"{_base(a)}/pipelineruns/{run_id}/queryActivityruns?{API}", window)["value"]
    acts.sort(key=lambda r: (r.get("activityRunStart") or "", r["activityName"]))
    rec = {"pipeline": "pl_ieepa_refund_triage", "factory": a.factory, "run_id": run_id,
           "status": pr["status"], "run_start": pr.get("runStart"), "run_end": pr.get("runEnd"),
           "duration_s": round((pr.get("durationInMs") or 0) / 1000, 1), "message": pr.get("message") or "",
           "activities": [_activity_record(r) for r in acts]}
    RUN_RECORD.write_text(json.dumps(rec, indent=2) + "\n")
    print(json.dumps(rec, indent=2)[:6000])
    if pr["status"] != "Succeeded":
        raise SystemExit(f"pipeline run {run_id} {pr['status']}")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["deploy", "run"])
    for k in ("factory", "rg", "sub"):
        ap.add_argument(f"--{k}", required=True)
    for k in ("storage", "sql-server", "database"):
        ap.add_argument(f"--{k}")
    a = ap.parse_args()
    deploy(a) if a.action == "deploy" else run(a)


if __name__ == "__main__":
    main()
