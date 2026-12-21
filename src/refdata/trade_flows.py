"""US import aggregates by HS chapter and partner country.

Primary: Census international trade API (api.census.gov, timeseries/intltrade/imports/hs). Since 2026 the API
redirects keyless calls to missing_key.html, so it is used only when CENSUS_API_KEY is set.
Fallback (DECISIONS.md D010): UN Comtrade public preview API, US-reported imports (reporter 842), annual, HS2.
Both are cached under data/raw/. The trade pull is context only (nothing downstream reads it) and since D068
it is not committed: UN Comtrade's terms on re-sharing extracts are unclear. With no cache and no network the
step is skipped with a status message, so `make all` still works offline.
"""
from __future__ import annotations

import os

import pandas as pd

from common.http import fetch_json
from common.paths import RAW, REFERENCE

CENSUS = "https://api.census.gov/data/timeseries/intltrade/imports/hs"
COMTRADE = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"

# ISO2 -> (Census CTY_CODE, Comtrade M49 partner code)
PARTNERS = {
    "CA": ("1220", 124), "MX": ("2010", 484), "CN": ("5700", 156), "VN": ("5520", 704), "DE": ("4280", 276),
    "JP": ("5880", 392), "IN": ("5330", 699), "KR": ("5800", 410), "TW": ("5830", 490), "BR": ("3510", 76),
}
YEARS = [2024, 2025]
COLUMNS = ["year", "partner_iso2", "hs_chapter", "import_value_usd", "calculated_duty_usd", "source"]


def _sort_rows(payload: dict) -> dict:
    """Comtrade returns rows in a varying order; sort so the committed cache does not churn."""
    payload["data"] = sorted(payload.get("data", []), key=lambda r: str(r.get("cmdCode")))
    return payload


def _census(key: str) -> pd.DataFrame:
    frames = []
    for y in YEARS:
        params = {"get": "CTY_CODE,CTY_NAME,I_COMMODITY,GEN_VAL_YR,CAL_DUT_YR", "time": f"{y}-12",
                  "COMM_LVL": "HS2", "key": key}
        rows, _ = fetch_json(CENSUS, RAW / "census" / f"hs2_{y}.json", params=params)
        df = pd.DataFrame(rows[1:], columns=rows[0])
        inv = {v[0]: k for k, v in PARTNERS.items()}
        df = df[df.CTY_CODE.isin(inv)].assign(partner_iso2=df.CTY_CODE.map(inv), year=y)
        frames.append(df.rename(columns={"I_COMMODITY": "hs_chapter", "GEN_VAL_YR": "import_value_usd",
                                         "CAL_DUT_YR": "calculated_duty_usd"}))
    out = pd.concat(frames)
    out["source"] = "census"
    return out[COLUMNS]


def _comtrade() -> tuple[pd.DataFrame, dict]:
    frames, status = [], {}
    for iso, (_, m49) in PARTNERS.items():
        for y in YEARS:
            params = {"reporterCode": 842, "period": y, "partnerCode": m49, "cmdCode": "AG2", "flowCode": "M"}
            try:
                payload, st = fetch_json(COMTRADE, RAW / "comtrade" / f"{iso}_{y}.json", params=params,
                                         normalize=_sort_rows)
            except RuntimeError as e:
                status[f"{iso}_{y}"] = f"failed: {e}"
                if not frames:  # first call failed with no cache: the API is down, do not wait on 19 more
                    status["comtrade"] = "skipped: API unreachable and no local cache"
                    return pd.DataFrame(columns=COLUMNS), status
                continue
            status[f"{iso}_{y}"] = st
            df = pd.DataFrame(payload.get("data", []))
            if df.empty:
                continue
            frames.append(pd.DataFrame({
                "year": y, "partner_iso2": iso, "hs_chapter": df["cmdCode"].astype(str).str.zfill(2),
                "import_value_usd": df["primaryValue"], "calculated_duty_usd": pd.NA, "source": "un_comtrade_preview",
            }))
    return (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COLUMNS)), status


def build_reference() -> tuple[pd.DataFrame, dict]:
    key = os.environ.get("CENSUS_API_KEY")
    if key:
        try:
            df, status = _census(key), {"census": "live_or_cache"}
        except RuntimeError as e:
            df, status = _comtrade()
            status["census"] = f"failed, used comtrade: {e}"
    else:
        df, status = _comtrade()
        status["census"] = "skipped: no CENSUS_API_KEY (keyless calls redirect to missing_key.html)"
    if df.empty:
        return df, status  # nothing fetched and nothing cached: leave any earlier CSV alone
    df = df[df.hs_chapter.str.fullmatch(r"\d{2}")].sort_values(["year", "partner_iso2", "hs_chapter"])
    df.to_csv(REFERENCE / "us_imports_by_chapter_country.csv", index=False)
    return df, status


if __name__ == "__main__":
    d, s = build_reference()
    print(len(d), "rows;", s)
