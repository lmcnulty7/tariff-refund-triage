"""Static site for Cloudflare Pages: site/ is derived from the generated reports.

site/index.html        the one-screen summary (reports/ieepa_refund_triage_report.html)
site/full_report.html  every chart and table (reports/full_report.html)
site/corrections.html  the correction router: what to fix, with which tool, by when (reports/corrections_report.html)
site/drawback.html     the drawback claim ledger: what is claimable, by which method (reports/drawback_report.html)
site/section122.html   the Section 122 calendar: dates that keep a refund possible (reports/s122_report.html)
site/_headers          response headers Cloudflare Pages applies to every path

Nothing is re-computed and no number is typed here. The only edits are to links: the reports link to
../README.md and ../SOURCES.md, which do not exist on a web host, so they become absolute links to the public
repository named in config/site.yaml, and each page gets a link to the code. With no repository configured yet
the links become plain text. Each edit asserts that it found its target, so a change to the report layout
fails here instead of silently shipping a broken page.
"""
from __future__ import annotations

import html
import re

import yaml

from common.paths import CONFIG, REPORTS, ROOT
from deliver.report import CORRECTIONS_FILE, DRAWBACK_FILE, FULL_FILE, S122_FILE, SUMMARY_FILE

SITE = ROOT / "site"
PAGES = {SUMMARY_FILE: "index.html", FULL_FILE: "full_report.html", CORRECTIONS_FILE: "corrections.html",
         DRAWBACK_FILE: "drawback.html", S122_FILE: "section122.html"}
REPO_RELATIVE = re.compile(r'<a href="\.\./([^"]+)">(.*?)</a>')
EYEBROW = '<p class="eyebrow">Portfolio project'
HEADERS = """/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: strict-origin-when-cross-origin
"""


def load_site() -> dict:
    cfg = yaml.safe_load((CONFIG / "site.yaml").read_text()) or {}
    out = {k: str(cfg.get(k) or "").strip() for k in
           ("repo_url", "site_url", "branch", "public_author_name", "public_author_email")}
    out["repo_url"], out["site_url"] = out["repo_url"].rstrip("/"), out["site_url"].rstrip("/")
    out["branch"] = out["branch"] or "main"
    for key in ("repo_url", "site_url"):
        if out[key] and not out[key].startswith("https://"):
            raise ValueError(f"config/site.yaml {key} must be an https URL, got {out[key]!r}")
    return out


def template_values() -> dict:
    """Values for the doc templates: the README line that links to the live site."""
    s = load_site()
    if s["site_url"]:
        host = s["site_url"].removeprefix("https://")
        line = (f"**Live site:** [{host}]({s['site_url']}) (the one-screen summary and the full report, "
                "nothing to install).")
    else:
        line = "**Live site:** link to be added when the site is deployed."
    return {"site_line": line}


def to_site(page: str, site: dict) -> str:
    """Rewrite one report page for the web host."""
    repo, branch = site["repo_url"], site["branch"]

    def repo_link(m: re.Match) -> str:
        return f'<a href="{html.escape(repo)}/blob/{branch}/{m.group(1)}">{m.group(2)}</a>' if repo else m.group(2)

    page = REPO_RELATIVE.sub(repo_link, page)
    assert "../" not in page, "a repo-relative link survived"
    for src, dest in PAGES.items():  # links between the report pages follow their site names
        page = page.replace(f'href="{src}"', f'href="{dest}"')
    assert page.count(EYEBROW) == 1, "report header changed; update deliver/site.py"
    if repo:
        page = page.replace(EYEBROW, f'<p class="eyebrow"><a href="{html.escape(repo)}">Code on GitHub</a> '
                                     f'&middot; Portfolio project')
    return page


def main() -> None:
    site = load_site()
    SITE.mkdir(exist_ok=True)
    for src, dest in PAGES.items():
        out = SITE / dest
        out.write_text(to_site((REPORTS / src).read_text(), site))
        print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1024:.0f} KB)")
    (SITE / "_headers").write_text(HEADERS)
    if not site["repo_url"]:
        print("site: no repo_url in config/site.yaml yet, pages carry no code link")


if __name__ == "__main__":
    main()
