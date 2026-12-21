"""Render docs from templates/ with numbers from outputs/metrics.json, so prose never drifts from outputs.

templates/<name>.tmpl.md -> destination in TARGETS. Placeholders are {{key}}; an unknown key is an error.
Also rebuilds SOURCES.md from docs/_sources/.
"""
from __future__ import annotations

import re

from common.paths import ROOT, TEMPLATES
from deliver import site, sources
from deliver.metrics import build

TARGETS = {
    "README.tmpl.md": "README.md",
    "client_memo.tmpl.md": "deliverables/client_memo.md",
    "one_pager.tmpl.md": "deliverables/one_pager.md",
    "powerbi_build_guide.tmpl.md": "handoff/powerbi_build_guide.md",
    "alteryx_build_guide.tmpl.md": "handoff/alteryx_build_guide.md",
    "power_automate_guide.tmpl.md": "handoff/power_automate_guide.md",
}
PLACEHOLDER = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")


def render(text: str, values: dict) -> str:
    missing = sorted({k for k in PLACEHOLDER.findall(text) if k not in values})
    if missing:
        raise KeyError(f"unknown template keys: {missing}")
    return PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), text)


def main() -> None:
    values = build()["text"]
    values.update(site.template_values())
    try:
        from deliver.powerbi_export import expected_totals
        values.update(expected_totals())
    except FileNotFoundError:
        pass
    for tmpl, dest in TARGETS.items():
        src = TEMPLATES / tmpl
        if not src.exists():
            continue
        out = ROOT / dest
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(src.read_text(), values))
        print(f"rendered {dest}")
    sources.main()


if __name__ == "__main__":
    main()
