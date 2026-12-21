"""Fetch all reference data (live with cache fallback) and log what came from where.

1. HTSUS 10-digit lines for the headings the synthetic importers use (USITC HTS REST API).
2. US imports by HS chapter and partner (Census API if CENSUS_API_KEY is set, else UN Comtrade preview).
3. Verification that every heading in data/reference/ieepa_ch99.csv and config/ieepa_synth_schedule.csv is a
   live HTS Chapter 99 heading (USITC exportList 9903.01 to 9903.03).
"""
from __future__ import annotations

import json

import pandas as pd

from common.http import fetch_json, now_iso
from common.paths import CONFIG, RAW, REFERENCE
from refdata import hts, stack_headings, stack_scope, trade_flows


def verify_ch99() -> tuple[pd.DataFrame, str]:
    rows, status = fetch_json(hts.API, RAW / "hts" / "9903_01_to_9903_03.json",
                              params={"from": "9903.01", "to": "9903.03", "format": "JSON", "styles": "false"})
    live = {r["htsno"].strip() for r in rows if r.get("htsno")}
    ref = pd.read_csv(REFERENCE / "ieepa_ch99.csv", dtype=str, keep_default_na=False)
    sched = pd.read_csv(CONFIG / "ieepa_synth_schedule.csv", dtype=str, keep_default_na=False)
    used = (set(ref.heading) | set(sched.heading) | set(sched.heading_if_base_at_or_above)) - {""}
    out = pd.DataFrame({"heading": sorted(used)})
    out["in_live_hts"] = out.heading.isin(live)
    out["in_reference_table"] = out.heading.isin(set(ref.heading))
    out.to_csv(REFERENCE / "ieepa_ch99_verification.csv", index=False)
    return out, status


def main() -> dict:
    log = {"run_at": now_iso()}
    h, s = hts.build_reference()
    log["hts"] = {"rows": len(h), "status": s}
    t, s = trade_flows.build_reference()
    log["trade_flows"] = {"rows": len(t), "status": s}
    v, s = verify_ch99()
    log["ch99_verification"] = {"headings": len(v), "in_live_hts": int(v.in_live_hts.sum()), "status": s}
    # 2026 tariff stack reference tables, built offline from the cached CBP lists (data/raw/tariff_stack/)
    sc, hd = stack_scope.build(), stack_headings.build()
    log["tariff_stack"] = {"scope_codes": len(sc), "headings": len(hd),
                           "headings_found_in_cached_source": int((hd.found_in != "").sum())}
    (RAW / "fetch_log.json").write_text(json.dumps(log, indent=1))
    print(json.dumps({k: (v if k == "run_at" else {kk: vv for kk, vv in v.items() if kk != "status"})
                      for k, v in log.items()}, indent=1))
    return log


if __name__ == "__main__":
    main()
