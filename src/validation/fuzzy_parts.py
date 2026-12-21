"""Near-duplicate part detection with rapidfuzz.

The same physical item is sometimes keyed twice in an ERP under different part numbers ("CV AXLE ASSY FRT"
vs "CV AXLE ASSEMBLY FRONT") and then classified differently. Classification should follow the item, so a
pair of near-identical descriptions with different HTS numbers is a classification consistency exception.

Method: normalize descriptions (case, punctuation, common abbreviations), score every pair within an importer
with token_sort_ratio, keep pairs at or above the threshold whose model codes agree, then keep pairs whose
expected HTS differ. The model-code rule removes the many legitimate variants that share a long stem
("BRAKE PAD SET FRONT A123" vs "BRAKE PAD SET FRONT B456").
"""
from __future__ import annotations

import re

import pandas as pd
from rapidfuzz import fuzz, process

EXPAND = {"P/O": "PULLOVER", "ASSY": "ASSEMBLY", "FRT": "FRONT", "RR": "REAR", "SS": "STAINLESS",
          "PREM": "PREMIUM", "CTN": "COTTON", "LTHR": "LEATHER", "WRLS": "WIRELESS", "HD": "HEAVY DUTY"}
MODEL = re.compile(r"\b[A-Z]{1,2}\d{2,4}\b")


def normalize(desc: str) -> str:
    s = desc.upper().replace("P/O", "PULLOVER")
    s = re.sub(r"[^A-Z0-9 ]+", " ", s)
    return " ".join(EXPAND.get(tok, tok) for tok in s.split())


def model_code(norm: str) -> str | None:
    m = MODEL.findall(norm)
    return m[-1] if m else None


def near_duplicates(parts: pd.DataFrame, threshold: float = 88.0, require_model_match: bool = True) -> pd.DataFrame:
    out = []
    for iid, g in parts.groupby("importer_id"):
        g = g.reset_index(drop=True)
        norm = g.description.map(normalize).tolist()
        codes = [model_code(n) for n in norm]
        scores = process.cdist(norm, norm, scorer=fuzz.token_sort_ratio, score_cutoff=threshold)
        n = len(g)
        for i in range(n):
            for j in range(i + 1, n):
                s = scores[i, j]
                if s < threshold:
                    continue
                if require_model_match and (codes[i] is None or codes[i] != codes[j]):
                    continue
                a, b = g.iloc[i], g.iloc[j]
                out.append({"importer_id": iid, "part_a": a.part_number, "part_b": b.part_number,
                            "description_a": a.description, "description_b": b.description, "score": float(s),
                            "hts_a": a.expected_hts10, "hts_b": b.expected_hts10,
                            "hts_differs": a.expected_hts10 != b.expected_hts10})
    return pd.DataFrame(out, columns=["importer_id", "part_a", "part_b", "description_a", "description_b",
                                      "score", "hts_a", "hts_b", "hts_differs"])
