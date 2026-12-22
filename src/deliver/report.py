"""Static HTML reports (plotly), viewable without running anything.

reports/index.html                       home: what the project does, one card per topic, how it works
reports/corrections_report.html          corrections due: what to fix, with which tool, by when
reports/drawback_report.html             drawback: the claim ledger
reports/tariffs_2026_report.html         2026 tariffs: which apply after IEEPA, what was paid, what was filed wrong
reports/s122_report.html                 Section 122: the dates that keep a refund possible (under 2026 tariffs)
reports/ieepa_refund_triage_report.html  IEEPA refunds: headline, three KPIs, top 10 actions, deadline chart
reports/full_report.html                 appendix with every chart and table (sources of the summary numbers)

Every page carries the same menu. A topic page opens with the question it answers, then the headline, the key
figures and the top 10 list; method notes and caveats follow. Each list named on a page is a download link to
the file in outputs/ (deliver.site copies those files into site/data/).

Every number on every page comes from outputs/ (metrics.json and the CSVs), never from literals in this file.
Reader-facing text uses plain labels (common.labels); the codes stay in the CSVs. plotly.js is loaded from its
CDN at the exact version bundled with the Python package.
"""
from __future__ import annotations

import html
import json
import re
import struct
import zlib

import duckdb
import pandas as pd
import plotly.graph_objects as go
import yaml

from analytics.filing_calendar import importer_file
from common.labels import (
    CHECK_PHRASES,
    DRAWBACK_METHODS,
    IMPORTER_NAMES,
    PROGRAM_LABELS,
    ROUTE_ORDER,
    ROUTE_REVIEW,
)
from common.paths import CONFIG, OUTPUTS, REPORTS, WAREHOUSE
from deliver.charts import (
    GRID,
    ROUTE_COLORS,
    SERIES,
    SERIES_DARK,
    SURFACE,
    deadline_frame,
    standard,
    style,
    total_labels,
)
from deliver.metrics import build, usd, usd_down, usd_up

HOME_FILE = "index.html"
SUMMARY_FILE, FULL_FILE = "ieepa_refund_triage_report.html", "full_report.html"
CORRECTIONS_FILE = "corrections_report.html"
DRAWBACK_FILE = "drawback_report.html"
S122_FILE = "s122_report.html"
TARIFFS_FILE = "tariffs_2026_report.html"
CALENDAR_FILE = "calendar_report.html"
CODE_HREF = "../"  # the repository root; deliver.site turns it into the link to the public repository
SITE_TITLE = "Trade Duty Recovery Workbench"  # the site name: title case here, sentence case in every other heading
NOT_FOUND_FILE = "not_found.html"  # the page a wrong address shows; deliver.site publishes it as 404.html
SITE_SENTENCE = ("Takes an importer's customs entries and shows what duty can be recovered or must be corrected, "
                 "and what to do first.")
# One name per page (DECISIONS.md D107). The menu, the home card, the page heading, the browser title, the trail,
# every link to the page and the README all take the name from here.
PAGE_NAMES = {HOME_FILE: "Home", CALENDAR_FILE: "Filing calendar", CORRECTIONS_FILE: "Corrections",
              DRAWBACK_FILE: "Drawback", TARIFFS_FILE: "2026 tariffs", S122_FILE: "Section 122 refund deadlines",
              SUMMARY_FILE: "IEEPA refunds", FULL_FILE: "Full report"}
MENU = [HOME_FILE, CALENDAR_FILE, CORRECTIONS_FILE, DRAWBACK_FILE, TARIFFS_FILE, SUMMARY_FILE]
NAV = [(PAGE_NAMES[f], f) for f in MENU] + [("Code", CODE_HREF)]
# A page that is not in the menu sits under a parent: the menu marks the parent while the page is open, and the
# page shows a trail back to it ("2026 tariffs > Section 122 refund deadlines").
PARENT = {S122_FILE: TARIFFS_FILE, FULL_FILE: HOME_FILE}
# One entry per topic page, in menu order: the question it answers (the page's opening sentence and its card on
# the home page), the one number on the card (a key of the metrics text) and one line on what is inside.
TOPICS = [
    {"key": "corrections", "file": CORRECTIONS_FILE, "title": PAGE_NAMES[CORRECTIONS_FILE],
     "question": "Which filing errors can still be corrected, with which tool, and by when?",
     "value": "corr_due30_lines", "label": "corrections due within 30 days",
     "inside": "Each error, the tool that fixes it, the last filing day, and a request sheet per broker."},
    {"key": "drawback", "file": DRAWBACK_FILE, "title": PAGE_NAMES[DRAWBACK_FILE],
     "question": "How much duty comes back on imported goods that were exported again, and what proof is missing?",
     "value": "drawback", "label": "drawback identified on re-exports",
     "inside": "A claim ledger by export shipment: the method, the per-unit limit, the proof gaps and the deadline."},
    {"key": "tariffs", "file": TARIFFS_FILE, "title": PAGE_NAMES[TARIFFS_FILE],
     "question": "Which tariffs apply after IEEPA, what did these importers pay, and was it filed correctly?",
     "value": "stack_2026_total", "label": "duty paid under the 2026 tariffs",
     "inside": "Each program's dates, rates, coverage and legal status, the filing errors, and the Section 122 "
               "refund deadlines."},
    {"key": "ieepa", "file": SUMMARY_FILE, "title": PAGE_NAMES[SUMMARY_FILE],
     "question": "How much IEEPA duty can be recovered, by which route, and which entries are due first?",
     "value": "ieepa_total", "label": "IEEPA duty paid, sorted by refund route",
     "inside": "Every entry sorted into its refund route and ranked by deadline, with the filing errors to clear."},
]
QUESTIONS = {t["key"]: t["question"] for t in TOPICS} | {
    "s122": "What keeps a refund of the Section 122 surcharge possible, and by which date?",
    "calendar": "What has to be filed in the next 30 days, for which importer and through which broker?"}
# "How it works" on the home page. Each statement is true of all four topic pages (tests/test_site.py checks the
# ones that can be checked against the code): which inputs are read where, that errors are flagged and not
# fixed, and that every rule names its source. No figures.
FLOW_INPUTS = [("Customs entries", "every page"), ("Parts list and invoices", "to check the filings"),
               ("Export records", "drawback only"), ("Published rules", "every page")]
FLOW_STEPS = [
    ("flow-check", "1", "Check the filings", "Each entry line is compared with the importer's records and the "
     "published rules. Errors are flagged, never silently fixed."),
    ("flow-rules", "2", "Apply the rules", "One set of rules sets the duty owed, what can come back and the filing "
     "deadlines. Every rule names its source."),
    ("flow-out", "", "What comes out", "The four pages above and one filing calendar across them. Every list can "
     "be downloaded."),
]
FLOW_LINK = "filing calendar"  # the words of "What comes out" that link to that page; the flow's only link
FLOW_ALT = ("Flow: customs entries, the importer's parts list, invoices and export records, and the published rules "
            "go in. Each filing is checked. The rules are applied. Four pages come out.")
FAVICON, ICON_PNG = "favicon.svg", "icon.png"
SYNTHETIC_TAG = "Synthetic entry data; real, sourced rules."
# Page titles and the description used by search results and link previews. No figures: they must not go stale.
TITLES = {f: SITE_TITLE if f == HOME_FILE else f"{name}: {SITE_TITLE}" for f, name in PAGE_NAMES.items()}
DESCRIPTIONS = {HOME_FILE: f"{SITE_SENTENCE} {SYNTHETIC_TAG}",
                FULL_FILE: f"Every chart and table behind the pages. {SYNTHETIC_TAG}",
                S122_FILE: f"{QUESTIONS['s122']} {SYNTHETIC_TAG}",
                CALENDAR_FILE: f"{QUESTIONS['calendar']} {SYNTHETIC_TAG}"} | {
    t["file"]: f"{t['question']} {SYNTHETIC_TAG}" for t in TOPICS}


# ---------- formatting helpers ----------

def esc(x) -> str:
    return html.escape("" if x is None or (not isinstance(x, str) and pd.isna(x)) else str(x))


def days_text(x) -> str:
    return "" if pd.isna(x) else f"{int(x):,}"


def column_classes(cols: list[str], numeric: tuple[str, ...] = (), wrap: tuple[str, ...] = (),
                   groups: tuple[tuple[str, tuple[str, ...]], ...] = ()) -> dict[str, str]:
    """CSS classes per column, the same for every table on the site. num: a number, right-aligned. w: a sentence
    that may wrap. sp: extra space on the left, because the column before it is a right-aligned number that would
    otherwise sit against this one. g: a thin divider on the left, only where a named group of columns starts
    after another group. Spacing first; a divider never sits between ordinary columns."""
    starts = {group[0] for _, group in groups[1:]}
    out = {}
    for i, c in enumerate(cols):
        parts = ["num"] if c in numeric else ["w"] if c in wrap else []
        if i and cols[i - 1] in numeric and c not in numeric:
            parts.append("sp")
        if c in starts:
            parts.append("g")
        out[c] = " ".join(parts)
    return out


def group_header(cols: list[str], groups: tuple[tuple[str, tuple[str, ...]], ...]) -> str:
    """A header row that names groups of columns ("Filings", "Dollars"); columns outside a group get an empty cell."""
    if not groups:
        return ""
    cells, i = [], 0
    by_first = {group[0]: (label, group) for label, group in groups}
    while i < len(cols):
        if cols[i] in by_first:
            label, group = by_first[cols[i]]
            assert tuple(cols[i:i + len(group)]) == tuple(group), f"the columns of {label} are not side by side"
            first_group = label == groups[0][0]
            cells.append(f'<th class="grp{"" if first_group else " g"}" colspan="{len(group)}" scope="colgroup">{esc(label)}</th>')
            i += len(group)
        else:
            cells.append("<td></td>")
            i += 1
    return f'<tr class="groups">{"".join(cells)}</tr>'


def table(df: pd.DataFrame, numeric: tuple[str, ...] = (), wrap: tuple[str, ...] = (),
          groups: tuple[tuple[str, tuple[str, ...]], ...] = ()) -> str:
    """Small HTML table from already-formatted strings; numeric columns right-aligned with tabular figures.
    Columns named in `wrap` hold sentences and may break over lines, so the dates beside them stay on screen.
    `groups` names runs of columns that belong together: (("Filings", (...)), ("Dollars", (...)))."""
    classes = column_classes(list(df.columns), numeric, wrap, groups)

    def cls(c: str) -> str:
        return classes[c]
    head = group_header(list(df.columns), groups) + "<tr>" + "".join(
        f'<th class="{cls(c)}">{esc(c)}</th>' for c in df.columns) + "</tr>"
    rows = "".join("<tr>" + "".join(f'<td class="{cls(c)}">{esc(v)}</td>'
                                    for c, v in zip(df.columns, r, strict=True)) + "</tr>"
                   for r in df.itertuples(index=False))
    return f'<table class="tbl"><thead>{head}</thead><tbody>{rows}</tbody></table>'


def action_table(a: pd.DataFrame) -> str:
    d = pd.DataFrame({
        "Rank": a["rank"].map(str), "Entry": a.entry_number, "Importer": a.importer_name, "Route": a.route,
        "IEEPA duty": a.ieepa_duty.map(usd), "Deadline": a.deadline_date.fillna("none yet"),
        "Days left": a.days_remaining.map(days_text), "Issue": a.issue.fillna(""),
    })
    return table(d, numeric=("Rank", "IEEPA duty", "Days left"))


def nav(current: str) -> str:
    """The menu at the top of every page; the current page is marked."""
    items = []
    current = PARENT.get(current, current)
    for label, href in NAV:
        mark = ' aria-current="page"' if href == current else ""
        items.append(f'<a href="{href}"{mark}>{esc(label)}</a>')
    return f'<nav class="nav" aria-label="Pages"><div class="nav-in">{"".join(items)}</div></nav>'


def csv_link(name: str, label: str) -> str:
    """Download link to a generated list: outputs/ from reports/, site/data/ on the web host (deliver.site).
    `name` is the path under outputs/, for example "refund_action_list.csv" or "exceptions/<check>.csv"."""
    assert (OUTPUTS / name).is_file(), f"{name} is not in outputs/"
    return f'<a class="dl" href="../outputs/{name}" download>{esc(label)}</a>'


def trail(file: str) -> str:
    """The way back from a page that is not in the menu: its parent as a link, then its own name."""
    if file not in PARENT:
        return ""
    parent = PARENT[file]
    return (f'<p class="trail" id="trail"><a href="{parent}">{esc(PAGE_NAMES[parent])}</a> &gt; '
            f'<span aria-current="page">{esc(PAGE_NAMES[file])}</span></p>\n')


def topic_header(key: str, file: str, tx: dict, question: str = "") -> str:
    """Top of a page: the trail if it sits under another page, the synthetic-data tag, the page's one name as
    its heading, then the question the page answers."""
    return f"""<header id="report-header">
{trail(file)}<p class="eyebrow">All entry-level data is synthetic &middot; analysis date {esc(tx['as_of'])}</p>
<h1>{esc(PAGE_NAMES[file])}</h1>
<p class="question" id="question">{esc(question or QUESTIONS[key])}</p>
</header>"""


def chart_card(fig: go.Figure, finding: str, div_id: str, *, first: bool = True, horizontal: bool = False,
               diverging: bool = False, note: str = "") -> str:
    """A chart as it goes on a page: a heading that states the finding, the chart after deliver.charts.standard
    has checked it, and an optional note (already HTML). `first` is true for the first chart of a page, which
    loads plotly.js. Fixed div ids keep the committed HTML stable between runs."""
    assert re.search(r"\d", finding) and len(finding) <= 150, f"a chart heading states a finding with a number: {finding!r}"
    standard(fig, horizontal=horizontal, diverging=diverging)
    div = fig.to_html(full_html=False, include_plotlyjs=("cdn" if first else False), div_id=f"{div_id}-1",
                      config={"displaylogo": False, "displayModeBar": False, "responsive": True})
    return f'<h2 class="finding" id="{div_id}-finding">{esc(finding)}</h2>{div}{note}'


CSS = """
:root { color-scheme: light; --bg:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e; --ink3:#6f6e69; --line:#e6e5e1;
  --card:#ffffff; --accent:#2a78d6; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { color-scheme: dark; --bg:#1a1a19;
  --ink:#f0efec; --ink2:#c3c2b7; --ink3:#a3a299; --line:#3a3936; --card:#222220; --accent:#3987e5; } }
:root[data-theme="dark"] { color-scheme: dark; --bg:#1a1a19; --ink:#f0efec; --ink2:#c3c2b7; --ink3:#a3a299;
  --line:#3a3936; --card:#222220; --accent:#3987e5; }
* { box-sizing: border-box; }
body { background: var(--bg); color: var(--ink); font-family: Inter, system-ui, -apple-system, sans-serif;
  margin: 0; font-size: 14px; }
main { max-width: 1120px; margin: 0 auto; padding: 20px 16px 40px; }
a { color: var(--accent); }
.nav { background: var(--card); border-bottom: 1px solid var(--line); }
.nav-in { max-width: 1120px; margin: 0 auto; padding: 0 16px; display: flex; flex-wrap: wrap; gap: 0 20px; }
.nav a { color: var(--ink2); text-decoration: none; font-size: 13.5px; padding: 10px 0 8px;
  border-bottom: 2px solid transparent; white-space: nowrap; }
.nav a:hover { color: var(--ink); }
.nav a[aria-current="page"] { color: var(--ink); font-weight: 600; border-bottom-color: var(--accent); }
.question { font-size: 15px; line-height: 1.45; color: var(--ink2); margin: 4px 0 0; max-width: 900px; }
.dl { font-weight: 600; }
.lead { font-size: 15px; line-height: 1.45; margin: -6px 0 14px; max-width: 900px; }
.btn { display: inline-block; background: var(--accent); color: #fff; text-decoration: none; font-weight: 600;
  font-size: 14px; padding: 8px 14px; border-radius: 6px; margin-top: 10px; }
.tbl.wrap th, .tbl.wrap td { white-space: normal; vertical-align: top; line-height: 1.45; }
.tbl.wrap td:first-child, .tbl.wrap tr.total td { color: var(--ink); font-weight: 600; }
.tbl.wrap .num { white-space: nowrap; }
.tbl.wrap .sub { display: block; font-weight: 400; color: var(--ink3); font-size: 12px; white-space: normal; }
.tbl.wrap .src { display: block; color: var(--ink3); font-size: 12px; margin-top: 3px; }
main > section.card { margin-bottom: 14px; }
main.home { padding-top: 8px; } .home footer { margin-top: 8px; padding-top: 6px; }
.home h1 { font-size: 30px; margin: 4px 0 2px; }
.byline { font-size: 14px; color: var(--ink2); margin: 0 0 10px; }
.finding { font-size: 15px; line-height: 1.35; margin: 0 0 6px; max-width: 760px; }
.lede { font-size: 18px; line-height: 1.4; margin: 0 0 8px; max-width: 840px; }
.cards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 10px 0 12px; }
.qcard { display: flex; flex-direction: column; background: var(--card); border: 1px solid var(--line);
  border-radius: 8px; padding: 10px 14px; color: var(--ink); text-decoration: none; }
@supports (grid-template-rows: subgrid) { .qcard { display: grid; grid-template-rows: subgrid; grid-row: span 5;
  row-gap: 0; } }
.qcard:hover, .qcard:focus-visible { border-color: var(--accent); }
.qcard h2 { font-size: 16px; margin: 0 0 6px; color: var(--accent); }
.qcard .q { font-size: 13.5px; line-height: 1.4; margin: 0 0 8px; flex: 1 0 auto; }
.qcard .v { font-size: 30px; font-weight: 650; font-variant-numeric: tabular-nums; }
.qcard .l { font-size: 12.5px; color: var(--ink2); }
.qcard .in { font-size: 12.5px; line-height: 1.45; color: var(--ink3); margin: 8px 0 0; padding-top: 8px;
  border-top: 1px solid var(--line); }
.flow { display: grid; grid-template-columns: 1.35fr 1fr 1fr 0.85fr; gap: 28px; margin: 0; padding: 0;
  list-style: none; }
.fbox { position: relative; background: var(--card); border: 1px solid var(--line); border-radius: 8px;
  padding: 8px 12px; font-size: 13px; line-height: 1.45; color: var(--ink2); }
.fbox h3 { font-size: 11.5px; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase;
  color: var(--ink3); margin: 0 0 6px; }
.fbox h3 .n { display: inline-flex; align-items: center; justify-content: center; width: 18px; height: 18px;
  border-radius: 50%; background: var(--accent); color: #fff; font-size: 11px; letter-spacing: 0;
  margin-right: 6px; }
.fbox p { margin: 0; }
.inputs { margin: 0; } .inputs div { display: flex; justify-content: space-between; gap: 10px; }
.inputs dt { color: var(--ink); font-weight: 600; } .inputs dd { margin: 0; color: var(--ink3); text-align: right; }
.farrow { position: absolute; right: -25px; top: 50%; margin-top: -10px; width: 20px; height: 20px;
  color: var(--ink3); }
.links { display: flex; flex-wrap: wrap; gap: 4px 18px; }
.fine { font-size: 11px; color: var(--ink3); margin: 3px 0 0; }
.eyebrow { font-size: 12px; color: var(--ink3); margin: 0; }
.trail { font-size: 13px; color: var(--ink2); margin: 0 0 6px; } .trail span { color: var(--ink); font-weight: 600; }
h1 { font-size: 24px; margin: 4px 0 2px; letter-spacing: -0.01em; }
h2 { font-size: 15px; margin: 0 0 6px; }
.notice { font-size: 12.5px; color: var(--ink2); margin: 0 0 14px; }
.headline { font-size: 20px; line-height: 1.35; font-weight: 600; margin: 10px 0 14px; max-width: 900px; }
.tiles { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 0 0 14px; }
.tile { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; }
.tile .v { font-size: 28px; font-weight: 650; font-variant-numeric: tabular-nums; }
.tile .l { font-size: 13px; color: var(--ink); margin-top: 2px; } .tile .s { font-size: 12px; color: var(--ink3); }
.row { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 1fr); gap: 12px; margin-bottom: 14px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px;
  overflow-x: auto;
  /* a soft shadow at an edge while more of a wide table lies beyond it, so sideways scrolling is not missed */
  background: linear-gradient(to right, var(--card) 40%, transparent) left center / 30px 100% no-repeat local,
    linear-gradient(to left, var(--card) 40%, transparent) right center / 30px 100% no-repeat local,
    linear-gradient(to right, rgba(0, 0, 0, 0.14), transparent) left center / 12px 100% no-repeat scroll,
    linear-gradient(to left, rgba(0, 0, 0, 0.14), transparent) right center / 12px 100% no-repeat scroll,
    var(--card); }
.side .v { font-size: 26px; font-weight: 650; font-variant-numeric: tabular-nums; }
.side p { color: var(--ink2); font-size: 12.5px; line-height: 1.45; margin: 4px 0 0; }
.side hr { border: 0; border-top: 1px solid var(--line); margin: 12px 0; }
.side .v2 { font-size: 18px; font-weight: 600; font-variant-numeric: tabular-nums; }
.tbl { border-collapse: collapse; font-size: 12.5px; width: 100%; }
.tbl th, .tbl td { padding: 5px 10px; border-bottom: 1px solid var(--line); text-align: left; white-space: nowrap; }
.tbl .sp { padding-left: 24px; }
.tbl .g { border-left: 1px solid var(--line); padding-left: 14px; }
.tbl tr.groups th, .tbl tr.groups td { border-bottom: 0; padding-bottom: 0; }
.tbl th.grp { text-align: center; font-size: 11.5px; letter-spacing: 0.04em; text-transform: uppercase;
  color: var(--ink3); }
.tbl th { color: var(--ink); font-weight: 600; white-space: normal; vertical-align: bottom; }
.tbl td { color: var(--ink2); } .tbl td.w { white-space: normal; min-width: 150px; }
.tbl .num { text-align: right; font-variant-numeric: tabular-nums; }
.note { color: var(--ink2); font-size: 13.5px; line-height: 1.5; margin: 10px 0 0; max-width: 900px; }
footer { border-top: 1px solid var(--line); margin-top: 18px; padding-top: 10px; font-size: 12px;
  color: var(--ink3); line-height: 1.6; }
.full h2 { font-size: 18px; margin: 30px 0 8px; border-top: 1px solid var(--line); padding-top: 18px; }
.full h2.finding { font-size: 15px; margin: 0 0 6px; border-top: 0; padding-top: 0; }
.full h3 { font-size: 15px; margin: 18px 0 6px; } .full p { color: var(--ink2); line-height: 1.5; max-width: 860px; }
.full .card { margin: 10px 0; }
@media (max-width: 980px) { .cards { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 860px) { .flow { grid-template-columns: 1fr; }
  .farrow { right: auto; left: 50%; top: auto; bottom: -25px; margin: 0 0 0 -10px; transform: rotate(90deg); } }
@media (max-width: 760px) { .tiles, .row { grid-template-columns: 1fr; } .headline { font-size: 18px; }
  .nav-in { gap: 0 16px; }
  .tbl.wrap, .tbl.wrap tbody { display: block; width: 100%; } .tbl.wrap colgroup, .tbl.wrap thead { display: none; }
  .tbl.wrap tr { display: block; padding: 8px 0;
    border-bottom: 1px solid var(--line); }
  .tbl.wrap td { display: grid; grid-template-columns: 92px minmax(0, 1fr); gap: 10px; border: 0; padding: 3px 0;
    text-align: left; }
  .tbl.wrap td::before { content: attr(data-label); color: var(--ink3); font-weight: 400; }
  .tbl.wrap td > * { grid-column: 2; } .tbl.wrap td:empty { display: none; } }
@media (max-width: 560px) { .cards { grid-template-columns: 1fr; } .home h1 { font-size: 25px; }
  .lede { font-size: 16.5px; } }
"""


def icon_svg() -> str:
    """The site icon: a ranked list (three bars, longest first) on the accent color."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" '
            f'fill="{SERIES[0]}"/><rect x="14" y="16" width="36" height="8" fill="#fff"/>'
            f'<rect x="14" y="28" width="26" height="8" fill="#fff"/>'
            f'<rect x="14" y="40" width="16" height="8" fill="#fff"/></svg>\n')


def icon_png(size: int = 256) -> bytes:
    """The same icon as a PNG, for link previews and devices that do not take an SVG icon. Written with the
    standard library so the bytes are the same on every build."""
    s, r = size / 64, 12 * size / 64
    accent = bytes(int(SERIES[0][i:i + 2], 16) for i in (1, 3, 5))
    bars = [(14, 16, 36), (14, 28, 26), (14, 40, 16)]

    def inside(x: float, y: float) -> bool:  # the rounded square
        cx, cy = min(max(x, r), size - r), min(max(y, r), size - r)
        return (x - cx) ** 2 + (y - cy) ** 2 <= r * r

    rows = bytearray()
    for py in range(size):
        rows.append(0)  # filter type of the scanline
        for px in range(size):
            cover = sum(inside(px + dx, py + dy) for dx in (0.25, 0.75) for dy in (0.25, 0.75)) / 4
            x, y = (px + 0.5) / s, (py + 0.5) / s
            white = any(bx <= x < bx + w and by <= y < by + 8 for bx, by, w in bars)
            rows += (b"\xff\xff\xff" if white else accent) + bytes([round(255 * cover)])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


# What each page is for (DECISIONS.md D106): its reader, what they know after 30 seconds and what they do next.
# `next` is the link or download that carries the next action; it has to sit before the page's second section.
# `lead_words` is the most the page may say before its first list or table, and `words` its whole length.
# tests/test_site.py holds every page to this table.
PAGE_JOBS = {
    HOME_FILE: {"reader": "the reviewer arriving with no walkthrough",
                "knows": "the project turns customs entries into four work lists with dollars and deadlines, from "
                         "sourced rules on synthetic data",
                "does": "opens the page closest to their own work", "next": 'class="qcard"', "lead_words": 60,
                "words": 340},
    CALENDAR_FILE: {"reader": "the trade analyst",
                    "knows": "how many filings fall due in the next 30 days for each importer and broker",
                    "does": "downloads that importer's calendar", "next": "filing_calendar.csv", "lead_words": 185,
                    "words": 660},
    CORRECTIONS_FILE: {"reader": "the trade analyst",
                       "knows": "how much duty can still be corrected in each direction and which lines run out of "
                                "time first",
                       "does": "sends each broker its request sheet", "next": "psc_requests_by_broker.csv",
                       "lead_words": 210, "words": 1030},
    DRAWBACK_FILE: {"reader": "the trade analyst preparing a claim",
                    "knows": "how much is ready to claim, how much follows another filing or waits on records, and "
                             "why that is less than the duty paid",
                    "does": "downloads the ledger and closes the proof gaps that hold the most money",
                    "next": "drawback_matches.csv", "lead_words": 165, "words": 1320},
    TARIFFS_FILE: {"reader": "the compliance director",
                   "knows": "which tariffs apply after IEEPA, what was paid under each, which are legally unsettled "
                            "and how much was filed wrong",
                   "does": "sends the filing errors to corrections and decides whether to protect a Section 122 refund",
                   "next": f'href="{S122_FILE}"', "lead_words": 165, "words": 1080},
    S122_FILE: {"reader": "the trade analyst acting on the director's decision",
                "knows": "no refund is due yet, which entries liquidate first and the last day to ask for an "
                         "extension on each",
                "does": "files the extension requests on the 30-day sheet", "next": "s122_liquidating_30d.csv",
                "lead_words": 200, "words": 1410},
    SUMMARY_FILE: {"reader": "the trade analyst and the director together",
                   "knows": "how much IEEPA duty is ready to claim, how much is due within 90 days and how much "
                            "needs a step first",
                   "does": "files the claims at the top of the list and clears the errors blocking the rest",
                   "next": "refund_action_list.csv", "lead_words": 215, "words": 650},
    FULL_FILE: {"reader": "the data analyst reviewing the work",
                "knows": "this is the evidence behind the other pages, and where the table behind a figure is",
                "does": "checks one number against its table or goes to the code", "next": ">Code</a>",
                "lead_words": 185, "words": 1020},
}

OG_TYPE = '<meta property="og:type" content="website">'  # deliver.site adds the page URL and image after it


def not_found_page() -> str:
    """What a wrong address shows: the menu (from page()), a plain sentence and every page by name."""
    links = "".join(f'<li><a href="{f}">{esc(SITE_TITLE if f == HOME_FILE else name)}</a></li>'
                    for f, name in PAGE_NAMES.items())
    return f"""
<main>
<header id="report-header">
<h1>Page not found</h1>
<p class="question" id="question">There is no page at this address. These are the pages of this site:</p>
</header>
<ul class="note" id="all-pages" style="margin:0 0 0 18px;padding:0">{links}</ul>
<footer id="report-footer">All entry-level data is synthetic. Not legal advice; not affiliated with any firm.</footer>
</main>"""


def page(title: str, body: str, current: str, description: str, index: bool = True) -> str:
    """One HTML page: title, description and link-preview tags, the shared menu with `current` marked, the body.
    `index=False` asks search engines to leave the page out (the not-found page)."""
    t, d = esc(title), esc(description)
    robots = "" if index else '\n<meta name="robots" content="noindex">'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{t}</title>{robots}
<meta name="description" content="{d}">
{OG_TYPE}<meta property="og:site_name" content="{esc(SITE_TITLE)}">
<meta property="og:title" content="{t}"><meta property="og:description" content="{d}">
<meta name="twitter:card" content="summary">
<link rel="icon" href="{FAVICON}" type="image/svg+xml"><link rel="apple-touch-icon" href="{ICON_PNG}">
<style>{CSS}</style></head><body>{nav(current)}{body}
<script>
(function() {{
  if (!window.Plotly) return;
  // on a narrow screen, value labels of the charts that ask for it stand upright so they do not run together
  if (window.innerWidth < 640) document.querySelectorAll('.js-plotly-plot').forEach(function(gd) {{
    if (gd.layout.meta && gd.layout.meta.narrow_text)
      Plotly.restyle(gd, {{textangle: -90, 'textfont.size': 10}}).then(function() {{
        var r = gd.layout.yaxis.range;  // upright labels are taller: give them room above and below
        Plotly.relayout(gd, {{'xaxis.tickangle': -90, 'xaxis.tickfont.size': 10,
                             'yaxis.range': [r[0] * 1.3, r[1] * 1.12]}}); }});
  }});
  var dark = (document.documentElement.getAttribute('data-theme') === 'dark') ||
    (document.documentElement.getAttribute('data-theme') !== 'light' &&
     window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
  if (!dark) return;
  var pal = {json.dumps(SERIES_DARK)}, light = {json.dumps(SERIES)};
  document.querySelectorAll('.js-plotly-plot').forEach(function(gd) {{
    Plotly.relayout(gd, {{'font.color': '#c3c2b7', 'title.font.color': '#f0efec',
      'yaxis.gridcolor': '#3a3936', 'xaxis.gridcolor': '#3a3936', 'xaxis.linecolor': '#3a3936'}});
    gd.data.forEach(function(tr, i) {{
      var c = tr.marker && tr.marker.color; var k = light.indexOf(c);
      if (k >= 0) Plotly.restyle(gd, {{'marker.color': pal[k], 'marker.line.color': '#222220'}}, [i]);
    }});
  }});
}})();
</script></body></html>"""


# ---------- home page ----------

def home_flow() -> str:
    """"How it works" as four boxes with arrows: what goes in, the two things done to it, what comes out. Real
    text in an ordered list, so it reads in order without styles; the arrows are decoration."""
    arrow = ('<svg class="farrow" aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M4 12h15M13 6l6 '
             '6-6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
             'stroke-linejoin="round"/></svg>')
    inputs = "".join(f"<div><dt>{esc(name)}</dt><dd>{esc(use)}</dd></div>" for name, use in FLOW_INPUTS)
    boxes = [f'<li class="fbox" id="flow-in"><h3>What goes in</h3><dl class="inputs">{inputs}</dl>{arrow}</li>']
    for i, (key, number, head, text) in enumerate(FLOW_STEPS):
        n = f'<span class="n">{number}</span>' if number else ""
        last = i == len(FLOW_STEPS) - 1
        body = esc(text)
        if key == "flow-out":   # the calendar is in the menu too; here its own words are the way to it
            assert body.count(FLOW_LINK) == 1, "the last box no longer names the filing calendar"
            body = body.replace(FLOW_LINK, f'<a href="{CALENDAR_FILE}">{FLOW_LINK}</a>')
        boxes.append(f'<li class="fbox" id="{key}"><h3>{n}{esc(head)}</h3><p>{body}</p>{"" if last else arrow}</li>')
    return f'<ol class="flow" aria-label="{esc(FLOW_ALT)}">{"".join(boxes)}</ol>'


def byline(author: dict) -> str:
    """The name under the home page title, with the LinkedIn and email links beside it when they are configured."""
    if not author["name"]:
        return ""
    links = ""
    if author["linkedin"]:
        links += f' &middot; <a id="linkedin" href="{esc(author["linkedin"])}">LinkedIn</a>'
    if author["email"]:
        links += f' &middot; <a id="email" href="mailto:{esc(author["email"])}">Email</a>'
    return f'<p class="byline" id="byline">{esc(author["name"])}{links}</p>'


def home_page(tx: dict, author: dict) -> str:
    """One screen: what the project does, the four topic pages as cards (one number each), how it works."""
    cards = "".join(f"""<a class="qcard" id="card-{t['key']}" href="{t['file']}">
<h2>{esc(t['title'])}</h2>
<p class="q">{esc(t['question'])}</p>
<div class="v">{esc(tx[t['value']])}</div>
<div class="l">{esc(t['label'])}</div>
<p class="in">{esc(t['inside'])}</p>
</a>
""" for t in TOPICS)
    return f"""
<main class="home">
<header id="report-header">
<h1>{esc(SITE_TITLE)}</h1>
{byline(author)}
<p class="lede" id="lede">{esc(SITE_SENTENCE)}</p>
<p class="notice" id="synthetic">All entry-level data is synthetic. The tariff rules, rates and deadlines are real
and sourced.</p>
</header>
<section class="cards" id="cards" aria-label="The four questions">
{cards}</section>
<section id="how">
<h2>How it works</h2>
{home_flow()}
</section>
<footer id="report-footer">
<div class="links" id="more-links"><a href="{S122_FILE}">{esc(PAGE_NAMES[S122_FILE])}</a>
<a href="{FULL_FILE}">{esc(PAGE_NAMES[FULL_FILE])}</a> <a href="../SOURCES.md">Sources</a></div>
<p class="fine" id="disclaimer">Not legal advice. Not affiliated with any firm.</p>
</footer>
</main>"""


# ---------- IEEPA refunds page ----------

NOTE_ROUTE = "Review filing first"  # its dated amount is too small to draw; the page states it in a note


def summary_deadlines(t: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """IEEPA page chart data: duty by deadline month for the routes that are drawn, cut after the last month that
    has any, and the dated amount of the route left to the note."""
    p = deadline_frame(t)
    note = p[NOTE_ROUTE] if NOTE_ROUTE in p.columns else pd.Series(0.0, index=p.index)
    main = p.drop(columns=[NOTE_ROUTE], errors="ignore")
    total = main.sum(axis=1)
    if (total > 0).any():
        main = main.loc[:total[total > 0].index.max()]
    return main, note[note > 0]


def chart_summary_deadlines(main: pd.DataFrame, height: int = 290) -> go.Figure:
    """Columns from zero, one per deadline month, with the month's total on the cap."""
    x = [mth.strftime("%b %Y") for mth in main.index]
    total = main.sum(axis=1)
    fig = go.Figure()
    for r in main.columns:
        fig.add_bar(x=x, y=main[r], name=r, customdata=[usd(v) for v in main[r]],
                    marker={"color": ROUTE_COLORS[r], "line": {"color": SURFACE, "width": 2}},
                    hovertemplate="%{x}<br>" + r + ": %{customdata}<extra></extra>")
    total_labels(fig, x, total)
    fig.update_layout(barmode="stack", showlegend=len(main.columns) > 1)  # one series: the heading names it
    style(fig, None, height)
    fig.update_yaxes(range=[0, float(total.max()) * 1.15])
    return fig


def summary_page(tx: dict, t: pd.DataFrame, a: pd.DataFrame) -> str:
    main, noted = summary_deadlines(t)
    total = main.sum(axis=1)
    what = "CAPE claims" if list(main.columns) == ["Claim in CAPE"] else "refund claims"
    finding = (f"{usd(total.sum())} of {what} fall due by {main.index.max().strftime('%B %Y')}; "
               f"{total.idxmax().strftime('%B')} is the heaviest month ({usd(total.max())})")
    deadline_note = "IEEPA duty by the month of the filing deadline."
    if len(noted):
        n = int(((t.route == NOTE_ROUTE) & t.days_remaining.notna() & (t.days_remaining >= 0)).sum())
        deadline_note += (f" Not drawn: {usd(noted.sum())} on {n:,} entries on the {NOTE_ROUTE} route, with deadlines "
                          f"from {noted.index.min().strftime('%B')} to {noted.index.max().strftime('%B %Y')}.")
    return f"""
<main>
{topic_header("ieepa", SUMMARY_FILE, tx)}
<p class="headline" id="headline">{esc(tx['headline_sentence'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['ieepa_ready'])}</div><div class="l">ready to claim</div>
<div class="s">{esc(tx['ieepa_ready_entries'])} entries on the CAPE route with no filing error flagged;
{esc(tx['ieepa_ready_90d'])} of it has a deadline within 90 days</div></div>
<div class="tile"><div class="v">{esc(tx['urgent_90d'])}</div><div class="l">deadline within 90 days</div>
<div class="s">{esc(tx['urgent_90d_entries'])} entries; {esc(tx['due7_duty'])} due within 7 days;
{esc(tx['ieepa_step_90d'])} of it needs a step first</div></div>
<div class="tile"><div class="v">{esc(tx['ieepa_step'])}</div><div class="l">needs a step first</div>
<div class="s">{esc(tx['ieepa_step_entries'])} entries with a filing error flagged. Settling it before the claim is
this project's rule; CBP's own instruction is that a correction go before a CAPE claim</div></div>
</section>
<section class="card" id="actions">
<h2>Top 10 actions</h2>
<p class="note" style="margin:0 0 6px">Ranked by deadline (within 7 days, 8 to 30, 31 to 90, over 90, none yet),
then by IEEPA duty within each group. {csv_link("refund_action_list.csv", "Download the ranked list (CSV)")}: one
row per entry ({len(a):,} rows), with its state. An error in the Issue column, other than the IEEPA line itself, is
on the <a href="{CORRECTIONS_FILE}#actions">corrections list</a> with its tool and last day.</p>
{action_table(a.head(10))}
</section>
<section class="row" id="deadlines">
<div class="card">{chart_card(chart_summary_deadlines(main), finding, "summary-chart")}
<p class="note" id="deadline-note" style="margin:4px 0 0">{esc(deadline_note)}</p></div>
<div class="card side" id="no-deadline" aria-label="Entries without a deadline">
<h2>No deadline yet</h2><div class="v">{esc(tx['no_deadline'])}</div>
<p>{esc(tx['no_deadline_entries'])} entries. Unliquidated entries (the 80-day CAPE clock starts at liquidation),
the CAPE Phase 3 entries of the importer with its own CIT case, and {esc(tx['route_class_duty'])} waiting for CBP to
open CAPE to class members under the 2026-12-18 court order.</p>
<hr><h2>Deadline passed</h2><div class="v2">{esc(tx['deadline_passed'])}</div>
<p>{esc(tx['deadline_passed_entries'])} entries filed with an IEEPA duty line outside the IEEPA dates; the
protest window has closed.</p>
</div>
</section>
<section class="card" id="rules-as-of">
<h2>Rules as of {esc(tx['as_of'])}</h2>
<p class="note" id="rules-note" style="margin:0">{esc(tx['rules_as_of_note'])}</p>
</section>
<p class="note" id="trust"><b>Can the data be trusted?</b> {esc(tx['trust_sentence'])} The scorecard is in the
<a href="{FULL_FILE}#checks">full report</a>.</p>
<footer id="report-footer">
All entry-level data is synthetic: three fictional importers, with fictional entries, parts, invoices and exports.
HTS numbers, Chapter 99 headings, duty rates and refund rules are real and sourced. Not legal advice; not affiliated
with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a> &middot;
<a href="{FULL_FILE}">Full report</a>
</footer>
</main>"""


# ---------- full report (appendix) ----------

def chart_by_importer(t: pd.DataFrame) -> tuple[go.Figure, str]:
    """IEEPA duty by importer, stacked by route, with each importer's total at the end of its bar."""
    p = t.pivot_table(index="importer_name", columns="route", values="ieepa_duty", aggfunc="sum").fillna(0)
    p = p.loc[p.sum(axis=1).sort_values(ascending=False).index]
    fig = go.Figure()
    for r in ROUTE_ORDER:
        if r in p:
            fig.add_bar(y=list(p.index), x=p[r], name=r, orientation="h", customdata=[usd(v) for v in p[r]],
                        marker={"color": ROUTE_COLORS[r], "line": {"color": SURFACE, "width": 2}},
                        hovertemplate="%{y}<br>" + r + ": %{customdata}<extra></extra>")
    total = p.sum(axis=1)
    total_labels(fig, list(p.index), total, horizontal=True)
    fig.update_layout(barmode="stack")
    style(fig, None, 260, yfmt="")
    fig.update_xaxes(tickformat="$~s", gridcolor=GRID, showgrid=True, range=[0, float(total.max()) * 1.15])
    fig.update_yaxes(showgrid=False, autorange="reversed", automargin=True, ticksuffix="  ")
    return fig, f"{total.index[0]} paid the most IEEPA duty: {usd(total.iloc[0])} of {usd(total.sum())}"


def chart_monthly(con, ended: str) -> tuple[go.Figure, str]:
    """IEEPA duty by entry month, one labeled column per month."""
    m = con.execute("""SELECT entry_month, SUM(ieepa_duty) AS duty FROM marts.ieepa_by_program_month
                       GROUP BY 1 HAVING SUM(ieepa_duty) > 0 ORDER BY 1""").df()
    x = [pd.Period(mth).strftime("%b %Y") for mth in m.entry_month]
    fig = go.Figure(go.Bar(x=x, y=m.duty, marker={"color": SERIES[0]}, name="IEEPA duty",
                           text=[usd(v) for v in m.duty], textposition="outside", cliponaxis=False,
                           constraintext="none", customdata=[usd(v) for v in m.duty],
                           hovertemplate="%{x}: %{customdata}<extra></extra>"))
    style(fig, None, 300)
    fig.update_yaxes(range=[0, float(m.duty.max()) * 1.15])
    peak = m.loc[m.duty.idxmax()]
    return fig, (f"IEEPA duty peaked in {pd.Period(peak.entry_month).strftime('%B %Y')} at {usd(peak.duty)}; "
                 f"collection ended on {ended}")


def chart_programs(con) -> tuple[go.Figure, str]:
    """IEEPA duty by program, largest first, each bar labeled."""
    m = con.execute("""SELECT ieepa_program, SUM(ieepa_duty) AS duty FROM marts.ieepa_by_program_month
                       GROUP BY 1 HAVING SUM(ieepa_duty) > 0 ORDER BY 2 DESC""").df()
    names = [PROGRAM_LABELS.get(c, c) for c in m.ieepa_program]
    fig = go.Figure(go.Bar(y=names, x=m.duty, orientation="h", marker={"color": SERIES[0]}, name="IEEPA duty",
                           text=[usd(v) for v in m.duty], textposition="outside", cliponaxis=False,
                           customdata=[usd(v) for v in m.duty], hovertemplate="%{y}: %{customdata}<extra></extra>"))
    style(fig, None, 60 + 30 * len(m), yfmt="")
    fig.update_xaxes(tickformat="$~s", gridcolor=GRID, showgrid=True, range=[0, float(m.duty.max()) * 1.15])
    fig.update_yaxes(showgrid=False, autorange="reversed", automargin=True, ticksuffix="  ")
    return fig, f"{names[0]} is the largest of {len(m)} IEEPA programs: {usd(m.duty.iloc[0])} of {usd(m.duty.sum())}"


def chart_scorecard(sc: pd.DataFrame) -> tuple[go.Figure, str]:
    """Share of planted errors each check caught (recall), lowest first; precision is in the table below."""
    d = sc[sc.injected > 0].sort_values("recall")
    names = [CHECK_PHRASES[c] for c in d.check_id]
    fig = go.Figure(go.Bar(y=names, x=d.recall, orientation="h", marker={"color": SERIES[0]}, name="Recall",
                           text=[f"{v:.1%}" for v in d.recall], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{text}<extra></extra>"))
    style(fig, None, 60 + 34 * len(d), yfmt="")
    fig.update_xaxes(tickformat=".0%", gridcolor=GRID, showgrid=True, range=[0, 1.12])
    fig.update_yaxes(showgrid=False, automargin=True, ticksuffix="  ")
    good = int((d.recall >= 0.95).sum())
    return fig, (f"{good} of {len(d)} checks catch at least 95% of their planted errors; the lowest is "
                 f"\"{names[0]}\" at {d.recall.iloc[0]:.1%}")


TARIFF_GROUPS = [("Section 122", ("SECTION_122",), SERIES[3]),
                 ("Section 301, 2026 actions", ("SECTION_301_FL", "SECTION_301_BR"), SERIES[4]),
                 ("Section 232", ("SECTION_232_AUTO_PARTS", "SECTION_232_METALS"), SERIES[6])]


def chart_tariffs_monthly(by_prog: pd.DataFrame) -> tuple[go.Figure, str]:
    """Duty under the 2026 tariffs by entry month, in three groups, with the month's total on top. The China
    Section 301 duties, IEEPA and the base duty are not 2026 tariffs and are not drawn."""
    codes = [c for _, group, _ in TARIFF_GROUPS for c in group]
    d = by_prog[by_prog.duty_program.isin(codes) & (by_prog.duty > 0)]
    p = d.pivot_table(index="entry_month", columns="duty_program", values="duty", aggfunc="sum").fillna(0)
    p = p.reindex(pd.period_range(p.index.min(), p.index.max(), freq="M").strftime("%Y-%m"), fill_value=0)
    x = [pd.Period(mth).strftime("%b %Y") for mth in p.index]
    fig = go.Figure()
    for label, group, color in TARIFF_GROUPS:
        y = p[[c for c in group if c in p.columns]].sum(axis=1)
        fig.add_bar(x=x, y=y, name=label, customdata=[usd(v) for v in y],
                    marker={"color": color, "line": {"color": SURFACE, "width": 1}},
                    hovertemplate="%{x}<br>" + label + ": %{customdata}<extra></extra>")
    total = p.sum(axis=1)
    total_labels(fig, x, total)
    fig.update_layout(barmode="stack")
    style(fig, None, 320)
    fig.update_yaxes(range=[0, float(total.max()) * 1.15])
    peak = total.idxmax()
    return fig, (f"{pd.Period(peak).strftime('%B %Y')} was the heaviest month under the 2026 tariffs: "
                 f"{usd(total.max())} of {usd(total.sum())}")


def chart_scenarios(sc: pd.DataFrame) -> tuple[go.Figure, str]:
    """Landed cost change by scenario and importer against today's duty stack, each bar labeled."""
    order = list(sc.groupby("scenario").landed_cost_change_pct.max().sort_values(ascending=False).index)
    fig = go.Figure()
    for i, imp in enumerate(IMPORTER_NAMES):
        v = sc[sc.importer_id == imp].set_index("scenario").landed_cost_change_pct.reindex(order).fillna(0) / 100
        fig.add_bar(y=order, x=v, name=IMPORTER_NAMES[imp], orientation="h", marker={"color": SERIES[i]},
                    text=[f"{x:.1%}" if x else "" for x in v], textposition="outside", cliponaxis=False,
                    hovertemplate="%{y}<br>" + IMPORTER_NAMES[imp] + ": %{x:.1%}<extra></extra>")
    fig.update_layout(barmode="group")
    style(fig, None, 90 + 62 * len(order), yfmt="")
    top = sc.loc[sc.landed_cost_change_pct.idxmax()]
    fig.update_xaxes(tickformat=".0%", gridcolor=GRID, showgrid=True, range=[0, float(top.landed_cost_change_pct) / 100 * 1.2])
    fig.update_yaxes(showgrid=False, autorange="reversed", automargin=True, ticksuffix="  ")
    return fig, (f"\"{top.scenario}\" raises landed cost the most: {top.landed_cost_change_pct / 100:.1%} for "
                 f"{IMPORTER_NAMES[top.importer_id]}")


def full_page(m: dict, t: pd.DataFrame) -> str:
    """The evidence behind the pages, and only what no topic page shows: how well the checks perform, where the
    IEEPA duty came from, what the class order moved, USMCA claims not made and the tariff scenarios."""
    tx = m["text"]
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    sc = pd.read_csv(OUTPUTS / "dq_scorecard.csv")
    scen = pd.read_csv(OUTPUTS / "scenario_by_importer.csv")
    stack = yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())
    ended = next(p for p in stack["programs"] if p["id"] == "IEEPA")["window"]["end"]   # the rules file's date
    charts = [chart_scorecard(sc), chart_by_importer(t), chart_monthly(con, ended), chart_programs(con),
              chart_scenarios(scen)]
    con.close()
    # IEEPA duty on entries dated after collection ended is not a later end date: it is the filing error the
    # checks look for (a Chapter 99 line outside its dates), which the synthetic data plants on purpose
    late = t[t.entry_date > ended]
    assert set(late.route) <= {ROUTE_REVIEW}, "IEEPA duty after the end date that is not on the review route"
    late_note = (f'<p class="note" id="late-ieepa" style="margin:4px 0 0">The {esc(usd(late.ieepa_duty.sum()))} on '
                 f"{len(late):,} entries dated after {esc(ended)} is IEEPA duty filed outside its dates: planted filing "
                 f'errors, each on the "{ROUTE_REVIEW}" route.</p>') if len(late) else ""
    notes = {2: late_note}
    d = [chart_card(fig, finding, f"chart-{i + 1}", first=(i == 0), horizontal=(i != 2), note=notes.get(i, ""))
         for i, (fig, finding) in enumerate(charts)]

    s = (t.groupby(["importer_name", "route", "path_label"], as_index=False)
          .agg(entries=("entry_number", "count"), duty=("ieepa_duty", "sum"), first=("deadline_date", "min")))
    s["o"] = s.route.map(ROUTE_ORDER.index)
    s = s.sort_values(["importer_name", "o", "duty"], ascending=[True, True, False])
    summary_tbl = table(pd.DataFrame({
        "Importer": s.importer_name, "Route": s.route, "Detail": s.path_label, "Entries": s.entries.map("{:,}".format),
        "IEEPA duty": s.duty.map(usd), "Earliest deadline": s["first"].fillna("none yet")}),
        numeric=("Entries", "IEEPA duty"), wrap=("Detail",))
    score_tbl = table(pd.DataFrame({
        "Check": sc.check_id.map(CHECK_PHRASES), "Flagged": sc.flagged.map("{:,}".format),
        "Planted": sc.injected.map("{:,}".format), "Caught": sc.true_positives.map("{:,}".format),
        "Precision": sc.precision.map("{:.3f}".format), "Recall": sc.recall.map("{:.3f}".format)}),
        numeric=("Flagged", "Planted", "Caught", "Precision", "Recall"))
    before = {r["route"]: r for r in m["analytics"]["routes_before_class_order"]}
    now = m["by_route"]
    moved_tbl = table(pd.DataFrame({
        "Route": ROUTE_ORDER,
        "Before the order": [usd(before.get(r, {}).get("ieepa_duty", 0)) for r in ROUTE_ORDER],
        "Entries before": [f"{before.get(r, {}).get('entries', 0):,}" for r in ROUTE_ORDER],
        "With the order": [usd(now.get(r, {}).get("duty", 0)) for r in ROUTE_ORDER],
        "Entries with": [f"{now.get(r, {}).get('entries', 0):,}" for r in ROUTE_ORDER]}),
        numeric=("Before the order", "Entries before", "With the order", "Entries with"))
    fta = pd.read_csv(OUTPUTS / "fta_summary.csv")
    fta_tbl = table(pd.DataFrame({
        "Importer": fta.importer_id.map(IMPORTER_NAMES), "Utilization": fta.utilization_rate.map("{:.1%}".format),
        "Missed lines": fta.missed_lines.map("{:,}".format), "Missed value": fta.missed_value.map(usd),
        "Duty overpaid": fta.base_duty_overpaid.map(usd), "Still inside the claim year": fta.base_duty_recoverable.map(usd),
        "IEEPA duty on these lines": fta.ieepa_duty_on_missed.map(usd),
        "2026 stack duty a claim would have avoided": fta.stack_duty_avoidable.map(usd)}),
        numeric=("Utilization", "Missed lines", "Missed value", "Duty overpaid", "Still inside the claim year",
                 "IEEPA duty on these lines", "2026 stack duty a claim would have avoided"))
    return f"""
<main class="full">
{topic_header("full", FULL_FILE, tx,
              "How well do the checks work, and what sits behind the figures on the other pages?")}
<p id="intro">The evidence behind the pages, and what they leave out: how the checks score against planted errors, where the IEEPA duty came
from, what the 2026-12-18 class order moved, USMCA claims that were not made, and the tariff scenarios. The data is
{esc(tx['lines'])} synthetic entry lines for three fictional importers, {esc(tx['data_start'])} to
{esc(tx['data_end'])}; the rules are real and listed in SOURCES.md.</p>
<h2 id="checks">Do the checks find the errors?</h2>
<p>{esc(tx['exceptions_total'])} exceptions across {esc(tx['checks'])} checks. Scored against the planted-defect log:
pooled recall {esc(tx['pooled_recall'])} and precision {esc(tx['pooled_precision'])}; mean per-check precision
{esc(tx['macro_precision'])} and recall {esc(tx['macro_recall'])}. Misses are deliberate hard cases: undervaluation
of 1 to 2 percent sits inside the 2 percent tolerance, and re-keyed model codes defeat the near-duplicate rule (fuzzy
score alone would flag {esc(tx['fuzzy_only_pairs'])} pairs at {esc(tx['fuzzy_only_precision'])} precision).</p>
<div class="card">{d[0]}</div>
<div class="card">{score_tbl}</div>
<h2 id="ieepa-detail">Where the IEEPA duty came from, and where it stands</h2>
<p>Each entry with IEEPA duty is routed by the first matching rule in <code>config/refund_rules.yaml</code>.
The table gives the detailed rule behind each route, by importer.</p>
<div class="card">{d[1]}</div>
<div class="card">{summary_tbl}</div>
<div class="card">{d[2]}</div>
<div class="card">{d[3]}</div>
<h2 id="class-order">What the 2026-12-18 class order moved</h2>
<p>{esc(tx['what_moved_sentence'])} The same entries on the same date, routed with and without the new rule. The
government reserved its appeal rights, so each class-route entry keeps its earlier route and deadline as a fallback:
{esc(tx['class_fallback_90d_duty'])} on {esc(tx['class_fallback_90d_entries'])} entries would have a fallback
deadline within 90 days.</p>
<div class="card" id="what-moved">{moved_tbl}</div>
<h2 id="usmca">USMCA claims that were not made</h2>
<p>USMCA-eligible Canadian and Mexican lines filed without the preference claim. Base duty can be claimed back by a
post-importation claim within one year of importation; those claims are on the corrections list.</p>
<div class="card">{fta_tbl}</div>
<h2 id="scenarios">Tariff scenarios</h2>
<p>Landed cost change against today's duty stack, over the 12 months to the analysis date.</p>
<div class="card">{d[4]}</div>
<footer id="report-footer">All entry-level data is synthetic. Method and limitations: README.md. Sources: SOURCES.md.
Decisions: DECISIONS.md. Not legal advice; not affiliated with any firm.</footer>
</main>"""


# ---------- corrections page ----------



CORRECTIONS_CHART_DAYS = 365  # the chart shows the next 12 months; later dates belong to extended entries


RECOVER_COLOR, OWED_COLOR = SERIES[0], SERIES[7]  # the two colors of the corrections chart
RULE = "#a8a7a2"  # the grey already used for "needs inventory records": zero lines and the waterfall's reductions


def open_dated(c: pd.DataFrame) -> pd.DataFrame:
    """Correction candidates that can still be filed and have a last filing day (every row, not the capped list)."""
    return c[(c.tool != "CLOSED") & c.days_remaining.notna() & (c.days_remaining >= 0)]


def corrections_by_month(c: pd.DataFrame) -> pd.DataFrame:
    """Duty to recover and duty owed by deadline month, for filing dates in the next 12 months."""
    d = open_dated(c)
    d = d[d.days_remaining <= CORRECTIONS_CHART_DAYS]
    g = pd.DataFrame({"month": pd.to_datetime(d.deadline_date).dt.to_period("M"),
                      "recover": d.duty_impact.clip(lower=0), "owed": -d.duty_impact.clip(upper=0)})
    g = g.groupby("month")[["recover", "owed"]].sum()
    if len(g):
        g = g.reindex(pd.period_range(g.index.min(), g.index.max(), freq="M"), fill_value=0.0)
    return g


def chart_corrections(g: pd.DataFrame, height: int = 340) -> go.Figure:
    """Diverging columns: duty to recover above zero and duty owed below it, each labeled with its amount."""
    x = [mth.strftime("%b %Y") for mth in g.index]
    fig = go.Figure()
    for col, sign, name, color, rnd in (("recover", 1, "Overpaid: duty to recover", RECOVER_COLOR, usd_down),
                                        ("owed", -1, "Underpaid: duty owed", OWED_COLOR, usd_up)):
        text = [rnd(v) if v else "" for v in g[col]]
        fig.add_bar(x=x, y=sign * g[col], name=name, text=text, textposition="outside", cliponaxis=False,
                    constraintext="none", customdata=text, marker={"color": color},
                    hovertemplate="%{x}<br>" + name + ": %{customdata}<extra></extra>")
    fig.update_layout(barmode="relative", meta={"narrow_text": True})
    style(fig, None, height)
    fig.update_traces(textfont={"size": 11})
    fig.update_yaxes(range=[-float(g.owed.max()) * 1.5, float(g.recover.max()) * 1.25], zeroline=True,
                     zerolinecolor=RULE, zerolinewidth=1)
    return fig


def correction_table(a: pd.DataFrame) -> str:
    def signed(v):
        return ("+" if v > 0 else "-" if v < 0 else "") + usd(abs(v))
    d = pd.DataFrame({
        "Entry, line": a.entry_number + ", " + a.line_number.map(str),
        "Importer": a.importer_name, "Broker": a.broker_name, "Issue": a.issue, "Tool": a.tool_label,
        "Duty": a.duty_impact.map(signed),
        "Deadline": a.deadline_date.fillna("none"), "Days left": a.days_remaining.map(days_text)})
    return table(d, numeric=("Duty", "Days left"), wrap=("Issue", "Tool"))  # in rank order; the file has the rank


def corrections_page(m: dict, a: pd.DataFrame) -> str:
    tx, c = m["text"], m["analytics"]["corrections"]
    cand = pd.read_csv(OUTPUTS / "correction_candidates.csv")  # every candidate; the action list is capped
    g = corrections_by_month(cand)
    peak = (g.recover + g.owed).idxmax()
    finding = (f"{usd_down(g.recover.sum(), 2)} to recover and {usd_up(g.owed.sum(), 2)} owed fall due in the next 12 "
               f"months; {peak.strftime('%B %Y')} is the heaviest month")
    order = ["PSC", "EXTENSION_THEN_PSC", "PROTEST", "CLAIM_1520D", "PRIOR_DISCLOSURE", "FIX_AT_SOURCE", "CLOSED"]
    bt = pd.DataFrame(c["by_tool"]).set_index("tool").reindex([k for k in order if k in {r["tool"] for r in c["by_tool"]}])
    tool_tbl = table(pd.DataFrame({
        "Tool": bt.tool_label, "Corrections": bt.lines.map("{:,}".format), "Entries": bt.entries.map("{:,}".format),
        "Overpaid, to recover": bt.overpaid.map(usd), "Underpaid, owed": bt.underpaid.map(usd),
        "Earliest deadline": bt.earliest_deadline.map(lambda v: v if isinstance(v, str) else "none")}),
        numeric=("Corrections", "Entries", "Overpaid, to recover", "Underpaid, owed"))
    bb = pd.DataFrame(c["by_broker"])
    broker_tbl = table(pd.DataFrame({
        "Broker (fictional)": bb.broker_name, "Open corrections": bb.candidates.map("{:,}".format),
        "PSCs": bb.psc_lines.map("{:,}".format), "Overpaid": bb.overpaid.map(usd_down),
        "Underpaid": bb.underpaid.map(usd_up), "Due within 30 days": bb.due_30d.map("{:,}".format)}),
        numeric=("Open corrections", "PSCs", "Overpaid", "Underpaid", "Due within 30 days"))
    rates = pd.read_csv(OUTPUTS / "broker_error_rates.csv")
    top = rates.sort_values(["broker_id", "per_1000_lines"], ascending=[True, False]).groupby("broker_id").head(2)
    rate_tbl = table(pd.DataFrame({
        "Broker (fictional)": top.broker_name, "Most frequent issue": top.issue,
        "Per 1,000 lines filed": top.per_1000_lines.map("{:.1f}".format), "Corrections": top.candidates.map("{:,}".format)}),
        numeric=("Per 1,000 lines filed", "Corrections"))
    pd_row = bt.loc["PRIOR_DISCLOSURE"] if "PRIOR_DISCLOSURE" in bt.index else None
    later = open_dated(cand)
    later = later[later.days_remaining > CORRECTIONS_CHART_DAYS]
    later_text = (f" Not shown: {len(later):,} corrections whose last filing day is more than 12 months away "
                  f"(entries with extended liquidation), {usd_down(later.duty_impact.clip(lower=0).sum())} to recover "
                  f"and {usd_up(-later.duty_impact.clip(upper=0).sum())} owed.") if len(later) else ""
    return f"""
<main>
{topic_header("corrections", CORRECTIONS_FILE, tx)}
<p class="headline" id="headline">{esc(tx['corr_headline_short'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['corr_overpaid'])}</div><div class="l">overpaid, to recover</div>
<div class="s">{esc(tx['corr_overpaid_lines'])} corrections: PSC, protest or USMCA claim</div></div>
<div class="tile"><div class="v">{esc(tx['corr_underpaid'])}</div><div class="l">underpaid, to put right</div>
<div class="s">{esc(tx['corr_underpaid_lines'])} corrections: PSC with payment, or prior disclosure</div></div>
<div class="tile"><div class="v">{esc(tx['corr_due30_lines'])}</div><div class="l">corrections due within 30 days</div>
<div class="s">{esc(tx['corr_due30_recover'])} to recover; {esc(tx['corr_due30_owed'])} owed;
{esc(tx['corr_psc_30d_lines'])} of them are PSCs</div></div>
</section>
<p class="note" id="headline-detail" style="margin:0 0 14px">{esc(tx['corr_headline_detail'])}</p>
<section class="card" id="actions">
<h2>Top 10 corrections</h2>
<p class="note" style="margin:0 0 6px">Ranked by deadline (within 7 days, 8 to 30, 31 to 90, over 90, none), then by
duty. A plus sign is duty to recover, a minus sign is duty owed.
{csv_link("correction_action_list.csv", "Download the ranked list (CSV)")}: one row per correction that can still
be made ({len(a):,} rows).
{csv_link("psc_requests_by_broker.csv", "Download the request sheet for each broker (CSV)")}.</p>
{correction_table(a.head(10))}
</section>
<section class="row" id="deadlines">
<div class="card">{chart_card(chart_corrections(g), finding, "corrections-chart", diverging=True)}
<p class="note" id="deadline-note" style="margin:4px 0 0">Duty by the month of the last filing day, for every
correction that can still be filed. The split by tool is in the table below.{esc(later_text)}</p></div>
<div class="card side" id="no-deadline" aria-label="Candidates without a filing date">
<h2>No filing date</h2><div class="v">{esc(usd(pd_row.underpaid) if pd_row is not None else usd(0))}</div>
<p>Underpaid duty on entries that can no longer take a PSC. The route is a prior disclosure: no deadline, but it
only helps before CBP opens a formal investigation.</p>
<hr><h2>Closed</h2><div class="v2">{esc(tx['corr_closed_overpaid'])}</div>
<p>{esc(tx['corr_closed_lines'])} corrections on entries past the 180-day protest period or the one-year
USMCA claim period: overpaid duty that can no longer come back.</p>
</div>
</section>
<section class="card" id="by-tool">
<h2>Which tool applies</h2>
<p class="note" style="margin:0 0 6px">A post summary correction is possible until the earlier of 300 days after
entry and 15 days before scheduled liquidation. After liquidation an overpayment needs a protest within 180 days and
an underpayment a prior disclosure. A USMCA claim that was not made is a 19 U.S.C. 1520(d) claim within one year of
importation, never a PSC. IEEPA duty is not in these figures: it is recovered through the refund routes.</p>
{tool_tbl}
</section>
<section class="card" id="by-broker">
<h2>By broker</h2>
<p class="note" style="margin:0 0 6px">Each importer uses one broker for land-border entries and one for ocean
entries. {esc(tx['corr_psc_before_cape'])} PSCs sit on entries that also have an IEEPA refund to claim in
CAPE: CBP asks for the PSC first.</p>
{broker_tbl}
<h2 style="margin-top:14px">Where the errors come from</h2>
{rate_tbl}
</section>
<footer id="report-footer">
All entry-level data is synthetic: three fictional importers and six fictional brokers, with fictional entries, parts
and invoices. The correction rules (PSC window, protest, 19 U.S.C. 1520(d), prior disclosure) are real and sourced.
Not legal advice; not affiliated with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a> &middot;
<a href="{FULL_FILE}">Full report</a>
</footer>
</main>"""


# ---------- drawback page ----------

DRAWBACK_SERIES = [("SUBSTITUTION", "Substitution", SERIES[0]), ("DIRECT_IDENTIFICATION", "Direct identification", SERIES[2]),
                   ("needs", "Direct identification, needs inventory records", "#a8a7a2")]


def chart_drawback(rows: list[dict], height: int = 300) -> tuple[go.Figure, str]:
    """Refund by duty program, split by method; the needs-records rows are drawn apart from the claimable ones."""
    d = pd.DataFrame(rows)
    d["series"] = d.method.where(d.claim_status == "CLAIMABLE", "needs")
    p = d.pivot_table(index="program", columns="series", values="estimated_drawback", aggfunc="sum").fillna(0)
    p = p.loc[p.sum(axis=1).sort_values().index]          # horizontal bars: largest program on top
    fig = go.Figure()
    for key, label, color in DRAWBACK_SERIES:
        if key in p.columns:
            fig.add_bar(y=list(p.index), x=p[key], name=label, orientation="h", customdata=[usd(v) for v in p[key]],
                        marker={"color": color, "line": {"color": SURFACE, "width": 2}},
                        hovertemplate="%{y}<br>" + label + ": %{customdata}<extra></extra>")
    total = p.sum(axis=1)
    total_labels(fig, list(p.index), total, horizontal=True)
    fig.update_layout(barmode="stack")
    fig = style(fig, None, height, yfmt="")
    fig.update_xaxes(tickformat="$~s", showgrid=True, gridcolor=GRID, range=[0, float(total.max()) * 1.3])
    fig.update_yaxes(automargin=True, showgrid=False, ticksuffix="  ")
    top = total.sort_values(ascending=False)
    return fig, f"{top.index[0]} carries {usd(top.iloc[0])} of the {usd(total.sum())} sized by duty program"


def drawback_steps(led: pd.DataFrame) -> dict[str, float]:
    """The four amounts of the waterfall, each a total of the claim ledger. Fails if they do not reconcile."""
    held = float(led.held_back_by_limit.sum())
    v = {"potential": float(led.estimated_drawback.sum()) + held, "held": held,
         "needs": float(led[led.claim_status != "CLAIMABLE"].estimated_drawback.sum()),
         "claimable": float(led[led.claim_status == "CLAIMABLE"].estimated_drawback.sum())}
    assert abs(v["potential"] - v["held"] - v["needs"] - v["claimable"]) < 0.005, "the waterfall does not reconcile"
    return v


def chart_drawback_waterfall(v: dict[str, float], height: int = 250) -> go.Figure:
    """Horizontal waterfall from the potential drawback to what is claimable now; every bar is labeled."""
    labels = ["Potential drawback<br>on matched exports", "Held back by the<br>lesser-of limit",
              "Needs inventory<br>records first", "Meets the rules"]
    fig = go.Figure(go.Bar(
        y=labels, orientation="h", x=[v["potential"], v["held"], v["needs"], v["claimable"]],
        base=[0, v["potential"] - v["held"], v["claimable"], 0],
        marker={"color": [SERIES[0], RULE, RULE, SERIES[0]]},
        text=[usd(v["potential"], 2), "-" + usd(v["held"]), "-" + usd(v["needs"]), usd(v["claimable"], 2)],
        textposition="outside", cliponaxis=False, showlegend=False, hovertemplate="%{y}: %{text}<extra></extra>"))
    style(fig, None, height, yfmt="")
    fig.update_xaxes(tickformat="$~s", showgrid=True, gridcolor=GRID, range=[0, v["potential"] * 1.05])
    fig.update_yaxes(autorange="reversed", automargin=True, showgrid=False, ticksuffix="  ")
    fig.update_layout(margin={"r": 64})  # room for the value label of the longest bar on a narrow screen
    return fig


def drawback_page(m: dict) -> str:
    tx, d = m["text"], m["analytics"]["drawback"]
    rules = yaml.safe_load((CONFIG / "drawback_rules.yaml").read_text())
    program_fig, program_finding = chart_drawback(d["by_program"])

    o = pd.DataFrame(d["orders"])
    orders_tbl = table(pd.DataFrame({
        "Designation choice": o.choice, "Claimable": o.claimable_drawback.map(usd),
        "By substitution": o.substitution.map(usd), "By direct identification": o.direct_identification.map(usd),
        "Import lines used": o.import_lines_designated.map("{:,}".format)}),
        numeric=("Claimable", "By substitution", "By direct identification", "Import lines used"))
    g = pd.DataFrame(d["gaps"]).sort_values("estimated_drawback", ascending=False)
    gaps_tbl = table(pd.DataFrame({
        "Proof gap": g.gap_label, "Designations": g.designations.map("{:,}".format),
        "Shipments": g.exports.map("{:,}".format), "Import entries": g.entries.map("{:,}".format),
        "Drawback affected": g.estimated_drawback.map(usd)}),
        numeric=("Designations", "Shipments", "Import entries", "Drawback affected"))
    gaps_todo = "".join(f"<li><b>{esc(r.gap_label)}.</b> {esc(r.what_to_do)}</li>" for r in g.itertuples())
    c = pd.DataFrame(d["calendar"])
    cal = c.pivot_table(index="deadline_year", columns="claim_status", values="estimated_drawback", aggfunc="sum").fillna(0)
    cal_tbl = table(pd.DataFrame({
        "Claim deadline year": [str(y) for y in cal.index],
        "Claimable": [usd(v) for v in cal.get("CLAIMABLE", pd.Series(0, index=cal.index))],
        "Needs inventory records": [usd(v) for v in cal.get("NEEDS_RECORDS", pd.Series(0, index=cal.index))]}),
        numeric=("Claimable", "Needs inventory records"))
    before = "".join(f"<li><b>{esc(r['label'])}.</b> {esc(' '.join(r['rule'].split()))}</li>" for r in rules["before_filing"])
    led = pd.read_csv(OUTPUTS / "drawback_matches.csv")
    steps = drawback_steps(led)
    waterfall_finding = (f"{usd(steps['claimable'], 2)} of a potential {usd(steps['potential'], 2)} meets the "
                         f"drawback rules: the lesser-of limit holds back {usd(steps['held'])} and {usd(steps['needs'])} "
                         f"waits for inventory records")
    top = led[led.claim_status == "CLAIMABLE"].nlargest(10, "estimated_drawback")
    top_tbl = table(pd.DataFrame({
        "Export, destination": top.export_id + ", " + top.destination_country,
        "Import entry, line": top.entry_number + ", " + top.line_number.map(str),
        "Method": top.method.map(DRAWBACK_METHODS), "Units": top.designated_qty.map("{:,.0f}".format),
        "Duty paid per unit": top.duty_per_unit.map("${:,.2f}".format),
        "Recoverable per unit": top.recoverable_per_unit.map("${:,.2f}".format),
        "Limited by": top.limited_by, "Drawback": top.estimated_drawback.map(usd),
        "Claim by": top.claim_deadline_date}),
        numeric=("Units", "Duty paid per unit", "Recoverable per unit", "Drawback"))
    return f"""
<main>
{topic_header("drawback", DRAWBACK_FILE, tx)}
<p class="headline" id="headline">{esc(tx['dbk_headline_short'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['dbk_ready'])}</div><div class="l">ready to claim</div>
<div class="s">nothing has to be filed first</div></div>
<div class="tile"><div class="v">{esc(tx['dbk_after'])}</div><div class="l">after another filing on the entry</div>
<div class="s">{esc(tx['dbk_cape_first'])} after a CAPE claim, {esc(tx['dbk_open_corr'])} after a correction
({esc(tx['dbk_after_both'])} after both)</div></div>
<div class="tile"><div class="v">{esc(tx['dbk_needs_records'])}</div><div class="l">needs inventory records</div>
<div class="s">{esc(tx['dbk_exports_usmca_no_lot'])} shipments to Canada and Mexico with no lot reference; not in the
{esc(tx['dbk_total'])}</div></div>
</section>
<section class="card" id="ledger">
<h2>Ten largest designations</h2>
<p class="note" style="margin:0 0 6px">{csv_link("drawback_matches.csv", "Download the full ledger (CSV)")}: one row
per shipment and import line ({len(led):,} rows), with the provision, the method, both per-unit amounts, the
refund by duty program and its state. What each designation still needs is under
<a href="#gaps">proof gaps</a>.</p>
{top_tbl}
</section>
<section class="card" id="waterfall">
{chart_card(chart_drawback_waterfall(steps), waterfall_finding, "drawback-waterfall", horizontal=True)}
<p class="note" style="margin:4px 0 0">Potential drawback is 99% of the eligible duty paid on the import lines
designated to matched export shipments. Each bar is a total of the claim ledger. The lesser-of limit binds on
{esc(tx['dbk_limit_binds_share'])} of substitution designations. {esc(tx['dbk_method_sentence'])}</p>
</section>
<section class="row" id="by-program">
<div class="card">{chart_card(program_fig, program_finding, "drawback-chart", first=False, horizontal=True)}
<p class="note" style="margin:4px 0 0">Eligibility by program comes from <code>config/tariff_stack.yaml</code>.
Not in these figures: {esc(tx['dbk_ieepa_excluded'])} of IEEPA duty on the designated imports (recovered through
the refund routes) and {esc(tx['dbk_s232_excluded'])} of Section 232 duty (no unused merchandise drawback).
{esc(tx['s122_drawback_split_sentence'])}</p></div>
<div class="card side" id="sequence" aria-label="What has to happen first">
<h2>File CAPE first</h2><div class="v">{esc(tx['dbk_cape_first'])}</div>
<p>of the drawback sits on {esc(tx['dbk_cape_first_entries'])} entries that still have an IEEPA refund to
claim. CAPE does not accept an entry tied to a drawback claim, so the CAPE declaration goes first.</p>
<hr><h2>Open corrections</h2><div class="v2">{esc(tx['dbk_open_corr'])}</div>
<p>on {esc(tx['dbk_open_corr_rows'])} designations whose import line has a correction pending. The duty paid,
and so the claim, may change.</p>
</div>
</section>
<section class="card" id="gaps">
<h2>Proof gaps</h2>
<p class="note" style="margin:0 0 6px">{csv_link("drawback_proof_gaps.csv", "Download every proof gap (CSV)")}: one
row per designation.</p>
{gaps_tbl}
<ul class="note" style="margin:8px 0 0 18px;padding:0">{gaps_todo}</ul>
<h2 style="margin-top:14px">Before the first claim</h2>
<ul class="note" style="margin:0 0 0 18px;padding:0">{before}</ul>
</section>
<section class="card" id="calendar">
<h2>Claim deadlines</h2>
<p class="note" style="margin:0 0 6px">{esc(tx['dbk_calendar_sentence'])}</p>
{cal_tbl}
</section>
<section class="card" id="method">
<h2>How each shipment is claimed</h2>
<p class="note" style="margin:0 0 6px">One provision, unused merchandise (19 U.S.C. 1313(j)), and two methods.
{esc(tx['dbk_exports_other'])} of the {esc(tx['dbk_exports_total'])} export shipments went outside Canada and Mexico
and are claimed by <b>substitution</b>: any import of the same 8-digit HTS can be designated, at 99% of the lesser of
the duty paid on the import, averaged per unit over the entry line, and the duty the exported article would pay if
imported. The other {esc(tx['dbk_exports_usmca'])} went to Canada or Mexico, where substitution does not count as an
exportation; they are claimed by <b>direct identification</b> of the import lot, in full when exported in the same
condition. {esc(tx['dbk_exports_usmca_with_lot'])} of them carry a lot reference
({esc(tx['dbk_lot_without_duty'])} from lots that paid no eligible duty, so there is nothing to claim);
{esc(tx['dbk_exports_usmca_no_lot'])} do not, and are sized by first-in first-out but not counted. An entry line is
never used under both methods, and no unit is designated twice.</p>
</section>
<section class="card" id="choices">
<h2>The designation choice</h2>
<p class="note" style="margin:0 0 6px">In a substitution claim the claimant selects which import to designate.
The ledger takes the import with the highest recoverable duty per unit for each shipment. The table shows what the
same shipments are worth under two other choices. The order is a rule of thumb, not an optimum.</p>
{orders_tbl}
</section>
<footer id="report-footer">
All entry-level data is synthetic: fictional importers, entries, parts and export shipments. The drawback rules
(19 U.S.C. 1313(j), 19 CFR parts 190 and 182) are real and sourced. {esc(tx['dbk_limits_note'])} Not legal advice;
not affiliated with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a> &middot;
<a href="{FULL_FILE}">Full report</a>
</footer>
</main>"""


# ---------- filing calendar page ----------

def calendar_page(m: dict) -> str:
    """Every dated filing from the four lists in one calendar: the next 30 days by importer and broker, the
    first filings by date, and the downloads (whole and per importer)."""
    tx, k = m["text"], m["analytics"]["calendar"]
    cal = pd.read_csv(OUTPUTS / "filing_calendar.csv", keep_default_na=False, na_values=[""])
    g = pd.DataFrame(k["by_importer_broker_30d"])
    group_tbl = table(pd.DataFrame({
        "Importer": g.importer_name, "Broker": g.broker_name, "Corrections": g["Corrections"].map("{:,}".format),
        "IEEPA refund claims": g["IEEPA refunds"].map("{:,}".format),
        "Section 122 requests": g["Section 122"].map("{:,}".format),
        "To recover": g["to recover"].map(usd_down), "Owed": g["owed"].map(usd_up),
        "In dispute": g["in dispute"].map(usd), "First day": g.earliest}),
        numeric=("Corrections", "IEEPA refund claims", "Section 122 requests", "To recover", "Owed", "In dispute"),
        groups=(("Filings", ("Corrections", "IEEPA refund claims", "Section 122 requests")),
                ("Dollars", ("To recover", "Owed", "In dispute"))))
    sources = ", ".join(f'<a href="{f}">{esc(PAGE_NAMES[f])}</a>'
                        for f in (CORRECTIONS_FILE, SUMMARY_FILE, S122_FILE, DRAWBACK_FILE))
    first = cal[cal.days_left.between(0, 30)].sort_values(["file_by", "amount"], ascending=[True, False]).head(10)
    line = first.line_number.map(lambda v: "" if pd.isna(v) else f", {int(v)}")
    first_tbl = table(pd.DataFrame({
        "File by": first.file_by, "Importer": first.importer_name, "Broker": first.broker_name,
        "Entry, line": first.entry_number + line, "What to file": first.what_to_file,
        "Amount": first.amount.map(usd), "Which is": first.direction, "Days left": first.days_left.map(days_text)}),
        numeric=("Amount", "Days left"), wrap=("What to file",))
    per_importer = " ".join(
        csv_link(importer_file(imp), f"{IMPORTER_NAMES[imp]} (CSV)") for imp in sorted(cal.importer_id.unique()))
    return f"""
<main>
{topic_header("calendar", CALENDAR_FILE, tx)}
<p class="headline" id="headline">{esc(tx['cal_headline_sentence'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['cal_due7'])}</div><div class="l">filings due within 7 days</div>
<div class="s">{esc(tx['cal_due7_money'])}</div></div>
<div class="tile"><div class="v">{esc(tx['cal_due30'])}</div><div class="l">filings due within 30 days</div>
<div class="s">{esc(tx['cal_due30_money'])}</div></div>
<div class="tile"><div class="v">{esc(tx['cal_after_rows'])}</div><div class="l">filings that wait for another one</div>
<div class="s">{esc(tx['cal_before_rows'])} corrections go before an IEEPA refund claim on the same entry</div></div>
</section>
<section class="card" id="by-importer">
<h2>The next 30 days, by importer and broker</h2>
<p class="note" style="margin:0 0 6px">{csv_link("filing_calendar.csv", "Download the whole calendar (CSV)")}: one row
per filing with a last day ({len(cal):,} rows, to {esc(tx['cal_last_day'])}). One importer at a time: {per_importer}.
Amounts are kept apart by what they are and are not added together. The rows come from four pages:
{sources}.</p>
{group_tbl}
</section>
<section class="card" id="actions">
<h2>The first ten filings</h2>
<p class="note" style="margin:0 0 6px">By last filing day, then amount. The file also names the filing on the same
entry that goes before or after each row: a correction before an IEEPA refund claim, and a drawback claim after
both.</p>
{first_tbl}
</section>
<p class="note" id="not-listed">{esc(tx['cal_not_listed_sentence'])} The calendar is built from the four lists on the
other pages; nothing in it is worked out a second time.</p>
<footer id="report-footer">
All entry-level data is synthetic: three fictional importers and six fictional brokers and their entries. The filing
rules and deadlines are real and sourced. No filing history is modeled, so a filing already made still appears. Not
legal advice; not affiliated with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a> &middot;
<a href="{FULL_FILE}">Full report</a>
</footer>
</main>"""


# ---------- 2026 tariffs page ----------

STACK_CHECK_NOTES = {
    "V11_S232_S301FL_STACKED": "A line carries a Section 232 duty and the forced-labor duty. Section 232 goods are "
                               "exempt from the forced-labor duty, so the second was not owed.",
    "V12_S122_OUT_OF_WINDOW": "The surcharge was charged on an entry dated before {s122_start} or after {s122_end}. "
                              "It was not owed.",
    "V13_S301FL_CAP_IGNORED": "A capped economy was charged the flat rate, so column 1 duty plus the additional duty "
                              "is above the cap. The excess was not owed.",
    "V14_S301FL_MISSING": "A covered economy's line dated on or after {fl_start} has no forced-labor duty row. The "
                          "duty is owed and was not filed.",
}
DUTY_KEY = {"SECTION_301_CN": "SECTION_301"}  # program id in the rules file -> key of duty_by_program


def stack_programs() -> tuple[list[dict], dict]:
    """The programs of the 2026 tariffs table, in page order, and the rules file they come from."""
    cfg = yaml.safe_load((CONFIG / "tariff_stack.yaml").read_text())
    by_id = {p["id"]: p for p in cfg["programs"]} | {b["id"]: b for b in (cfg["section_232"]["auto_parts"],
                                                                         cfg["section_232"]["metals"])}
    order = ["SECTION_122", "SECTION_301_CN", "SECTION_301_FL", "SECTION_301_BR", "SECTION_232_AUTO_PARTS",
             "SECTION_232_METALS"]
    return [by_id[k] for k in order], cfg


def program_dates(p: dict) -> str:
    if p["reader"].get("dates"):
        return p["reader"]["dates"]
    start, end = p["window"]["start"], p["window"]["end"]
    return f"{start} to {end}" if end else f"From {start}, still in force"


def tariffs_page(m: dict) -> str:
    tx, dp = m["text"], m["analytics"]["duty_by_program"]
    programs, cfg = stack_programs()
    cols = ["Program", "Dates", "Rate", "Who is covered", "Duty paid", "Drawback", "Legal status"]

    classes = column_classes(cols, numeric=("Duty paid",))

    def row(cells: list[str], cls: str = "") -> str:
        tds = "".join(f'<td data-label="{esc(c)}" class="{classes[c]}">{v}</td>'
                      for c, v in zip(cols, cells, strict=True))
        return f'<tr class="{cls}">{tds}</tr>'

    rows = []
    for p in programs:
        r = p["reader"]
        duty = usd(dp[DUTY_KEY.get(p["id"], p["id"])])
        name = esc(r["name"])
        if r.get("predates_2026"):
            name += '<span class="sub">In force before 2026; not in the 2026 total</span>'
            duty += (f'<span class="sub">all entries in the data, {esc(tx["data_start"])} to '
                     f'{esc(tx["data_end"])}; not in the 2026 total</span>')
        status = f"<span>{esc(' '.join(r['legal_status'].split()))}</span>"
        if r.get("legal_status_unconfirmed"):
            status += f"<span class=\"src\">{esc(' '.join(r['legal_status_unconfirmed'].split()))}</span>"
        links = ", ".join(f'<a href="{esc(s["url"])}">{esc(s["label"])}</a>' for s in r["legal_status_sources"])
        status += f'<span class="src">Source: {links}. Confidence: {esc(r["legal_status_confidence"])}.</span>'
        drawback = r.get("drawback") or ("Yes" if p["drawback_eligible"] else "No")
        rows.append(row([name, esc(program_dates(p)), esc(r["rate"]), esc(r["covered"]), duty, esc(drawback), status]))
    rows.append(row(["2026 total", "", "", "", esc(tx["stack_2026_total"]), "", ""], "total"))
    head = "".join(f'<th class="{classes[c]}">{esc(c)}</th>' for c in cols)
    widths = "".join(f'<col style="width:{w}%">' for w in (13, 11, 15, 18, 10, 8, 25))
    program_tbl = (f'<table class="tbl wrap" id="program-table"><colgroup>{widths}</colgroup><thead><tr>{head}</tr>'
                   f'</thead><tbody>{"".join(rows)}</tbody></table>')

    by_id = {p["id"]: p for p in programs}
    dates = {"s122_start": by_id["SECTION_122"]["window"]["start"], "s122_end": by_id["SECTION_122"]["window"]["end"],
             "fl_start": by_id["SECTION_301_FL"]["window"]["start"]}
    ccols = ["Check", "What it means", "Filing errors", "Duty", "Which is", "The lines"]
    cclasses = column_classes(ccols, numeric=("Filing errors", "Duty"))
    crows = "".join(
        "<tr>" + "".join(f'<td data-label="{esc(c)}" class="{cclasses[c]}">{v}</td>'
                         for c, v in zip(ccols, [
                             esc(CHECK_PHRASES[k["check_id"]]), esc(STACK_CHECK_NOTES[k["check_id"]].format(**dates)),
                             f"{int(k['exceptions']):,}",
                             (usd_down if k["direction"] == "not owed" else usd_up)(k["duty_at_stake"]),
                             esc(k["direction"]),
                             csv_link(f"exceptions/{k['check_id']}.csv", "Download (CSV)")], strict=True)) + "</tr>"
        for k in m["analytics"]["stack_checks"])
    chead = "".join(f'<th class="{cclasses[c]}">{esc(c)}</th>' for c in ccols)
    checks_tbl = (f'<table class="tbl wrap" id="checks-table"><colgroup><col style="width:21%"><col style="width:40%">'
                  f'<col style="width:8%"><col style="width:9%"><col style="width:9%"><col style="width:13%"></colgroup>'
                  f"<thead><tr>{chead}</tr></thead><tbody>{crows}</tbody></table>")
    month_fig, month_finding = chart_tariffs_monthly(pd.read_csv(OUTPUTS / "duty_by_program_month.csv"))
    return f"""
<main>
{topic_header("tariffs", TARIFFS_FILE, tx)}
<p class="headline" id="headline">{esc(tx['stack_headline_short'])}</p>
<section class="card" id="programs">
<h2>The tariffs that apply after IEEPA, and what these importers paid</h2>
<p class="note" id="headline-detail" style="margin:0 0 6px">{esc(tx['stack_breakdown_sentence'])} Duty paid is on
the synthetic entries. Legal status as read on
{esc(cfg['legal_status_read_date'])}, with the document it was read from in each row. Next: the
<a href="#filing-errors">filing errors</a> go to corrections, and the
<a href="{S122_FILE}">{esc(PAGE_NAMES[S122_FILE])}</a> page has the dates that keep a refund possible.</p>
{program_tbl}
</section>
<section class="card" id="filing-errors">
<h2>Was it filed correctly?</h2>
<p class="note" style="margin:0 0 6px">{esc(tx['stack_errors_sentence'])} Every one of them is on the
<a href="{CORRECTIONS_FILE}#actions">corrections list</a> with the tool that fixes it and the last filing day.</p>
{checks_tbl}
</section>
<section class="card" id="s122-calendar">
<h2>Section 122: is a refund still possible?</h2>
<p class="note" style="margin:0">{esc(tx['s122_status_short'])} {esc(tx['s122_in_dispute'])} is in dispute on
{esc(tx['s122_in_dispute_entries'])} entries. The calendar lists, for each entry, the last day to ask for an
extension, the protest date and the court deadline.</p>
<a class="btn" id="s122-link" href="{S122_FILE}">Open {esc(PAGE_NAMES[S122_FILE])}</a>
</section>
<section class="card" id="by-month">
{chart_card(month_fig, month_finding, "tariffs-chart")}
<p class="note" style="margin:4px 0 0">Duty by entry month. The China Section 301 duties are not drawn: they were
in force before 2026.</p>
</section>
<footer id="report-footer">
All entry-level data is synthetic: three fictional importers and their entries. The programs, dates, rates and court
documents are real and sourced. Section 232 is counted only from 2026-02-24 (auto parts) and 2026-04-06 (metals),
which understates it. Not legal advice; not affiliated with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a> &middot;
<a href="{FULL_FILE}">Full report</a>
</footer>
</main>"""


# ---------- Section 122 page ----------

def chart_s122(rows: list[dict], height: int = 300) -> tuple[go.Figure, str]:
    """Duty in dispute by the month its next date falls in, split by the step due then, with the month's total."""
    d = pd.DataFrame(rows)
    p = d.pivot_table(index="month", columns="next_step_label", values="s122_duty", aggfunc="sum").fillna(0)
    months = pd.period_range(p.index.min(), p.index.max(), freq="M").strftime("%Y-%m")
    p = p.reindex(months, fill_value=0)
    x = [pd.Period(mth).strftime("%b %Y") for mth in p.index]
    fig = go.Figure()
    for col, color in zip(p.columns, SERIES, strict=False):
        fig.add_bar(x=x, y=p[col], name=col, customdata=[usd(v) for v in p[col]],
                    marker={"color": color, "line": {"color": SURFACE, "width": 2}},
                    hovertemplate="%{x}<br>" + col + ": %{customdata}<extra></extra>")
    total = p.sum(axis=1)
    total_labels(fig, x, total)
    fig.update_layout(barmode="stack", showlegend=len(p.columns) > 1)
    style(fig, None, height)
    fig.update_yaxes(range=[0, float(total.max()) * 1.18])
    peak = total.idxmax()
    return fig, (f"{pd.Period(peak).strftime('%B %Y')} holds the most duty with a next date: {usd(total.max())} of "
                 f"{usd(total.sum())}")


def s122_page(m: dict) -> str:
    tx, s = m["text"], m["analytics"]["s122"]
    rules = yaml.safe_load((CONFIG / "s122_rules.yaml").read_text())
    month_fig, month_finding = chart_s122(s["by_month"])
    a = pd.read_csv(OUTPUTS / "s122_action_list.csv")
    top = a[a.in_dispute].head(10)
    top_tbl = table(pd.DataFrame({
        "Entry": top.entry_number, "Importer": top.importer_name, "Broker": top.broker_name,
        "Section 122 duty": top.s122_duty.map(usd), "Scheduled to liquidate": top.scheduled_liquidation_date,
        "Ask for extension by": top.extension_request_by.fillna("too late"),
        "Protest by (projected)": top.protest_deadline_date, "Days left": top.days_remaining.map(days_text)}),
        numeric=("Section 122 duty", "Days left"))
    b = pd.DataFrame(s["by_step"]).sort_values("duty", ascending=False)
    step_tbl = table(pd.DataFrame({
        "Entry state": b.state_label, "Next step": b.next_step_label, "Entries": b.entries.map("{:,}".format),
        "Section 122 duty": b.duty.map(usd),
        "Earliest date": b.earliest.map(lambda v: v if isinstance(v, str) else "none"),
        "Latest date": b.latest.map(lambda v: v if isinstance(v, str) else "none")}),
        numeric=("Entries", "Section 122 duty"))
    opts = [(k, o) for k, o in rules["options"].items() if k != "CORRECT_FILING"]
    opt_tbl = table(pd.DataFrame({
        "Option": [o["label"] for _, o in opts], "Who acts": [o["owner"] for _, o in opts],
        "By when": [o["deadline"] for _, o in opts], "Confidence it works": [o["confidence"] for _, o in opts]}))
    caveats = "".join(f"<li><b>{esc(o['label'])}.</b> {esc(' '.join(o['rule'].split()))} "
                      f"{esc(' '.join(o['caveat'].split()))}</li>" for _, o in opts)
    status = "".join(f"<li><b>{esc(it['date'])}.</b> {esc(' '.join(it['what'].split()))} "
                     f"<i>Confidence: {esc(it['confidence'])}.</i></li>" for it in rules["status"]["items"])
    missing = "".join(f"<li>{esc(x)}</li>" for x in rules["status"]["not_found"])
    return f"""
<main>
{topic_header("s122", S122_FILE, tx)}
<p class="headline" id="headline">{esc(tx['s122_headline_sentence'])}</p>
<p class="lead" id="status-short">{esc(tx['s122_status_short'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['s122_in_dispute'])}</div><div class="l">Section 122 duty in dispute</div>
<div class="s">{esc(tx['s122_in_dispute_entries'])} entries; not a refund estimate</div></div>
<div class="tile"><div class="v">{esc(tx['s122_liq30_entries'])}</div><div class="l">entries liquidate within 30 days</div>
<div class="s">{esc(tx['s122_liq30_duty'])} of duty; {esc(tx['s122_liq90_entries'])} entries
({esc(tx['s122_liq90_duty'])}) within 90 days</div></div>
<div class="tile"><div class="v">{esc(tx['s122_outside'])}</div><div class="l">charged outside the dates: correct now</div>
<div class="s">{esc(tx['s122_outside_entries'])} entries; a filing error, on the corrections list</div></div>
</section>
<section class="card" id="actions">
<h2>Ten entries to act on first</h2>
<p class="note" style="margin:0 0 6px">Ranked by deadline (within 7 days, 8 to 30, 31 to 90, over 90), then by
duty. {csv_link("s122_action_list.csv", "Download the full list (CSV)")}: one row per entry ({len(a):,} rows).
{csv_link("s122_liquidating_30d.csv", "Download the entries liquidating in the next 30 days (CSV)")}.</p>
{top_tbl}
</section>
<section class="row" id="by-month">
<div class="card">{chart_card(month_fig, month_finding, "s122-chart")}
<p class="note" style="margin:4px 0 0">For an entry that has not liquidated, the next date is the last day to ask
CBP to extend liquidation: the day before the scheduled liquidation date.</p></div>
<div class="card side" id="alternatives" aria-label="Other ways the duty can come back">
<h2>Drawback instead</h2><div class="v">{esc(tx['s122_drawback_alt'])}</div>
<p>of this duty is already on the drawback ledger ({esc(tx['s122_drawback_alt_entries'])} entries). Drawback
returns 99% on goods exported unused, whatever the courts decide.</p>
<p class="note" style="margin:4px 0 0">{esc(tx['s122_drawback_split_sentence'])}</p>
<hr><h2>Court action</h2><div class="v2">{esc(tx['s122_court_earliest'])}</div>
<p>is the earliest two-year deadline to sue, counted from the entry date. The ruling so far gave refunds only to
importers that sued.</p>
</div>
</section>
<section class="card" id="status">
<h2>Where the litigation stands</h2>
<p class="note" id="status-note" style="margin:0 0 8px">{esc(tx['s122_status_note'])}</p>
<ul class="note" style="margin:0 0 0 18px;padding:0">{status}</ul>
<h2 style="margin-top:12px">Looked for and not found</h2>
<ul class="note" style="margin:0 0 0 18px;padding:0">{missing}</ul>
</section>
<section class="card" id="by-step">
<h2>Where the entries stand</h2>
<p class="note" style="margin:0 0 6px">{esc(tx['s122_outside_sentence'])} {esc(tx['s122_ieepa_sentence'])}</p>
{step_tbl}
</section>
<section class="card" id="options">
<h2>What can be done, and how sure it is</h2>
<p class="note" style="margin:0 0 6px">The dates are arithmetic. Whether each step works is not settled, and the
last column says how unsettled.</p>
{opt_tbl}
<ul class="note" style="margin:8px 0 0 18px;padding:0">{caveats}</ul>
</section>
<footer id="report-footer">
All entry-level data is synthetic: fictional importers, brokers and entries. The court rulings and the deadlines are
real and sourced. {esc(tx['s122_limits_note'])} Not legal advice; not affiliated with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a> &middot;
<a href="{FULL_FILE}">Full report</a>
</footer>
</main>"""


def site_author() -> dict:
    """Name, LinkedIn address and email address shown on the home page (config/site.yaml); empty values show nothing."""
    cfg = yaml.safe_load((CONFIG / "site.yaml").read_text()) or {}
    a = {k: str(cfg.get(f"author_{k}") or "").strip() for k in ("name", "linkedin", "email")}
    assert not a["linkedin"] or a["linkedin"].startswith("https://"), "author_linkedin must be an https URL"
    assert not a["email"] or re.fullmatch(r"[^@\s\"<>]+@[^@\s\"<>]+\.[A-Za-z]{2,}", a["email"]), "author_email is not an address"
    return a


def main() -> None:
    m = build()
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    a = pd.read_csv(OUTPUTS / "refund_action_list.csv")
    REPORTS.mkdir(exist_ok=True)
    ca = pd.read_csv(OUTPUTS / "correction_action_list.csv")
    author = site_author()
    (REPORTS / FAVICON).write_text(icon_svg())
    (REPORTS / ICON_PNG).write_bytes(icon_png())
    for name, body in [(HOME_FILE, home_page(m["text"], author)),
                       (CALENDAR_FILE, calendar_page(m)),
                       (TARIFFS_FILE, tariffs_page(m)),
                       (SUMMARY_FILE, summary_page(m["text"], t, a)),
                       (FULL_FILE, full_page(m, t)),
                       (CORRECTIONS_FILE, corrections_page(m, ca)),
                       (DRAWBACK_FILE, drawback_page(m)),
                       (S122_FILE, s122_page(m))]:
        out = REPORTS / name
        out.write_text(page(TITLES[name], body, name, DESCRIPTIONS[name]))
        print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB)")
    (REPORTS / NOT_FOUND_FILE).write_text(page(f"Page not found: {SITE_TITLE}", not_found_page(), "",
                                               f"There is no page at this address. {SYNTHETIC_TAG}", index=False))


if __name__ == "__main__":
    main()
