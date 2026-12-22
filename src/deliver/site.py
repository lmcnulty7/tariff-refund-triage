"""Static site for Cloudflare Pages: site/ is derived from the generated reports.

site/index.html        the home page: what the project does, one card per topic (reports/index.html)
site/calendar.html     every dated filing from the four lists, by importer and broker (reports/calendar_report.html)
site/corrections.html  the correction router: what to fix, with which tool, by when (reports/corrections_report.html)
site/drawback.html     the drawback claim ledger: what is claimable, by which method (reports/drawback_report.html)
site/tariffs-2026.html which tariffs apply after IEEPA, what was paid, what was filed wrong (reports/tariffs_2026_report.html)
site/section122.html   the Section 122 calendar: dates that keep a refund possible (reports/s122_report.html)
site/ieepa.html        the IEEPA refund triage (reports/ieepa_refund_triage_report.html)
site/full_report.html  every chart and table (reports/full_report.html)
site/data/*.csv        the lists the pages offer as downloads, copied byte for byte from outputs/
site/favicon.svg, icon.png  the site icon, copied from reports/
site/404.html          what a wrong address shows (reports/not_found.html), with links that start at the site root
site/_headers          response headers Cloudflare Pages applies to every path

Nothing is re-computed and no number is typed here. The only edits are to links. The reports link to
../README.md and ../SOURCES.md, which do not exist on a web host, so they become absolute links to the public
repository named in config/site.yaml, and the menu's Code item becomes the link to that repository. With no
repository configured yet those links become plain text and the Code item is dropped. Download links point at
../outputs/ in the reports and at data/ here. Each edit asserts that it found its target, so a change to the
report layout fails here instead of silently shipping a broken page.
"""
from __future__ import annotations

import html
import re
import shutil

import yaml

from common.paths import CONFIG, OUTPUTS, REPORTS, ROOT
from deliver.report import (
    CALENDAR_FILE,
    CORRECTIONS_FILE,
    DRAWBACK_FILE,
    FAVICON,
    FULL_FILE,
    HOME_FILE,
    ICON_PNG,
    NOT_FOUND_FILE,
    OG_TYPE,
    PAGE_NAMES,
    S122_FILE,
    SITE_TITLE,
    SUMMARY_FILE,
    TARIFFS_FILE,
)

SITE = ROOT / "site"
DATA_DIR = "data"
PAGES = {HOME_FILE: "index.html", CALENDAR_FILE: "calendar.html", CORRECTIONS_FILE: "corrections.html",
         DRAWBACK_FILE: "drawback.html",
         TARIFFS_FILE: "tariffs-2026.html", S122_FILE: "section122.html", SUMMARY_FILE: "ieepa.html",
         FULL_FILE: "full_report.html"}
NOT_FOUND = "404.html"   # the name Cloudflare Pages serves for an address that matches no file
# Addresses already published. Each must keep answering: a page may be renamed on screen, never in its address.
PUBLISHED = ["index.html", "calendar.html", "corrections.html", "drawback.html", "tariffs-2026.html",
             "section122.html", "ieepa.html", "full_report.html"]
LOCAL_HREF = re.compile(r'(href|src)="(?!https?:|mailto:|/|#|data:)([^"]+)"')
REPO_RELATIVE = re.compile(r'<a href="\.\./([^"]+)">(.*?)</a>')
CODE_LINK = re.compile(r'<a href="\.\./">(.*?)</a>')                      # the repository root (deliver.report.CODE_HREF)
# a download link (deliver.report.csv_link): a file in outputs/ or one folder below it; site/data/ is flat
OUTPUT_LINK = re.compile(r'href="\.\./outputs/((?:[a-z_]+/)?([A-Za-z0-9_]+\.csv))"')
NAV = '<nav class="nav"'
HEADERS = """/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: strict-origin-when-cross-origin
"""


def load_site() -> dict:
    cfg = yaml.safe_load((CONFIG / "site.yaml").read_text()) or {}
    out = {k: str(cfg.get(k) or "").strip() for k in
           ("repo_url", "site_url", "branch", "public_author_name", "public_author_email", "author_name",
            "author_linkedin", "author_email")}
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
        url = s["site_url"]
        line = (f"**Live site:** [{host}]({url}) (nothing to install). Every list on a page is a CSV download.")
    else:
        line = "**Live site:** link to be added when the site is deployed."
    pages = {"calendar": CALENDAR_FILE, "corrections": CORRECTIONS_FILE, "drawback": DRAWBACK_FILE,
             "tariffs": TARIFFS_FILE, "s122": S122_FILE, "ieepa": SUMMARY_FILE, "full": FULL_FILE}
    links = {f"page_{k}": (f"{s['site_url']}/{PAGES[src]}" if s["site_url"] else f"reports/{src}")
             for k, src in pages.items()}
    names = {f"name_{k}": PAGE_NAMES[src] for k, src in pages.items()}   # one name per page, in the README too
    return {"site_line": line, "site_title": SITE_TITLE, **links, **names}


def to_site(page: str, site: dict, dest: str = "") -> str:
    """Rewrite one report page for the web host. `dest` is its file name there, for the link-preview address."""
    repo, branch = site["repo_url"], site["branch"]
    url = site.get("site_url", "")
    assert page.count(OG_TYPE) == 1, "report head changed; update deliver/site.py"
    if url:  # link previews need absolute addresses, which only the site knows
        here = f"{url}/" if dest in ("", "index.html") else f"{url}/{dest}"
        page = page.replace(OG_TYPE, f'{OG_TYPE}<meta property="og:url" content="{html.escape(here)}">'
                                     f'<meta property="og:image" content="{html.escape(url)}/{ICON_PNG}">')

    def repo_link(m: re.Match) -> str:
        return f'<a href="{html.escape(repo)}/blob/{branch}/{m.group(1)}">{m.group(2)}</a>' if repo else m.group(2)

    assert page.count(NAV) == 1, "report menu changed; update deliver/site.py"
    page = OUTPUT_LINK.sub(rf'href="{DATA_DIR}/\2"', page)
    page = CODE_LINK.sub(lambda m: f'<a href="{html.escape(repo)}">{m.group(1)}</a>' if repo else "", page)
    page = REPO_RELATIVE.sub(repo_link, page)
    assert "../" not in page, "a repo-relative link survived"
    for src, dest in PAGES.items():  # links between the report pages follow their site names, anchors kept
        page = re.sub(rf'href="{re.escape(src)}(#[^"]*)?"', lambda m, d=dest: f'href="{d}{m.group(1) or ""}"', page)
    return page


def not_found(site: dict) -> str:
    """The not-found page for the web host. It is served at whatever wrong address was asked for, at any depth,
    so every link in it starts at the site root."""
    page = to_site((REPORTS / NOT_FOUND_FILE).read_text(), site, NOT_FOUND)
    return LOCAL_HREF.sub(lambda m: f'{m.group(1)}="/{m.group(2)}"', page)


def downloads() -> dict[str, str]:
    """The files the report pages offer as downloads: name in site/data/ -> path under outputs/."""
    found = {name: rel for src in PAGES for rel, name in OUTPUT_LINK.findall((REPORTS / src).read_text())}
    return dict(sorted(found.items()))


def main() -> None:
    site = load_site()
    SITE.mkdir(exist_ok=True)
    for src, dest in PAGES.items():
        out = SITE / dest
        out.write_text(to_site((REPORTS / src).read_text(), site, dest))
        print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1024:.0f} KB)")
    data = SITE / DATA_DIR
    data.mkdir(exist_ok=True)
    wanted = downloads()
    for old in data.iterdir():  # a list no page links to any more is not left behind
        if old.name not in wanted:
            old.unlink()
    for name, rel in wanted.items():
        shutil.copyfile(OUTPUTS / rel, data / name)
    print(f"wrote {data.relative_to(ROOT)}/ ({len(wanted)} lists, "
          f"{sum((data / n).stat().st_size for n in wanted) / 1024:.0f} KB)")
    (SITE / NOT_FOUND).write_text(not_found(site))
    for icon in (FAVICON, ICON_PNG):
        shutil.copyfile(REPORTS / icon, SITE / icon)
    (SITE / "_headers").write_text(HEADERS)
    if not site["repo_url"]:
        print("site: no repo_url in config/site.yaml yet, pages carry no code link")
    for stale in SITE.glob("*.html"):  # a page that was renamed is not left behind
        if stale.name not in (*PAGES.values(), NOT_FOUND):
            stale.unlink()


if __name__ == "__main__":
    main()
