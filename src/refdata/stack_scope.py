"""Product scope for the 2026 tariff stack: which HTS codes fall under Section 232 or an annex exemption.

Reads CBP's own product lists (cached as text in data/raw/tariff_stack/text/) and writes
data/reference/stack_scope.csv, one row per 10-digit code in data/reference/hts_reference.csv:

  s232_group            AUTO_PARTS, METALS_50, METALS_25 or blank
  s232_from             first entry date the Section 232 metals heading covers the code (blank for auto parts,
                        whose window is set in config/tariff_stack.yaml)
  exempt_s122           code is on the Section 122 annex list (heading 9903.03.03)
  exempt_s301_fl        code is on the forced-labor list for all economies (heading 9903.05.86)
  exempt_s301_br        code is on the Brazil list (heading 9903.05.03)
  matched_*             the list entry that matched, so every flag can be traced to a line of a CBP document

No HTS number is typed here. A code matches a list entry when it starts with it: the lists name provisions
at 4, 6, 8 or 10 digits. Use-based exemptions (civil aircraft, pharmaceutical use) are not flags, because they
depend on what the article is used for, not on its classification.

Two judgment calls, both stated in config/tariff_stack.yaml:
- The auto parts list names provisions; the tariff applies only to parts of passenger vehicles and light
  trucks. A code is AUTO_PARTS when it is on the list and its heading is one of `vehicle_part_headings`
  (the auto parts importer's product lines). Laptops (8471) and batteries (8507.60) are on the list but the
  synthetic goods there are consumer electronics.
- An article subject to the auto parts tariff is not subject to the metals tariff (CSMS 65236574), so
  AUTO_PARTS wins when a code is on both lists.
"""
from __future__ import annotations

import re

import pandas as pd
import yaml

from common.paths import CONFIG, RAW, REFERENCE

TEXT = RAW / "tariff_stack" / "text"
CODE = re.compile(r"(?<![\d.])(\d{4}(?:\.\d{2}(?:\.\d{2}(?:\.?\d{2})?)?)?)(?![\d.%])")
METALS_GROUPS = {"9903.82.02": "METALS_50", "9903.82.09": "METALS_25"}


def codes_in(text: str, min_digits: int = 4) -> set[str]:
    """HTS provisions named in a block of text, digits only. Chapter 99 numbers are headings, not products."""
    out = {c.replace(".", "") for c in CODE.findall(text) if not c.startswith("99")}
    return {c for c in out if len(c) >= min_digits}


def sections(text: str, header: re.Pattern) -> dict[str, str]:
    """Split a list document into {heading: text below it}, using lines that match `header` (group 1)."""
    out, cur = {}, None
    for line in text.splitlines():
        m = header.search(line)
        if m:
            cur = m.group(1)
            out.setdefault(cur, "")
            line = line[m.end():]
        if cur:
            out[cur] += line + "\n"
    return out


def load_lists() -> dict[str, set[str]]:
    read = lambda name: (TEXT / name).read_text()  # noqa: E731
    metals_header = re.compile(r"^\s*(9903\.82\.\d\d)\b")
    jun = sections(read("metals_hts_list_2026-06-04.txt"), metals_header)
    apr = sections(read("metals_hts_list_2026-04-03.txt"), metals_header)
    fl = sections(read("fl_hts_list.txt"), re.compile(r"^(9903\.\d\d\.\d\d):"))
    br = sections(read("s301_brazil_hts_list.txt"), re.compile(r"^\s*(9903\.05\.0\d):"))
    s122 = sections(read("s122_annex1.txt"), re.compile(r"As provided in heading (9903\.03\.\d\d)"))
    lists = {"auto_parts": codes_in(read("auto_parts_hts_list.txt")),
             "exempt_s122": codes_in(s122["9903.03.03"], 6),
             "exempt_s301_fl": codes_in(fl["9903.05.86"], 6),
             "exempt_s301_br": codes_in(br["9903.05.03"], 6)}
    for heading, group in METALS_GROUPS.items():
        lists[f"{group}_jun"] = codes_in(jun[heading], 6)
        lists[f"{group}_apr"] = codes_in(apr.get(heading, ""), 6)
    return lists


def match(code: str, entries: set[str]) -> str:
    """Longest list entry the 10-digit code starts with, or ''."""
    hits = [e for e in entries if code.startswith(e)]
    return max(hits, key=len) if hits else ""


def build() -> pd.DataFrame:
    cfg = yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())
    vehicle_headings = set(cfg["section_232"]["auto_parts"]["vehicle_part_headings"])
    metals = cfg["section_232"]["metals"]
    lists = load_lists()
    hts = pd.read_csv(REFERENCE / "hts_reference.csv", dtype=str, keep_default_na=False)
    rows = []
    for r in hts.itertuples(index=False):
        code = r.hts10
        auto = match(code, lists["auto_parts"])
        group, s232_from, metal_entry = "", "", ""
        if auto and code[:4] in vehicle_headings:
            group = "AUTO_PARTS"
        else:
            for g in METALS_GROUPS.values():
                metal_entry = match(code, lists[f"{g}_jun"])
                if metal_entry:
                    group = g
                    in_april = bool(match(code, lists[f"{g}_apr"]))
                    s232_from = metals["effective_date"] if in_april else metals["june_list_effective_date"]
                    break
        ex122, exfl, exbr = (match(code, lists[k]) for k in ("exempt_s122", "exempt_s301_fl", "exempt_s301_br"))
        rows.append({"hts10": code, "heading": code[:4], "s232_group": group, "s232_from": s232_from,
                     "on_auto_parts_list": bool(auto), "exempt_s122": bool(ex122), "exempt_s301_fl": bool(exfl),
                     "exempt_s301_br": bool(exbr), "matched_auto_parts": auto, "matched_metals": metal_entry,
                     "matched_s122": ex122, "matched_s301_fl": exfl, "matched_s301_br": exbr})
    out = pd.DataFrame(rows).sort_values("hts10").reset_index(drop=True)
    out.to_csv(REFERENCE / "stack_scope.csv", index=False)
    return out


if __name__ == "__main__":
    d = build()
    print(f"stack_scope.csv: {len(d)} codes;",
          d.s232_group.replace("", "none").value_counts().to_dict(),
          {c: int(d[c].sum()) for c in ("exempt_s122", "exempt_s301_fl", "exempt_s301_br")})
