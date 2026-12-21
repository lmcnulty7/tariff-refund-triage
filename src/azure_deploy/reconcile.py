"""Reconcile Azure SQL against the local run: outputs/metrics.json is the reference, nothing is recomputed locally.

Checks (each must match exactly; money to the cent, counts to the unit):
  - T-SQL build (scripts/azure_up.sh sqlbuild, or the ADF stored procedure): entries, lines, total duty, IEEPA
    entries and duty, entries and duty per recovery path and per route, the within-90-days deadline total, and
    exceptions per validation check (V10 is Python only, so it is excluded);
  - ADF data flow output marts.adf_ieepa_line_duty, when it has rows: line count and IEEPA duty.
Writes outputs/azure_reconciliation.csv (tracked in git, since make all cannot rebuild it without Azure).
"""
from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from azure_deploy.common import connect
from common.paths import OUTPUTS

OUT = OUTPUTS / "azure_reconciliation.csv"


def _money(x) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _row(check, metric, local, azure, money=False):
    lv, av = (_money(local), _money(azure)) if money else (int(local), int(azure))
    return {"check": check, "metric": metric, "local_metrics_json": str(lv), "azure_sql": str(av),
            "difference": str(av - lv), "match": lv == av}


def collect(cur) -> list[dict]:
    m = json.loads((OUTPUTS / "metrics.json").read_text())
    h, a = m["headline"], m["analytics"]
    q = lambda sql: (cur.execute(sql), cur.fetchall())[1]  # noqa: E731
    rows = []
    n_entries, total_duty = q("SELECT COUNT(*), SUM(line_total_duty) FROM marts.fct_entry")[0]
    rows += [_row("t-sql build", "entries", h["entries"], n_entries),
             _row("t-sql build", "entry lines", h["lines"], q("SELECT COUNT(*) FROM marts.fct_entry_line")[0][0]),
             _row("t-sql build", "total duty", h["total_duty"], total_duty, money=True)]
    n, duty = q("SELECT COUNT(*), SUM(ieepa_duty) FROM marts.refund_triage")[0]
    rows += [_row("t-sql build", "IEEPA entries", h["ieepa_entries"], n),
             _row("t-sql build", "IEEPA duty total", h["ieepa_duty_total"], duty, money=True),
             _row("t-sql build", "IEEPA lines (duty > 0)", h["ieepa_lines"],
                  q("SELECT COUNT(*) FROM marts.fct_entry_line WHERE ieepa_duty > 0")[0][0])]
    n, duty = q("SELECT COUNT(*), COALESCE(SUM(ieepa_duty), 0) FROM marts.refund_triage "
                "WHERE days_remaining BETWEEN 0 AND 90")[0]
    rows += [_row("t-sql build", "deadline within 90 days: entries", h["urgent_90d_entries"], n),
             _row("t-sql build", "deadline within 90 days: IEEPA duty", h["urgent_90d_duty"], duty, money=True)]
    az_path = {p: (n, d) for p, n, d in q("SELECT path_id, COUNT(*), SUM(ieepa_duty) FROM marts.refund_triage "
                                          "GROUP BY path_id")}
    for p in sorted(a["ieepa_by_path"], key=lambda r: r["path_id"]):
        n, d = az_path.pop(p["path_id"], (0, 0))
        rows += [_row("t-sql build", f"entries: {p['path_id']}", p["entries"], n),
                 _row("t-sql build", f"IEEPA duty: {p['path_id']}", p["ieepa_duty"], d, money=True)]
    for p, (n, _d) in az_path.items():  # a path Azure produced that the local run did not
        rows.append(_row("t-sql build", f"entries: {p}", 0, n))
    az_route = {r: (n, d) for r, n, d in q("SELECT route, COUNT(*), SUM(ieepa_duty) FROM marts.refund_triage "
                                           "GROUP BY route")}
    for r in sorted(a["ieepa_by_route"], key=lambda r: r["route"]):
        n, d = az_route.get(r["route"], (0, 0))
        rows += [_row("t-sql build", f"entries: {r['route']}", r["entries"], n),
                 _row("t-sql build", f"IEEPA duty: {r['route']}", r["ieepa_duty"], d, money=True)]
    az_exc = dict(q("SELECT check_id, COUNT(*) FROM marts.dq_exceptions GROUP BY check_id"))
    for check, n in sorted(m["validation"]["exceptions_by_check"].items()):
        if check != "V10_NEAR_DUP_PART":
            rows.append(_row("t-sql build", f"exceptions: {check}", n, az_exc.get(check, 0)))
    n, duty = q("SELECT COUNT(*), COALESCE(SUM(ieepa_duty), 0) FROM marts.adf_ieepa_line_duty")[0]
    if n:
        rows += [_row("adf data flow", "IEEPA lines (duty > 0)", h["ieepa_lines"], n),
                 _row("adf data flow", "IEEPA duty total", h["ieepa_duty_total"], duty, money=True)]
    return rows


def main() -> pd.DataFrame:
    conn = connect()
    df = pd.DataFrame(collect(conn.cursor()))
    conn.close()
    df.to_csv(OUT, index=False)
    print(df.to_string(index=False))
    bad = df[~df.match]
    print(f"\n{len(df) - len(bad)} of {len(df)} checks match exactly -> {OUT}")
    if len(bad):
        raise SystemExit(f"{len(bad)} reconciliation checks differ")
    return df


if __name__ == "__main__":
    main()
