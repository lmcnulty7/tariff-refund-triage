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

import duckdb
import pandas as pd
import plotly.graph_objects as go
import yaml

from common.labels import CHECK_PHRASES, DRAWBACK_METHODS, IMPORTER_NAMES, PROGRAM_LABELS, ROUTE_ORDER
from common.paths import CONFIG, OUTPUTS, REPORTS, WAREHOUSE
from deliver.charts import GRID, ROUTE_COLORS, SERIES, SERIES_DARK, SURFACE, chart_deadlines, style
from deliver.metrics import build, usd

HOME_FILE = "index.html"
SUMMARY_FILE, FULL_FILE = "ieepa_refund_triage_report.html", "full_report.html"
CORRECTIONS_FILE = "corrections_report.html"
DRAWBACK_FILE = "drawback_report.html"
S122_FILE = "s122_report.html"
TARIFFS_FILE = "tariffs_2026_report.html"
CODE_HREF = "../"  # the repository root; deliver.site turns it into the link to the public repository
SITE_TITLE = "Trade duty recovery workbench"
SITE_SENTENCE = ("Takes an importer's customs entries and shows what duty can be recovered or must be corrected, "
                 "and what to do first.")
NAV = [("Home", HOME_FILE), ("Corrections", CORRECTIONS_FILE), ("Drawback", DRAWBACK_FILE),
       ("2026 tariffs", TARIFFS_FILE), ("IEEPA refunds", SUMMARY_FILE), ("Full report", FULL_FILE), ("Code", CODE_HREF)]
# The Section 122 calendar has no menu item of its own: it is reached from the 2026 tariffs page, and the menu
# marks "2026 tariffs" while it is open.
MENU_ITEM = {S122_FILE: TARIFFS_FILE}
# One entry per topic page, in menu order: the question it answers (the page's opening sentence and its card on
# the home page), the one number on the card (a key of the metrics text) and one line on what is inside.
TOPICS = [
    {"key": "corrections", "file": CORRECTIONS_FILE, "title": "Corrections",
     "question": "Which filing errors can still be corrected, with which tool, and by when?",
     "value": "corr_due30_lines", "label": "lines due within 30 days",
     "inside": "Each error, the tool that fixes it, the last filing day, and a request sheet per broker."},
    {"key": "drawback", "file": DRAWBACK_FILE, "title": "Drawback",
     "question": "How much duty comes back on imported goods that were exported again, and what proof is missing?",
     "value": "drawback", "label": "drawback claimable now",
     "inside": "A claim ledger by export shipment: the method, the per-unit limit, the proof gaps and the deadline."},
    {"key": "tariffs", "file": TARIFFS_FILE, "title": "2026 tariffs",
     "question": "Which tariffs apply after IEEPA, what did these importers pay, and was it filed correctly?",
     "value": "stack_2026_total", "label": "duty paid under the 2026 tariffs",
     "inside": "Each program's dates, rates, coverage and legal status, the filing errors, and the Section 122 "
               "refund calendar."},
    {"key": "ieepa", "file": SUMMARY_FILE, "title": "IEEPA refunds",
     "question": "How much IEEPA duty can be recovered, by which route, and which entries are due first?",
     "value": "ieepa_total", "label": "IEEPA duty recoverable",
     "inside": "Every entry sorted into its refund route and ranked by deadline, with the filing errors to clear."},
]
QUESTIONS = {t["key"]: t["question"] for t in TOPICS} | {
    "s122": "What keeps a refund of the Section 122 surcharge possible, and by which date?"}
STEPS = [("Check the entries", "Automated checks flag filing errors on every entry line before any dollar is counted."),
         ("Apply the rules", "Refund, correction and drawback rules are read from dated rule files, each with its source."),
         ("Rank what to do first", "Filing lists are ranked by deadline group, then by dollars. Drawback claims are "
                                   "listed largest first.")]


# ---------- formatting helpers ----------

def esc(x) -> str:
    return html.escape("" if x is None or (not isinstance(x, str) and pd.isna(x)) else str(x))


def days_text(x) -> str:
    return "" if pd.isna(x) else f"{int(x):,}"


def table(df: pd.DataFrame, numeric: tuple[str, ...] = ()) -> str:
    """Small HTML table from already-formatted strings; numeric columns right-aligned with tabular figures."""
    head = "".join(f'<th class="{"num" if c in numeric else ""}">{esc(c)}</th>' for c in df.columns)
    rows = "".join("<tr>" + "".join(f'<td class="{"num" if c in numeric else ""}">{esc(v)}</td>'
                                    for c, v in zip(df.columns, r, strict=True)) + "</tr>"
                   for r in df.itertuples(index=False))
    return f'<table class="tbl"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>'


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
    current = MENU_ITEM.get(current, current)
    for label, href in NAV:
        mark = ' aria-current="page"' if href == current else ""
        items.append(f'<a href="{href}"{mark}>{esc(label)}</a>')
    return f'<nav class="nav" aria-label="Pages"><div class="nav-in">{"".join(items)}</div></nav>'


def csv_link(name: str, label: str) -> str:
    """Download link to a generated list: outputs/ from reports/, site/data/ on the web host (deliver.site).
    `name` is the path under outputs/, for example "refund_action_list.csv" or "exceptions/<check>.csv"."""
    assert (OUTPUTS / name).is_file(), f"{name} is not in outputs/"
    return f'<a class="dl" href="../outputs/{name}" download>{esc(label)}</a>'


def topic_header(key: str, title: str, tx: dict, parent: str = "") -> str:
    """Top of a topic page: the synthetic-data tag, the title, then the question the page answers.
    `parent` is an HTML link to the page this one sits under, shown first in the tag line."""
    question = QUESTIONS[key]
    lead = f"{parent} &middot; " if parent else ""
    return f"""<header id="report-header">
<p class="eyebrow">{lead}All entry-level data is synthetic &middot; analysis date {esc(tx['as_of'])}</p>
<h1>{esc(title)}</h1>
<p class="question" id="question">{esc(question)}</p>
</header>"""


def figure_divs(figs: list[go.Figure], prefix: str) -> list[str]:
    # fixed div ids keep the committed HTML stable between runs
    return [f.to_html(full_html=False, include_plotlyjs=(i == 0 and "cdn"), div_id=f"{prefix}-{i + 1}",
                      config={"displaylogo": False, "displayModeBar": False, "responsive": True})
            for i, f in enumerate(figs)]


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
.home h1 { font-size: 30px; margin: 8px 0 2px; }
.byline { font-size: 14px; color: var(--ink2); margin: 0 0 10px; }
.lede { font-size: 18px; line-height: 1.4; margin: 0 0 8px; max-width: 840px; }
.cards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 16px 0 18px; }
.qcard { display: flex; flex-direction: column; background: var(--card); border: 1px solid var(--line);
  border-radius: 8px; padding: 14px; color: var(--ink); text-decoration: none; }
@supports (grid-template-rows: subgrid) { .qcard { display: grid; grid-template-rows: subgrid; grid-row: span 5;
  row-gap: 0; } }
.qcard:hover, .qcard:focus-visible { border-color: var(--accent); }
.qcard h2 { font-size: 16px; margin: 0 0 6px; color: var(--accent); }
.qcard .q { font-size: 13.5px; line-height: 1.4; margin: 0 0 12px; flex: 1 0 auto; }
.qcard .v { font-size: 30px; font-weight: 650; font-variant-numeric: tabular-nums; }
.qcard .l { font-size: 12.5px; color: var(--ink2); }
.qcard .in { font-size: 12.5px; line-height: 1.45; color: var(--ink3); margin: 10px 0 0; padding-top: 10px;
  border-top: 1px solid var(--line); }
.steps { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px 20px; margin: 0; padding: 0;
  list-style: none; counter-reset: step; }
.steps li { counter-increment: step; position: relative; padding-left: 30px; font-size: 13px; line-height: 1.45;
  color: var(--ink2); }
.steps li::before { content: counter(step); position: absolute; left: 0; top: 0; width: 21px; height: 21px;
  border-radius: 50%; border: 1px solid var(--line); background: var(--card); color: var(--ink); font-size: 12px;
  font-weight: 600; display: flex; align-items: center; justify-content: center; }
.steps b { display: block; color: var(--ink); font-size: 14px; }
.links { display: flex; flex-wrap: wrap; gap: 4px 18px; }
.eyebrow { font-size: 12px; color: var(--ink3); margin: 0; }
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
  overflow-x: auto; }
.side .v { font-size: 26px; font-weight: 650; font-variant-numeric: tabular-nums; }
.side p { color: var(--ink2); font-size: 12.5px; line-height: 1.45; margin: 4px 0 0; }
.side hr { border: 0; border-top: 1px solid var(--line); margin: 12px 0; }
.side .v2 { font-size: 18px; font-weight: 600; font-variant-numeric: tabular-nums; }
.tbl { border-collapse: collapse; font-size: 12.5px; width: 100%; }
.tbl th, .tbl td { padding: 5px 8px; border-bottom: 1px solid var(--line); text-align: left; white-space: nowrap; }
.tbl th { color: var(--ink); font-weight: 600; } .tbl td { color: var(--ink2); }
.tbl .num { text-align: right; font-variant-numeric: tabular-nums; }
.note { color: var(--ink2); font-size: 13.5px; line-height: 1.5; margin: 10px 0 0; max-width: 900px; }
footer { border-top: 1px solid var(--line); margin-top: 18px; padding-top: 10px; font-size: 12px;
  color: var(--ink3); line-height: 1.6; }
.full h2 { font-size: 18px; margin: 30px 0 8px; border-top: 1px solid var(--line); padding-top: 18px; }
.full h3 { font-size: 15px; margin: 18px 0 6px; } .full p { color: var(--ink2); line-height: 1.5; max-width: 860px; }
.full .card { margin: 10px 0; }
@media (max-width: 980px) { .cards { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 760px) { .tiles, .row, .steps { grid-template-columns: 1fr; } .headline { font-size: 18px; }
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


def page(title: str, body: str, current: str) -> str:
    """One HTML page: the shared menu with `current` marked, then the body."""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(title)}</title>
<style>{CSS}</style></head><body>{nav(current)}{body}
<script>
(function() {{
  var dark = (document.documentElement.getAttribute('data-theme') === 'dark') ||
    (document.documentElement.getAttribute('data-theme') !== 'light' &&
     window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
  if (!dark || !window.Plotly) return;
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

def home_page(tx: dict, author: str) -> str:
    """One screen: what the project does, the four topic pages as cards (one number each), how it works."""
    cards = "".join(f"""<a class="qcard" id="card-{t['key']}" href="{t['file']}">
<h2>{esc(t['title'])}</h2>
<p class="q">{esc(t['question'])}</p>
<div class="v">{esc(tx[t['value']])}</div>
<div class="l">{esc(t['label'])}</div>
<p class="in">{esc(t['inside'])}</p>
</a>
""" for t in TOPICS)
    steps = "".join(f"<li><b>{esc(head)}</b>{esc(text)}</li>" for head, text in STEPS)
    byline = f'<p class="byline" id="byline">{esc(author)}</p>' if author else ""
    return f"""
<main class="home">
<header id="report-header">
<h1>{esc(SITE_TITLE)}</h1>
{byline}
<p class="lede" id="lede">{esc(SITE_SENTENCE)}</p>
<p class="notice" id="synthetic">All entry-level data is synthetic. The tariff rules, rates and deadlines are real
and sourced.</p>
</header>
<section class="cards" id="cards" aria-label="The four questions">
{cards}</section>
<section id="how">
<h2>How it works</h2>
<ol class="steps">{steps}</ol>
</section>
<footer id="report-footer">
<div class="links"><a href="{FULL_FILE}">Full report</a> <a href="{CODE_HREF}">Code</a>
<a href="../SOURCES.md">Sources</a> <span>Not legal advice; not affiliated with any firm.</span></div>
</footer>
</main>"""


# ---------- IEEPA refunds page ----------

def summary_page(tx: dict, t: pd.DataFrame, a: pd.DataFrame) -> str:
    chart = figure_divs([chart_deadlines(t, height=290)], "summary-chart")[0]
    return f"""
<main>
{topic_header("ieepa", "IEEPA tariff refund triage", tx)}
<p class="headline" id="headline">{esc(tx['headline_sentence'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['ieepa_total'])}</div><div class="l">recoverable IEEPA duty</div>
<div class="s">{esc(tx['ieepa_entries'])} entries</div></div>
<div class="tile"><div class="v">{esc(tx['urgent_90d'])}</div><div class="l">deadline within 90 days</div>
<div class="s">{esc(tx['urgent_90d_entries'])} entries; {esc(tx['due7_duty'])} due within 7 days</div></div>
<div class="tile"><div class="v">{esc(tx['dq_flagged'])}</div><div class="l">held up by filing errors</div>
<div class="s">{esc(tx['dq_flagged_entries'])} entries with a data-quality flag to clear before filing</div></div>
</section>
<section class="card" id="actions">
<h2>Top 10 actions</h2>
<p class="note" style="margin:0 0 6px">Ranked by deadline (within 7 days, 8 to 30, 31 to 90, over 90, none yet),
then by IEEPA duty within each group. {csv_link("refund_action_list.csv", "Download the ranked list (CSV)")}: the
first {len(a):,} of {esc(tx['ieepa_entries'])} entries.</p>
{action_table(a.head(10))}
</section>
<section class="row" id="deadlines">
<div class="card"><h2>Refund dollars by deadline month and route</h2>{chart}</div>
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
<p class="note" id="trust"><b>Can the data be trusted?</b> {esc(tx['trust_sentence'])}</p>
<p class="note" id="also-found">{esc(tx['also_found_sentence'])}</p>
<p class="note" id="stack-2026"><b>After IEEPA.</b> {esc(tx['stack_sentence'])}</p>
<section class="card" id="more-pages" style="margin-top:14px">
<h2>The other pages</h2>
<ul class="note" style="margin:0 0 0 18px;padding:0">
<li id="corrections-link"><a href="{CORRECTIONS_FILE}"><b>Corrections due</b></a>: {esc(tx['corr_headline_sentence'])}</li>
<li id="drawback-link"><a href="{DRAWBACK_FILE}"><b>Drawback</b></a>: {esc(tx['dbk_headline_sentence'])}</li>
<li id="s122-link"><a href="{S122_FILE}"><b>Section 122</b></a>: {esc(tx['s122_headline_sentence'])}</li>
</ul>
</section>
<footer id="report-footer">
All entry-level data is synthetic: three fictional importers, with fictional entries, parts, invoices and exports.
HTS numbers, Chapter 99 headings, duty rates and refund rules are real and sourced. Not legal advice; not affiliated
with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a>
</footer>
</main>"""


# ---------- full report (appendix) ----------

def chart_by_importer(t: pd.DataFrame) -> go.Figure:
    p = t.pivot_table(index="importer_name", columns="route", values="ieepa_duty", aggfunc="sum").fillna(0)
    fig = go.Figure()
    for r in ROUTE_ORDER:
        if r in p:
            fig.add_bar(y=p.index, x=p[r], name=r, orientation="h", customdata=[usd(v) for v in p[r]],
                        marker={"color": ROUTE_COLORS[r], "line": {"color": SURFACE, "width": 2}},
                        hovertemplate="%{y}<br>" + r + ": %{customdata}<extra></extra>")
    fig.update_layout(barmode="stack")
    style(fig, "IEEPA duty by importer and route", 320)
    fig.update_xaxes(tickformat="$~s", gridcolor=GRID, showgrid=True)
    fig.update_yaxes(tickformat=None, showgrid=False, autorange="reversed")
    return fig


def chart_monthly(con) -> go.Figure:
    m = con.execute("""SELECT entry_month, SUM(ieepa_duty) AS duty FROM marts.ieepa_by_program_month
                       GROUP BY 1 ORDER BY 1""").df()
    fig = go.Figure(go.Bar(x=m.entry_month, y=m.duty, marker={"color": SERIES[0]}, name="IEEPA duty",
                           customdata=[usd(v) for v in m.duty], hovertemplate="%{x}: %{customdata}<extra></extra>"))
    return style(fig, "IEEPA duty deposited, by entry month (collection 2025-02-04 to 2026-02-23)", 320)


def chart_programs(con) -> go.Figure:
    m = con.execute("""SELECT ieepa_program, SUM(ieepa_duty) AS duty FROM marts.ieepa_by_program_month
                       GROUP BY 1 ORDER BY 2""").df()
    fig = go.Figure(go.Bar(y=m.ieepa_program.map(lambda c: PROGRAM_LABELS.get(c, c)), x=m.duty, orientation="h",
                           marker={"color": SERIES[0]},
                           customdata=[usd(v) for v in m.duty], name="IEEPA duty",
                           hovertemplate="%{y}: %{customdata}<extra></extra>"))
    style(fig, "IEEPA duty by program", 320)
    fig.update_xaxes(tickformat="$~s", gridcolor=GRID, showgrid=True)
    fig.update_yaxes(tickformat=None, showgrid=False)
    return fig


def chart_scorecard(sc: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    names = sc.check_id.map(CHECK_PHRASES)
    for i, col in enumerate(["precision", "recall"]):
        fig.add_bar(x=names, y=sc[col], name=col.title(), marker={"color": SERIES[i]},
                    hovertemplate="%{x}<br>" + col + ": %{y:.3f}<extra></extra>")
    fig.update_layout(barmode="group")
    style(fig, "Validation checks scored against the planted-defect log", 380, ".0%")
    fig.update_yaxes(range=[0, 1.05])
    fig.update_xaxes(tickangle=-30)
    fig.update_layout(margin={"b": 130})
    return fig


STACK_SERIES = [("BASE", "Column 1 (base)"), ("SECTION_301", "Section 301, China"), ("IEEPA", "IEEPA"),
                ("SECTION_122", "Section 122"), ("SECTION_301_FL", "Section 301, forced labor"),
                ("SECTION_301_BR", "Section 301, Brazil"), ("SECTION_232_AUTO_PARTS", "Section 232, auto parts"),
                ("SECTION_232_METALS", "Section 232, metals")]
# one fixed color per program; Brazil is grey so it does not read as IEEPA's green
STACK_COLORS = [SERIES[0], SERIES[1], SERIES[2], SERIES[3], SERIES[4], "#8a8f98", SERIES[6 % len(SERIES)],
                SERIES[7 % len(SERIES)]]


def chart_stack(by_prog: pd.DataFrame, since: str = "2025-01") -> go.Figure:
    """Duty by program and entry month: IEEPA ends, Section 122 runs 150 days, the 2026 Section 301 duties start."""
    p = (by_prog[by_prog.entry_month >= since]
         .pivot_table(index="entry_month", columns="duty_program", values="duty", aggfunc="sum").fillna(0))
    fig = go.Figure()
    for i, (code, label) in enumerate(STACK_SERIES):
        if code in p:
            fig.add_bar(x=p.index, y=p[code], name=label, customdata=[usd(v) for v in p[code]],
                        marker={"color": STACK_COLORS[i % len(STACK_COLORS)], "line": {"color": SURFACE, "width": 1}},
                        hovertemplate="%{x}<br>" + label + ": %{customdata}<extra></extra>")
    fig.update_layout(barmode="stack")
    style(fig, "Duty by program and entry month", 440)
    # eight series: the legend goes under the plot so it cannot run into the title
    fig.update_layout(legend={"orientation": "h", "yanchor": "top", "y": -0.14, "x": 0}, margin={"b": 110})
    return fig


def chart_scenarios(sc: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for i, imp in enumerate(IMPORTER_NAMES):
        s = sc[sc.importer_id == imp]
        fig.add_bar(x=s.scenario, y=s.landed_cost_change_pct / 100, name=IMPORTER_NAMES[imp],
                    marker={"color": SERIES[i]}, hovertemplate="%{x}<br>" + IMPORTER_NAMES[imp]
                    + ": %{y:.1%}<extra></extra>")
    fig.update_layout(barmode="group")
    return style(fig, "Landed cost change against today's duty stack (12 months to the analysis date)", 380, ".0%")


def full_page(m: dict, t: pd.DataFrame, a: pd.DataFrame) -> str:
    tx = m["text"]
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    sc = pd.read_csv(OUTPUTS / "dq_scorecard.csv")
    scen = pd.read_csv(OUTPUTS / "scenario_by_importer.csv")
    by_prog = pd.read_csv(OUTPUTS / "duty_by_program_month.csv")
    figs = [chart_by_importer(t), chart_deadlines(t, "Refund dollars by deadline month and route (open deadlines)"),
            chart_monthly(con), chart_programs(con), chart_scorecard(sc), chart_scenarios(scen), chart_stack(by_prog)]
    con.close()
    d = figure_divs(figs, "chart")

    s = (t.groupby(["importer_name", "route", "path_label"], as_index=False)
          .agg(entries=("entry_number", "count"), duty=("ieepa_duty", "sum"), first=("deadline_date", "min")))
    s["o"] = s.route.map(ROUTE_ORDER.index)
    s = s.sort_values(["importer_name", "o", "duty"], ascending=[True, True, False])
    summary_tbl = table(pd.DataFrame({
        "Importer": s.importer_name, "Route": s.route, "Detail": s.path_label, "Entries": s.entries.map("{:,}".format),
        "IEEPA duty": s.duty.map(usd), "Earliest deadline": s["first"].fillna("none yet")}),
        numeric=("Entries", "IEEPA duty"))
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
    dp = m["analytics"]["duty_by_program"]
    stack_tbl = table(pd.DataFrame({"Program": [label for code, label in STACK_SERIES],
                                    "Duty": [usd(dp.get(code, 0)) for code, _ in STACK_SERIES],
                                    "Share of all duty": [f"{dp.get(code, 0) / sum(dp.values()):.1%}" for code, _ in STACK_SERIES]}),
                      numeric=("Duty", "Share of all duty"))
    sk = pd.DataFrame(m["analytics"]["stack_checks"])
    stack_checks_tbl = table(pd.DataFrame({"Check": sk.check_id.map(CHECK_PHRASES), "Lines": sk.exceptions.map("{:,}".format),
                                           "Duty at stake": sk.duty_at_stake.map(usd)}), numeric=("Lines", "Duty at stake"))
    exc = m["validation"]["exceptions_by_check"]
    exc_tbl = table(pd.DataFrame({"Check": [CHECK_PHRASES.get(k, k) for k in exc],
                                  "Exceptions": [f"{v:,}" for v in exc.values()]}), numeric=("Exceptions",))
    db = pd.DataFrame(m["analytics"]["drawback"]["by_importer"])
    db_tbl = table(pd.DataFrame({
        "Importer": db.importer_id.map(IMPORTER_NAMES), "Export shipments": db.exports_total.map("{:,}".format),
        "To Canada or Mexico": db.exports_usmca.map("{:,}".format), "Claimable": db.claimable.map(usd),
        "By substitution": db.substitution.map(usd), "By direct identification": db.direct.map(usd),
        "Needs inventory records": db.needs_records.map(usd), "IEEPA duty excluded": db.ieepa_excluded.map(usd)}),
        numeric=("Export shipments", "To Canada or Mexico", "Claimable", "By substitution",
                 "By direct identification", "Needs inventory records", "IEEPA duty excluded"))
    fta = pd.read_csv(OUTPUTS / "fta_summary.csv")
    fta_tbl = table(pd.DataFrame({
        "Importer": fta.importer_id.map(IMPORTER_NAMES), "Utilization": fta.utilization_rate.map("{:.1%}".format),
        "Missed lines": fta.missed_lines.map("{:,}".format), "Missed value": fta.missed_value.map(usd),
        "Duty overpaid": fta.base_duty_overpaid.map(usd), "Still claimable": fta.base_duty_recoverable.map(usd),
        "IEEPA duty on these lines": fta.ieepa_duty_on_missed.map(usd),
        "2026 stack duty a claim would have avoided": fta.stack_duty_avoidable.map(usd)}),
        numeric=("Utilization", "Missed lines", "Missed value", "Duty overpaid", "Still claimable",
                 "IEEPA duty on these lines", "2026 stack duty a claim would have avoided"))
    return f"""
<main class="full">
<p class="eyebrow">Analysis date {esc(tx['as_of'])}</p>
<h1>Full report: every chart and table</h1>
<p class="notice"><b>All entry-level data is synthetic.</b> Three fictional importers, {esc(tx['lines'])} entry lines
({esc(tx['data_start'])} to {esc(tx['data_end'])}). HTS numbers, Chapter 99 headings, rates and refund rules are real and sourced (SOURCES.md).</p>
<p class="notice" id="rules-note">{esc(tx['rules_as_of_note'])}</p>
<p class="headline">{esc(tx['headline_sentence'])}</p>
<p><b>{esc(tx['ieepa_total'])} of IEEPA duty</b> was paid on {esc(tx['ieepa_entries'])} entries
({esc(tx['ieepa_share_of_duty'])} of all duty). Claim in CAPE: {esc(tx['route_cape_duty'])}, of which
{esc(tx['cape_p3_duty'])} is CAPE Phase 3 for the importer with its own CIT case. Wait for CAPE class phase:
{esc(tx['route_class_duty'])}. Review filing first: {esc(tx['route_review_duty'])}.</p>
<h2>Refund triage</h2>
<p>Each entry with IEEPA duty is routed by the first matching rule in <code>config/refund_rules.yaml</code>:
unliquidated or liquidated within 80 days goes to CAPE; liquidated longer than that goes to CAPE Phase 3, open now
for an importer with its own CIT case and ordered on 2026-12-18 for every other importer as a class member, once CBP
gives notice. Entries with an IEEPA duty line dated outside the IEEPA collection window are filing errors and go to
review.</p>
<h3>What the 2026-12-18 class order moved</h3>
<p>{esc(tx['what_moved_sentence'])} The same entries on the same date, routed with and without the new rule. The
government reserved its appeal rights, so each class-route entry keeps its earlier route and deadline as a fallback:
{esc(tx['class_fallback_90d_duty'])} on {esc(tx['class_fallback_90d_entries'])} entries would have a fallback
deadline within 90 days.</p>
<div class="card" id="what-moved">{moved_tbl}</div>
<div class="card">{d[0]}</div>
<div class="card">{d[1]}</div>
<h3>By importer, route and detailed rule</h3>
<div class="card">{summary_tbl}</div>
<h3>Top 25 of the action list</h3>
<p>Ranked by deadline bucket (within 7 days, 8 to 30, 31 to 90, over 90, no deadline yet, deadline passed), then
by IEEPA duty within each bucket. {csv_link("refund_action_list.csv", "Download the ranked list (CSV)")}: the first
{len(a):,} of {esc(tx['ieepa_entries'])} entries.</p>
<div class="card">{action_table(a.head(25))}</div>
<h2>Where the IEEPA duty came from</h2>
<div class="card">{d[2]}</div>
<div class="card">{d[3]}</div>
<h2>The 2026 duty stack</h2>
<p>{esc(tx['stack_sentence'])} Every layer is priced from one rules file (<code>config/tariff_stack.yaml</code>):
dates, countries, rates, caps that include the column 1 rate, exemption headings and a source per rule.</p>
<div class="card" id="stack-chart">{d[6]}</div>
<div class="card">{stack_tbl}</div>
<h3>Filings checked against the stack</h3>
<div class="card">{stack_checks_tbl}</div>
<h2>Data quality</h2>
<p>{esc(tx['exceptions_total'])} exceptions across {esc(tx['checks'])} checks. Scored against the planted-defect log:
pooled recall {esc(tx['pooled_recall'])} and precision {esc(tx['pooled_precision'])}; mean per-check precision
{esc(tx['macro_precision'])} and recall {esc(tx['macro_recall'])}. Misses are deliberate hard cases: undervaluation
of 1 to 2 percent sits inside the 2 percent tolerance, and re-keyed model codes defeat the near-duplicate rule (fuzzy
score alone would flag {esc(tx['fuzzy_only_pairs'])} pairs at {esc(tx['fuzzy_only_precision'])} precision).</p>
<div class="card">{d[4]}</div>
<div class="card">{score_tbl}</div>
<div class="card">{exc_tbl}</div>
<h2>Duty drawback (unused merchandise, 19 U.S.C. 1313(j))</h2>
<p>{esc(tx['dbk_headline_sentence'])} The claim ledger, the designation choices and the proof gaps are on the
<a href="{DRAWBACK_FILE}">drawback page</a>.</p>
<p id="drawback-note">{esc(tx['drawback_note'])} {esc(tx['drawback_bridge_sentence'])}</p>
<div class="card">{db_tbl}</div>
<h2>USMCA utilization</h2>
<p>USMCA-eligible Canadian and Mexican lines filed without the preference claim. Base duty is recoverable by a
post-importation claim within one year of importation.</p>
<div class="card">{fta_tbl}</div>
<h2>Tariff scenarios</h2>
<div class="card">{d[5]}</div>
<footer>Method, sources and limitations: README.md, SOURCES.md, DECISIONS.md. Synthetic data. Not legal advice.
</footer>
</main>"""


# ---------- corrections page ----------

TOOL_ORDER = ["Post summary correction", "Extension request, then PSC", "Protest", "Post-importation USMCA claim"]
TOOL_COLORS = dict(zip(TOOL_ORDER, SERIES, strict=False))


CORRECTIONS_CHART_DAYS = 365  # the chart shows the next 12 months; later dates belong to extended entries


def chart_corrections(a: pd.DataFrame, height: int = 300) -> go.Figure:
    """Duty to correct by deadline month and tool, for candidates with a filing date in the next 12 months."""
    d = a[a.days_remaining.notna() & a.days_remaining.between(0, CORRECTIONS_CHART_DAYS)].copy()
    d["month"] = pd.to_datetime(d.deadline_date).dt.to_period("M")
    d["amount"] = d.duty_impact.abs()
    p = d.pivot_table(index="month", columns="tool_label", values="amount", aggfunc="sum").fillna(0)
    if len(p):
        p = p.reindex(pd.period_range(p.index.min(), p.index.max(), freq="M"), fill_value=0)
    x = [m.strftime("%b %Y") for m in p.index]
    fig = go.Figure()
    for tool in [c for c in TOOL_ORDER if c in p.columns]:
        fig.add_bar(x=x, y=p[tool], name=tool, customdata=[usd(v) for v in p[tool]],
                    marker={"color": TOOL_COLORS[tool], "line": {"color": SURFACE, "width": 2}},
                    hovertemplate="%{x}<br>" + tool + ": %{customdata}<extra></extra>")
    fig.update_layout(barmode="stack")
    return style(fig, None, height)


def correction_table(a: pd.DataFrame) -> str:
    def signed(v):
        return ("+" if v > 0 else "-" if v < 0 else "") + usd(abs(v))
    d = pd.DataFrame({
        "Rank": a["rank"].map(str), "Entry, line": a.entry_number + ", " + a.line_number.map(str),
        "Broker": a.broker_name, "Issue": a.issue, "Tool": a.tool_label, "Duty": a.duty_impact.map(signed),
        "Deadline": a.deadline_date.fillna("none"), "Days left": a.days_remaining.map(days_text)})
    return table(d, numeric=("Rank", "Duty", "Days left"))


def corrections_page(m: dict, a: pd.DataFrame) -> str:
    tx, c = m["text"], m["analytics"]["corrections"]
    chart = figure_divs([chart_corrections(a)], "corrections-chart")[0]
    order = ["PSC", "EXTENSION_THEN_PSC", "PROTEST", "CLAIM_1520D", "PRIOR_DISCLOSURE", "FIX_AT_SOURCE", "CLOSED"]
    bt = pd.DataFrame(c["by_tool"]).set_index("tool").reindex([k for k in order if k in {r["tool"] for r in c["by_tool"]}])
    tool_tbl = table(pd.DataFrame({
        "Tool": bt.tool_label, "Lines": bt.lines.map("{:,}".format), "Entries": bt.entries.map("{:,}".format),
        "Overpaid, to recover": bt.overpaid.map(usd), "Underpaid, owed": bt.underpaid.map(usd),
        "Earliest deadline": bt.earliest_deadline.map(lambda v: v if isinstance(v, str) else "none")}),
        numeric=("Lines", "Entries", "Overpaid, to recover", "Underpaid, owed"))
    bb = pd.DataFrame(c["by_broker"])
    broker_tbl = table(pd.DataFrame({
        "Broker (fictional)": bb.broker_name, "Open candidates": bb.candidates.map("{:,}".format),
        "PSC lines": bb.psc_lines.map("{:,}".format), "Overpaid": bb.overpaid.map(usd),
        "Underpaid": bb.underpaid.map(usd), "Due within 30 days": bb.due_30d.map("{:,}".format)}),
        numeric=("Open candidates", "PSC lines", "Overpaid", "Underpaid", "Due within 30 days"))
    rates = pd.read_csv(OUTPUTS / "broker_error_rates.csv")
    top = rates.sort_values(["broker_id", "per_1000_lines"], ascending=[True, False]).groupby("broker_id").head(2)
    rate_tbl = table(pd.DataFrame({
        "Broker (fictional)": top.broker_name, "Most frequent issue": top.issue,
        "Per 1,000 lines filed": top.per_1000_lines.map("{:.1f}".format), "Candidates": top.candidates.map("{:,}".format)}),
        numeric=("Per 1,000 lines filed", "Candidates"))
    pd_row = bt.loc["PRIOR_DISCLOSURE"] if "PRIOR_DISCLOSURE" in bt.index else None
    later = a[a.days_remaining.notna() & (a.days_remaining > CORRECTIONS_CHART_DAYS)]
    later_text = (f"Not shown: {usd(later.duty_impact.abs().sum())} on {len(later):,} lines whose last filing day is "
                  f"more than 12 months away (entries with extended liquidation).") if len(later) else ""
    return f"""
<main>
{topic_header("corrections", "Corrections due", tx)}
<p class="headline" id="headline">{esc(tx['corr_headline_short'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['corr_overpaid'])}</div><div class="l">overpaid, still recoverable</div>
<div class="s">{esc(tx['corr_overpaid_lines'])} lines: PSC, protest or USMCA claim</div></div>
<div class="tile"><div class="v">{esc(tx['corr_underpaid'])}</div><div class="l">underpaid, to put right</div>
<div class="s">{esc(tx['corr_underpaid_lines'])} lines: PSC with payment, or prior disclosure</div></div>
<div class="tile"><div class="v">{esc(tx['corr_due30_lines'])}</div><div class="l">lines due within 30 days</div>
<div class="s">{esc(tx['corr_due30_duty'])} of duty; {esc(tx['corr_psc_30d_lines'])} of the lines are PSCs</div></div>
</section>
<p class="note" id="headline-detail" style="margin:0 0 14px">{esc(tx['corr_headline_detail'])}</p>
<section class="card" id="actions">
<h2>Top 10 corrections</h2>
<p class="note" style="margin:0 0 6px">Ranked by deadline (within 7 days, 8 to 30, 31 to 90, over 90, none), then by
duty. A plus sign is duty to recover, a minus sign is duty owed.
{csv_link("correction_action_list.csv", "Download the ranked list (CSV)")}: the first {len(a):,} corrections.
{csv_link("psc_requests_by_broker.csv", "Download the request sheet for each broker (CSV)")}.</p>
{correction_table(a.head(10))}
</section>
<section class="row" id="deadlines">
<div class="card"><h2>Duty to correct by deadline month and tool, next 12 months</h2>{chart}
<p class="note" style="margin:4px 0 0">{esc(later_text)}</p></div>
<div class="card side" id="no-deadline" aria-label="Candidates without a filing date">
<h2>No filing date</h2><div class="v">{esc(usd(pd_row.underpaid) if pd_row is not None else usd(0))}</div>
<p>Underpaid duty on entries that can no longer take a PSC. The route is a prior disclosure: no deadline, but it
only helps before CBP opens a formal investigation.</p>
<hr><h2>Closed</h2><div class="v2">{esc(tx['corr_closed_overpaid'])}</div>
<p>{esc(tx['corr_closed_lines'])} lines overpaid on entries past the 180-day protest period or the one-year
USMCA claim period.</p>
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
entries. {esc(tx['corr_psc_before_cape'])} PSC lines sit on entries that also have an IEEPA refund to claim in
CAPE: CBP asks for the PSC first.</p>
{broker_tbl}
<h2 style="margin-top:14px">Where the errors come from</h2>
{rate_tbl}
</section>
<footer id="report-footer">
All entry-level data is synthetic: three fictional importers and six fictional brokers, with fictional entries, parts
and invoices. The correction rules (PSC window, protest, 19 U.S.C. 1520(d), prior disclosure) are real and sourced.
Not legal advice; not affiliated with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a>
</footer>
</main>"""


# ---------- drawback page ----------

DRAWBACK_SERIES = [("SUBSTITUTION", "Substitution", SERIES[0]), ("DIRECT_IDENTIFICATION", "Direct identification", SERIES[2]),
                   ("needs", "Direct identification, needs inventory records", "#a8a7a2")]


def chart_drawback(rows: list[dict], height: int = 300) -> go.Figure:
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
    fig.add_scatter(y=list(p.index), x=p.sum(axis=1), mode="text", text=[usd(v) for v in p.sum(axis=1)],
                    textposition="middle right", showlegend=False, hoverinfo="skip", cliponaxis=False)
    fig.update_layout(barmode="stack")
    fig = style(fig, None, height, yfmt="")
    fig.update_xaxes(tickformat="$~s", showgrid=True, gridcolor=GRID, range=[0, float(p.sum(axis=1).max()) * 1.3])
    fig.update_yaxes(automargin=True, showgrid=False, ticksuffix="  ")
    return fig


def drawback_page(m: dict) -> str:
    tx, d = m["text"], m["analytics"]["drawback"]
    rules = yaml.safe_load((CONFIG / "drawback_rules.yaml").read_text())
    chart = figure_divs([chart_drawback(d["by_program"])], "drawback-chart")[0]

    def signed(v):
        return ("+" if v > 0 else "-" if v < 0 else "") + usd(abs(v))

    b = pd.DataFrame(d["bridge"])
    bridge_tbl = table(pd.DataFrame({
        "Step": b.step, "Claimable drawback": b.claimable_drawback.map(lambda v: usd(v, 2)),
        "Change": [signed(v) if i else "" for i, v in enumerate(b.change)]}), numeric=("Claimable drawback", "Change"))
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
{topic_header("drawback", "Duty drawback", tx)}
<p class="headline" id="headline">{esc(tx['dbk_headline_sentence'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['drawback'])}</div><div class="l">claimable now</div>
<div class="s">{esc(tx['dbk_substitution'])} substitution, {esc(tx['dbk_direct'])} direct identification</div></div>
<div class="tile"><div class="v">{esc(tx['dbk_needs_records'])}</div><div class="l">needs inventory records</div>
<div class="s">{esc(tx['dbk_exports_usmca_no_lot'])} shipments to Canada and Mexico with no lot reference</div></div>
<div class="tile"><div class="v">{esc(tx['dbk_held_back'])}</div><div class="l">held back by the lesser-of limit</div>
<div class="s">binds on {esc(tx['dbk_limit_binds_share'])} of substitution designations</div></div>
</section>
<section class="card" id="ledger">
<h2>Ten largest designations</h2>
<p class="note" style="margin:0 0 6px">{csv_link("drawback_matches.csv", "Download the full ledger (CSV)")}: one row
per shipment and import line ({len(led):,} rows), with the provision, the method, both per-unit amounts and the
refund by duty program.</p>
{top_tbl}
</section>
<section class="row" id="by-program">
<div class="card"><h2>Drawback by duty program and method</h2>{chart}
<p class="note" style="margin:4px 0 0">Eligibility by program comes from <code>config/tariff_stack.yaml</code>.
Not in these figures: {esc(tx['dbk_ieepa_excluded'])} of IEEPA duty on the designated imports (recovered through
the refund routes) and {esc(tx['dbk_s232_excluded'])} of Section 232 duty (no unused merchandise drawback).
{esc(tx['s122_drawback_split_sentence'])}</p></div>
<div class="card side" id="sequence" aria-label="What has to happen first">
<h2>File CAPE first</h2><div class="v">{esc(tx['dbk_cape_first'])}</div>
<p>of claimable drawback sits on {esc(tx['dbk_cape_first_entries'])} entries that still have an IEEPA refund to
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
<h2 style="margin-top:12px">From the first estimate to this one</h2>
{bridge_tbl}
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
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a>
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

    def row(cells: list[str], cls: str = "") -> str:
        tds = "".join(f'<td data-label="{esc(c)}"{" class=num" if c == "Duty paid" else ""}>{v}</td>'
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
    head = "".join(f'<th class="{"num" if c == "Duty paid" else ""}">{esc(c)}</th>' for c in cols)
    widths = "".join(f'<col style="width:{w}%">' for w in (13, 11, 15, 18, 10, 8, 25))
    program_tbl = (f'<table class="tbl wrap" id="program-table"><colgroup>{widths}</colgroup><thead><tr>{head}</tr>'
                   f'</thead><tbody>{"".join(rows)}</tbody></table>')

    by_id = {p["id"]: p for p in programs}
    dates = {"s122_start": by_id["SECTION_122"]["window"]["start"], "s122_end": by_id["SECTION_122"]["window"]["end"],
             "fl_start": by_id["SECTION_301_FL"]["window"]["start"]}
    ccols = ["Check", "What it means", "Lines", "Duty at stake", "The lines"]
    crows = "".join(
        "<tr>" + "".join(f'<td data-label="{esc(c)}"{" class=num" if c in ("Lines", "Duty at stake") else ""}>{v}</td>'
                         for c, v in zip(ccols, [
                             esc(CHECK_PHRASES[k["check_id"]]), esc(STACK_CHECK_NOTES[k["check_id"]].format(**dates)),
                             f"{int(k['exceptions']):,}", usd(k["duty_at_stake"]),
                             csv_link(f"exceptions/{k['check_id']}.csv", "Download (CSV)")], strict=True)) + "</tr>"
        for k in m["analytics"]["stack_checks"])
    chead = "".join(f'<th class="{"num" if c in ("Lines", "Duty at stake") else ""}">{esc(c)}</th>' for c in ccols)
    checks_tbl = (f'<table class="tbl wrap" id="checks-table"><colgroup><col style="width:22%"><col style="width:46%">'
                  f'<col style="width:8%"><col style="width:11%"><col style="width:13%"></colgroup>'
                  f"<thead><tr>{chead}</tr></thead><tbody>{crows}</tbody></table>")
    fig = chart_stack(pd.read_csv(OUTPUTS / "duty_by_program_month.csv"))
    fig.update_layout(title=None, margin={"t": 28})  # the card heading is the title
    chart = figure_divs([fig], "tariffs-chart")[0]
    return f"""
<main>
{topic_header("tariffs", "2026 tariffs", tx)}
<p class="headline" id="headline">{esc(tx['stack_headline_short'])}</p>
<section class="card" id="programs">
<h2>The tariffs that apply after IEEPA, and what these importers paid</h2>
<p class="note" id="headline-detail" style="margin:0 0 6px">{esc(tx['stack_breakdown_sentence'])} Duty paid is on
the synthetic entries. Legal status as read on
{esc(cfg['legal_status_read_date'])}, with the document it was read from in each row.</p>
{program_tbl}
</section>
<section class="card" id="filing-errors">
<h2>Was it filed correctly?</h2>
<p class="note" style="margin:0 0 6px">Four stacking checks found {esc(tx['stack_exceptions'])} lines carrying
{esc(tx['stack_duty_not_owed'])} of duty that was not owed or not filed. Every one of these lines is on the
<a href="{CORRECTIONS_FILE}">corrections list</a> with the tool that fixes it and the last filing day.</p>
{checks_tbl}
</section>
<section class="card" id="s122-calendar">
<h2>Section 122: is a refund still possible?</h2>
<p class="note" style="margin:0">{esc(tx['s122_status_short'])} {esc(tx['s122_headline_sentence'])} The calendar
lists, for each entry, the last day to ask for an extension, the protest date and the court deadline.</p>
<a class="btn" id="s122-link" href="{S122_FILE}">Open the Section 122 refund calendar</a>
</section>
<section class="card" id="by-month">
<h2>Duty by program and entry month</h2>
{chart}
</section>
<footer id="report-footer">
All entry-level data is synthetic: three fictional importers and their entries. The programs, dates, rates and court
documents are real and sourced. Section 232 is counted only from 2026-02-24 (auto parts) and 2026-04-06 (metals),
which understates it. Not legal advice; not affiliated with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a>
</footer>
</main>"""


# ---------- Section 122 page ----------

def chart_s122(rows: list[dict], height: int = 300) -> go.Figure:
    """Duty in dispute by the month its next date falls in, split by the step due then."""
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
    fig.update_layout(barmode="stack", showlegend=len(p.columns) > 1)
    return style(fig, None, height)


def s122_page(m: dict) -> str:
    tx, s = m["text"], m["analytics"]["s122"]
    rules = yaml.safe_load((CONFIG / "s122_rules.yaml").read_text())
    chart = figure_divs([chart_s122(s["by_month"])], "s122-chart")[0]
    a = pd.read_csv(OUTPUTS / "s122_action_list.csv")
    top = a[a.in_dispute].head(10)
    top_tbl = table(pd.DataFrame({
        "Entry": top.entry_number, "Broker": top.broker_name,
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
{topic_header("s122", "Section 122: keeping a refund possible", tx,
              parent=f'<a href="{TARIFFS_FILE}">2026 tariffs</a>')}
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
<div class="card"><h2>Duty in dispute by the month of its next date</h2>{chart}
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
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a>
</footer>
</main>"""


def main() -> None:
    m = build()
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    a = pd.read_csv(OUTPUTS / "refund_action_list.csv")
    REPORTS.mkdir(exist_ok=True)
    ca = pd.read_csv(OUTPUTS / "correction_action_list.csv")
    site_cfg = yaml.safe_load((CONFIG / "site.yaml").read_text()) or {}
    author = str(site_cfg.get("author_name") or "").strip()  # shown under the home page title; empty shows none
    for name, title, body in [(HOME_FILE, SITE_TITLE, home_page(m["text"], author)),
                              (TARIFFS_FILE, f"2026 tariffs: {SITE_TITLE}", tariffs_page(m)),
                              (SUMMARY_FILE, f"IEEPA refunds: {SITE_TITLE}", summary_page(m["text"], t, a)),
                              (FULL_FILE, f"Full report: {SITE_TITLE}", full_page(m, t, a)),
                              (CORRECTIONS_FILE, f"Corrections due: {SITE_TITLE}", corrections_page(m, ca)),
                              (DRAWBACK_FILE, f"Duty drawback: {SITE_TITLE}", drawback_page(m)),
                              (S122_FILE, f"Section 122 refund calendar: {SITE_TITLE}", s122_page(m))]:
        out = REPORTS / name
        out.write_text(page(title, body, name))
        print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
