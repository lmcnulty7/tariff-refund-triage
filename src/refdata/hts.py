"""Pull HTSUS headings from the USITC HTS REST API and flatten them to a 10-digit reference table.

Endpoint (no key needed): https://hts.usitc.gov/reststop/exportList?from=8708&to=8709&format=JSON&styles=false
The API returns one row per HTS node. The column 1 general rate sits on the 8-digit tariff line; the 10-digit
statistical suffix rows below it carry an empty rate, so the parser carries the 8-digit rate down.
"""
from __future__ import annotations

import re

import pandas as pd

from common.http import fetch_json
from common.paths import RAW, REFERENCE

API = "https://hts.usitc.gov/reststop/exportList"

# 4-digit headings used by the three fictional importers (auto parts, home and electronics, apparel and footwear).
HEADINGS = [
    # auto parts
    "8708", "8482", "8483", "4011", "7318", "8511", "8544", "8421", "8512", "8409",
    # home goods and electronics
    "8504", "8518", "8516", "9405", "9403", "3924", "6912", "9503", "8507", "8471",
    # apparel, footwear, travel goods
    "6109", "6110", "6203", "6204", "6403", "6404", "4202", "6505",
]

_PCT = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*%\s*$")


def parse_rate(text: str | None) -> tuple[float | None, str]:
    """Return (ad valorem percent, kind). kind is 'free', 'ad_valorem', 'specific_or_compound' or 'blank'."""
    if text is None:
        return None, "blank"
    t = re.sub(r"<[^>]+>", "", str(text)).strip()
    if not t:
        return None, "blank"
    if t.lower().startswith("free"):
        return 0.0, "free"
    m = _PCT.match(t)
    if m:
        return float(m.group(1)), "ad_valorem"
    return None, "specific_or_compound"


def usmca_free(special: str) -> bool:
    """True when the special column grants Free to program indicator S (USMCA)."""
    m = re.match(r"\s*Free\s*\(([^)]*)\)", special or "")
    return bool(m) and "S" in [c.strip().rstrip("*+") for c in m.group(1).split(",")]


def _next_heading(h: str) -> str:
    return f"{int(h) + 1:04d}"


def fetch_heading(h: str) -> tuple[list[dict], str]:
    params = {"from": h, "to": _next_heading(h), "format": "JSON", "styles": "false"}
    return fetch_json(API, RAW / "hts" / f"{h}.json", params=params)


def flatten(rows: list[dict], heading: str) -> pd.DataFrame:
    """Flatten one heading's rows to 10-digit lines.

    The rate normally sits on the 8-digit line and is carried down to its statistical suffixes. Some 10-digit
    rows are themselves the tariff line (the API lists 4202.21.60.00 with its own rate and no separate 8-digit
    row); those keep their own rate, special column and description. Rows with a blank htsno are text headers:
    they only update the description path.
    """
    out, desc_stack, started = [], {}, False
    rate8, kind8, special8, desc8 = None, "blank", "", ""
    for r in rows:
        hts = (r.get("htsno") or "").strip()
        digits = hts.replace(".", "")
        if digits and not digits.startswith(heading):
            if started:
                break
            continue
        if not digits and not started:
            continue
        started = True
        indent = int(r.get("indent") or 0)
        desc = (r.get("description") or "").strip()
        desc_stack[indent] = desc
        for k in [k for k in desc_stack if k > indent]:
            del desc_stack[k]
        if not digits:
            continue
        rate, kind = parse_rate(r.get("general"))
        special = (r.get("special") or "").strip()
        if len(digits) == 8:
            rate8, kind8, special8, desc8 = rate, kind, special, desc
        if len(digits) == 10:
            own = kind != "blank"
            out.append({
                "hts10": digits,
                "hts8": digits[:8],
                "hts6": digits[:6],
                "heading": digits[:4],
                "chapter": digits[:2],
                "description": " | ".join(desc_stack[k] for k in sorted(desc_stack) if desc_stack[k]),
                "description_8digit": desc if own else desc8,
                "general_rate_pct": rate if own else rate8,
                "rate_kind": kind if own else kind8,
                "special": special if own else special8,
                "usmca_free": usmca_free(special if own else special8),
                "unit": ",".join(r.get("units") or []),
                "rate_on_10digit_row": own,
            })
    return pd.DataFrame(out)


def build_reference() -> tuple[pd.DataFrame, dict]:
    frames, status = [], {}
    for h in HEADINGS:
        try:
            rows, st = fetch_heading(h)
            status[h] = st
            frames.append(flatten(rows, h))
        except RuntimeError as e:
            status[h] = f"failed: {e}"
    df = pd.concat(frames, ignore_index=True).drop_duplicates("hts10")
    df["source_url"] = API  # pull time is recorded in data/raw/fetch_log.json, not per row
    REFERENCE.mkdir(parents=True, exist_ok=True)
    df.to_csv(REFERENCE / "hts_reference.csv", index=False)
    return df, status


if __name__ == "__main__":
    d, s = build_reference()
    print(len(d), "10-digit lines;", s)
