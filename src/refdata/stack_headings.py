"""Every Chapter 99 heading the tariff stack uses, with where it was verified.

Walks config/tariff_stack.yaml and writes data/reference/stack_ch99.csv: one row per heading with its
program, kind (duty, capped duty, zero-duty cap heading, exemption), countries, rate, dates, source URL and
confidence. Each heading is then looked up in the cached primary documents for its program
(data/raw/tariff_stack/); `found_in` names the first file that contains it. The live HTS could not be
queried on 2026-12-20 (HTTP 403), so `in_live_hts` is "not_checked" for all rows (DECISIONS.md D074).
"""
from __future__ import annotations

import re

import pandas as pd
import yaml

from common.paths import CONFIG, RAW, REFERENCE

CACHE = RAW / "tariff_stack"
# cached documents to search, per program
DOCS = {
    "SECTION_122": ["csms_67844987_s122.html", "text/s122_annex1.txt"],
    "SECTION_301_BR": ["csms_69302472_s301_brazil.html", "text/s301_brazil_hts_list.txt"],
    "SECTION_301_FL": ["csms_69326983_s301fl.html", "text/fl_hts_list.txt"],
    "SECTION_232_AUTO_PARTS": ["csms_64913145_s232_autoparts.html", "csms_66242844_japan.html",
                               "csms_66336270_eu.html", "csms_66987366_korea.html"],
    "SECTION_232_METALS": ["csms_68855869_s232_metals_adj.html", "csms_68253075_s232_metals.html"],
    "SECTION_301_CN": [],  # verified in round 1 (DECISIONS.md D013); not re-fetched
}


def _clean(text: str) -> str:
    """Strip tags and the stray spaces CBP's HTML puts inside numbers ("9903. 05 . 01")."""
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"(?<=\d)\s*\.\s*(?=\d)", ".", text)


def found_in(heading: str, program: str, cache: dict[str, str]) -> str:
    for name in DOCS.get(program, []):
        if name not in cache:
            cache[name] = _clean((CACHE / name).read_text(errors="replace"))
        if re.search(rf"(?<![\d.]){re.escape(heading)}(?!\d)", cache[name]):
            return name
    return ""


def _countries(c, eu) -> str:
    if c == "ALL":
        return "ALL"
    if c == "EU":
        return "EU:" + ";".join(eu)
    return ";".join(c)


def rows_from_config(cfg: dict) -> list[dict]:
    eu, out = cfg["eu_member_states"], []

    def add(program, heading, kind, countries, rate, window, src, conf, note=""):
        out.append({"heading": heading, "program": program, "kind": kind, "countries": countries,
                    "rate_pct": rate, "effective_date": window.get("start") or "", "end_date": window.get("end") or "",
                    "source_url": src, "confidence": conf, "note": note})

    def caps(program, items, window, src, conf):
        for c in items:
            cs, s = _countries(c["countries"], eu), c.get("source_url", src)
            add(program, c["heading_below"], "CAPPED_DUTY", cs, c["cap_pct"], window, s, conf,
                "additional duty = cap minus column 1 rate, when column 1 is below the cap")
            add(program, c["heading_at_or_above"], "ZERO_AT_CAP", cs, 0, window, s, conf,
                "no additional duty: column 1 rate is at or above the cap")

    for p in cfg["programs"]:
        pid, w, src, conf = p["id"], p["window"], p["source_url"], p["confidence"]
        if "rates_file" in p:
            continue  # IEEPA keeps its own reference table (data/reference/ieepa_ch99.csv)
        if "duty" in p:
            add(pid, p["duty"]["heading"], "DUTY", _countries(p["duty"]["countries"], eu), p["duty"]["rate_pct"], w, src, conf)
        for d in (p.get("duty_by_chapter") or {}).values():
            if d and not any(r["heading"] == d["heading"] and r["program"] == pid for r in out):
                add(pid, d["heading"], "DUTY", _countries(p["countries"], eu), d["rate_pct"], w, src, conf, "assigned by HTS chapter (D013)")
        for tier in (p.get("tiers") or {}).values():
            for iso, h in tier["headings"].items():
                add(pid, h, "DUTY", iso, tier["rate_pct"], w, src, conf)
        caps(pid, p.get("all_in_caps") or [], w, src, conf)
        for e in p.get("exemptions") or []:
            add(pid, e["heading"], "EXEMPTION", _countries(e.get("countries", "ALL"), eu), 0, w, src, conf, e["when"])
    s = cfg["section_232"]
    a = s["auto_parts"]
    add(a["id"], a["duty"]["heading"], "DUTY", "ALL", a["duty"]["rate_pct"], a["window"], a["source_url"], a["confidence"])
    add(a["id"], a["usmca"]["heading"], "EXEMPTION", ";".join(a["usmca"]["countries"]), 0, a["window"], a["source_url"], a["confidence"], "usmca_claimed")
    caps(a["id"], a["all_in_caps"], a["window"], a["source_url"], a["confidence"])
    m = s["metals"]
    for g in m["groups"].values():
        add(m["id"], g["heading"], "DUTY", "ALL", g["rate_pct"], m["window"], m["source_url"], m["confidence"])
    return out


def build() -> pd.DataFrame:
    cfg = yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())
    cache: dict[str, str] = {}
    df = pd.DataFrame(rows_from_config(cfg))
    df["found_in"] = [found_in(h, p, cache) for h, p in zip(df.heading, df.program, strict=True)]
    df["in_live_hts"] = "not_checked"
    df = df.sort_values(["program", "heading", "kind"]).reset_index(drop=True)
    df.to_csv(REFERENCE / "stack_ch99.csv", index=False)
    return df


if __name__ == "__main__":
    d = build()
    missing = d[(d.found_in == "") & (d.program != "SECTION_301_CN")]
    print(f"stack_ch99.csv: {len(d)} headings; found in a cached source: {(d.found_in != '').sum()};",
          "not found:", missing.heading.tolist())
