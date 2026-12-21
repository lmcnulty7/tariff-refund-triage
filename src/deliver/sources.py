"""Merge the topic source tables in docs/_sources/*.md into SOURCES.md (one row per fact, topic first)."""
from __future__ import annotations

import re

from common.paths import ROOT

SRC = ROOT / "docs" / "_sources"
TOPICS = {"refunds": "IEEPA ruling and refund paths", "ieepa_ch99": "IEEPA Chapter 99 reference table",
          "domain": "Domain primers", "classification": "Classification exercises",
          "project": "Project data pulls and generator settings",
          "tariff_stack": "2026 tariff stack (Section 122, Section 301, Section 232)",
          "corrections": "Post-entry corrections (PSC, protest, 1520(d), prior disclosure)",
          "drawback": "Drawback workbench (unused merchandise, direct identification, substitution)",
          "s122": "Section 122 refund-preservation calendar"}


def rows(path):
    out = []
    for line in path.read_text().splitlines():
        if not line.startswith("|") or re.match(r"^\|\s*-", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[0].lower() in ("fact", "#"):
            continue
        if len(cells) == 4 and re.fullmatch(r"\d+", cells[0]):  # numbered table
            cells = cells[1:]
        if len(cells) >= 3 and cells[-2].startswith("http"):
            out.append((" | ".join(cells[:-2]), cells[-2], cells[-1]))
    return out


def main():
    lines = ["# SOURCES", "",
             "Every legal or regulatory fact used in code, config or docs, with URL and access date. Built by "
             "`make docs` from the topic tables in `docs/_sources/` (edit those, not this file).", "",
             "| topic | fact | url | accessed |", "|---|---|---|---|"]
    n = 0
    for key, label in TOPICS.items():
        p = SRC / f"{key}.md"
        if not p.exists():
            continue
        for fact, url, acc in rows(p):
            lines.append(f"| {label} | {fact} | {url} | {acc} |")
            n += 1
    (ROOT / "SOURCES.md").write_text("\n".join(lines) + "\n")
    print(f"SOURCES.md: {n} rows")


if __name__ == "__main__":
    main()
