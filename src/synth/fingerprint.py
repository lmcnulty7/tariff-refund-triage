"""Fingerprint of the round 1 data (entries dated up to config `end_date`), to prove later rounds did not move it.

Round 2 appends a second date segment and adds duty rows for new programs. Everything that existed before must
stay byte-identical: every entry line, every base, China Section 301 and IEEPA tariff row, every invoice, part,
export and protest. What may change, and is left out of the fingerprint: rows for the new programs, the header
duty total of entries that gained such rows, tariff sequence numbers, and defect ids (the log is numbered in
generation order, and new defect types interleave).

    python -m synth.fingerprint --write     # record the current data in tests/fixtures/round1_fingerprint.json
"""
from __future__ import annotations

import hashlib
import json
import sys

import pandas as pd
import yaml

from common.paths import CONFIG, ROOT, SYNTH

FIXTURE = ROOT / "tests" / "fixtures" / "round1_fingerprint.json"
# Chapter 99 subheadings of programs that did not exist in round 1 (Section 122, 2026 Section 301, Section 232)
NEW_PROGRAM_PREFIXES = ("990303", "990305", "990306", "990382", "990394")
ROUND1_HEADER_COLUMNS = ["entry_number", "entry_type", "importer_id", "importer_number", "filer_code", "entry_date",
                         "entry_summary_date", "port_code", "mode_of_transport", "country_of_export",
                         "liquidation_status", "liquidation_date", "extension_flag", "protest_filed", "protest_date",
                         "header_total_entered_value", "mpf_amount"]   # header_total_duty: see the module docstring
ROUND1_EXPORT_COLUMNS = ["export_id", "importer_id", "export_date", "part_number", "schedule_b", "destination_country",
                         "quantity", "unit_value", "export_value", "itn"]   # the lot reference came later (D090)
ROUND1_DEFECTS = ("MULTI_HTS_PART", "NEAR_DUP_PART", "MISSING_MID", "ORIGIN_MISMATCH", "DUPLICATE_LINE",
                  "VALUE_MISMATCH", "CH99_MISSING", "CH99_OUT_OF_WINDOW", "USMCA_NO_SPI")


def _hash(df: pd.DataFrame, sort: list[str]) -> str:
    df = df.sort_values(sort, kind="mergesort").reset_index(drop=True)
    return hashlib.sha256(df.to_csv(index=False, date_format="%Y-%m-%d").encode()).hexdigest()


def compute(tables: dict[str, pd.DataFrame] | None = None, export_rows: int | None = None) -> dict:
    """export_rows: how many exports round 1 produced (from the fixture). Export ids are numbered in generation
    order and later segments continue the count, so the first export_rows ids are the round 1 exports."""
    t = tables or {n: pd.read_parquet(SYNTH / f"{n}.parquet") for n in
                   ("entry_header", "entry_line", "entry_tariff", "invoices", "part_master", "exports", "defect_log")}
    end = pd.Timestamp(yaml.safe_load((CONFIG / "synth.yaml").read_text())["end_date"])
    eh = t["entry_header"]
    eh = eh[pd.to_datetime(eh.entry_date) <= end]
    keep = set(eh.entry_number)
    el = t["entry_line"][t["entry_line"].entry_number.isin(keep)]
    et = t["entry_tariff"]
    et = et[et.entry_number.isin(keep) & ~et.hts_number.str.startswith(NEW_PROGRAM_PREFIXES)]
    inv = t["invoices"][t["invoices"].invoice_number.isin(set(el.invoice_number))]
    ex = t["exports"]
    if export_rows is not None:
        ex = ex[ex.export_id.str[2:].astype(int) <= export_rows]
    dl = t["defect_log"]
    dl = dl[dl.defect_type.isin(ROUND1_DEFECTS) & (dl.entry_number.isin(keep) | dl.entry_number.isna())]
    ieepa = et[et.hts_number.str.startswith(("990301", "990302"))]
    return {
        "round1_end_date": str(end.date()), "entries": int(len(eh)), "lines": int(len(el)),
        "tariff_rows": int(len(et)), "export_rows": int(len(ex)), "protests": int(eh.protest_filed.sum()),
        "ieepa_duty_filed": round(float(ieepa.duty_amount.sum()), 2),
        "entry_header": _hash(eh[ROUND1_HEADER_COLUMNS], ["entry_number"]),
        "entry_line": _hash(el, ["entry_number", "line_number"]),
        "entry_tariff": _hash(et[["entry_number", "line_number", "hts_number", "rate_pct", "duty_amount"]],
                              ["entry_number", "line_number", "hts_number"]),
        "invoices": _hash(inv, ["invoice_number", "invoice_line"]),
        "part_master": _hash(t["part_master"], ["importer_id", "part_number"]),
        "exports": _hash(ex[ROUND1_EXPORT_COLUMNS], ["export_id"]),
        "defect_log": _hash(dl.drop(columns=["defect_id"]), ["defect_type", "importer_id", "entry_number",
                                                             "line_number", "part_number"]),
    }


if __name__ == "__main__":
    fp = compute()
    if "--write" in sys.argv:
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(json.dumps(fp, indent=1) + "\n")
        print(f"wrote {FIXTURE.relative_to(ROOT)}")
    print(json.dumps(fp, indent=1))
