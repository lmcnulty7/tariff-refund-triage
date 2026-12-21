"""Doc hygiene: no em or en dashes in any project doc, and every relative markdown link resolves."""
import re

from common.paths import ROOT

SKIP = {".venv", ".git", "outputs", "data/synthetic", ".pytest_cache", ".ruff_cache", "templates", "dist"}  # templates link relative to their render target; dist is the public snapshot
DASHES = re.compile("[—–]")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def docs():
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT).as_posix()
        if p.suffix in (".md", ".yaml", ".csv") and not any(rel == s or rel.startswith(s + "/") for s in SKIP):
            if p.suffix == ".csv" and p.stat().st_size > 2_000_000:
                continue
            yield p


def test_no_em_or_en_dashes():
    bad = [p.relative_to(ROOT).as_posix() for p in docs() if DASHES.search(p.read_text(errors="ignore"))]
    assert not bad, bad


def test_relative_links_resolve():
    broken = []
    for p in docs():
        if p.suffix != ".md":
            continue
        for target in LINK.findall(p.read_text()):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path = target.split("#")[0]
            if path and not (p.parent / path).exists():
                broken.append(f"{p.relative_to(ROOT)} -> {target}")
    assert not broken, broken
