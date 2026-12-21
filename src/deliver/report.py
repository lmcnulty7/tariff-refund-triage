"""Static HTML reports (plotly), viewable without running anything.

reports/ieepa_refund_triage_report.html  one-screen summary: headline, three KPIs, deadline chart, top 10 actions
reports/full_report.html                 appendix with every chart and table (sources of the summary numbers)

Every number on both pages comes from outputs/ (metrics.json and the CSVs), never from literals in this file.
Reader-facing text uses plain labels (common.labels); the codes stay in the CSVs. plotly.js is loaded from its
CDN at the exact version bundled with the Python package.
"""
from __future__ import annotations

import html
import json

import duckdb
import pandas as pd
import plotly.graph_objects as go

from common.labels import CHECK_PHRASES, IMPORTER_NAMES, PROGRAM_LABELS, ROUTE_ORDER
from common.paths import OUTPUTS, REPORTS, WAREHOUSE
from deliver.charts import GRID, ROUTE_COLORS, SERIES, SERIES_DARK, SURFACE, chart_deadlines, style
from deliver.metrics import build, usd

SUMMARY_FILE, FULL_FILE = "ieepa_refund_triage_report.html", "full_report.html"
CORRECTIONS_FILE = "corrections_report.html"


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
@media (max-width: 760px) { .tiles, .row { grid-template-columns: 1fr; } .headline { font-size: 18px; } }
"""


def page(title: str, body: str) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(title)}</title>
<style>{CSS}</style></head><body>{body}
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


# ---------- summary page ----------

def summary_page(tx: dict, t: pd.DataFrame, a: pd.DataFrame) -> str:
    chart = figure_divs([chart_deadlines(t, height=290)], "summary-chart")[0]
    return f"""
<main>
<header id="report-header">
<p class="eyebrow">Portfolio project &middot; analysis date {esc(tx['as_of'])}</p>
<h1>IEEPA tariff refund triage</h1>
<p class="notice">All entry-level data is synthetic: three fictional importers. HTS numbers, duty rates and refund
rules are real and sourced.</p>
<p class="notice" id="rules-note">{esc(tx['rules_as_of_note'])}</p>
</header>
<p class="headline" id="headline">{esc(tx['headline_sentence'])}</p>
<p class="note" id="corrections-link" style="margin:0 0 12px"><a href="{CORRECTIONS_FILE}"><b>Corrections due</b></a>:
{esc(tx['corr_headline_sentence'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['ieepa_total'])}</div><div class="l">recoverable IEEPA duty</div>
<div class="s">{esc(tx['ieepa_entries'])} entries</div></div>
<div class="tile"><div class="v">{esc(tx['urgent_90d'])}</div><div class="l">deadline within 90 days</div>
<div class="s">{esc(tx['urgent_90d_entries'])} entries; {esc(tx['due7_duty'])} due within 7 days</div></div>
<div class="tile"><div class="v">{esc(tx['dq_flagged'])}</div><div class="l">held up by filing errors</div>
<div class="s">{esc(tx['dq_flagged_entries'])} entries with a data-quality flag to clear before filing</div></div>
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
<section class="card" id="actions">
<h2>Top 10 actions</h2>
<p class="note" style="margin:0 0 6px">Ranked by deadline (within 7 days, 8 to 30, 31 to 90, over 90, none yet),
then by IEEPA duty within each group. Full list: <code>outputs/refund_action_list.csv</code>.</p>
{action_table(a.head(10))}
</section>
<p class="note" id="trust"><b>Can the data be trusted?</b> {esc(tx['trust_sentence'])}</p>
<p class="note" id="also-found">{esc(tx['also_found_sentence'])}</p>
<p class="note" id="stack-2026"><b>After IEEPA.</b> {esc(tx['stack_sentence'])}</p>
<footer id="report-footer">
Synthetic data: the importers, entries, parts, invoices and exports are fictional. HTS numbers, Chapter 99
headings, rates and refund rules are real and sourced. Not legal advice; not affiliated with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a> &middot;
<a href="{FULL_FILE}">Full report (every chart and table)</a> &middot;
<a href="{CORRECTIONS_FILE}">Corrections due</a>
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
    db = pd.read_csv(OUTPUTS / "drawback_summary.csv")
    db_tbl = table(pd.DataFrame({
        "Importer": db.importer_id.map(IMPORTER_NAMES), "Exports matched": db.exports_matched.map("{:,}".format),
        "Exports to Canada or Mexico (left out)": db.exports_to_usmca_excluded.map("{:,}".format),
        "If every export counted": db.estimate_if_all_exports_counted.map(usd),
        "Designated duty": db.designated_duty.map(usd), "Estimated drawback": db.estimated_drawback.map(usd),
        "IEEPA duty excluded": db.ieepa_excluded.map(usd)}),
        numeric=("Exports matched", "Exports to Canada or Mexico (left out)", "If every export counted",
                 "Designated duty", "Estimated drawback", "IEEPA duty excluded"))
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
<p class="eyebrow">Portfolio project &middot; analysis date {esc(tx['as_of'])} &middot;
<a href="{SUMMARY_FILE}">back to the one-screen summary</a></p>
<h1>IEEPA tariff refund triage: full report</h1>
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
by IEEPA duty within each bucket.</p>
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
<h2>Duty drawback (substitution, 19 U.S.C. 1313(j)(2))</h2>
<p>Exports to countries outside USMCA matched to imports of the same 8-digit HTS within five years; IEEPA duty
excluded because it is recovered through the refund routes.</p>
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
<header id="report-header">
<p class="eyebrow">Portfolio project &middot; analysis date {esc(tx['as_of'])} &middot;
<a href="{SUMMARY_FILE}">IEEPA refund summary</a> &middot; <a href="{FULL_FILE}">full report</a></p>
<h1>Corrections due</h1>
<p class="notice">All entry-level data is synthetic: three fictional importers and six fictional brokers. The
correction rules (PSC window, protest, 19 U.S.C. 1520(d), prior disclosure) are real and sourced.</p>
</header>
<p class="headline" id="headline">{esc(tx['corr_headline_sentence'])}</p>
<section class="tiles" id="kpis" aria-label="Key figures">
<div class="tile"><div class="v">{esc(tx['corr_overpaid'])}</div><div class="l">overpaid, still recoverable</div>
<div class="s">{esc(tx['corr_overpaid_lines'])} lines: PSC, protest or USMCA claim</div></div>
<div class="tile"><div class="v">{esc(tx['corr_underpaid'])}</div><div class="l">underpaid, to put right</div>
<div class="s">{esc(tx['corr_underpaid_lines'])} lines: PSC with payment, or prior disclosure</div></div>
<div class="tile"><div class="v">{esc(tx['corr_due30_lines'])}</div><div class="l">lines due within 30 days</div>
<div class="s">{esc(tx['corr_due30_duty'])} of duty; {esc(tx['corr_psc_30d_lines'])} of the lines are PSCs</div></div>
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
<section class="card" id="actions">
<h2>Top 10 corrections</h2>
<p class="note" style="margin:0 0 6px">Ranked by deadline (within 7 days, 8 to 30, 31 to 90, over 90, none), then by
duty. A plus sign is duty to recover, a minus sign is duty owed. Full list:
<code>outputs/correction_action_list.csv</code>; the sheet to send each broker:
<code>outputs/psc_requests_by_broker.csv</code>.</p>
{correction_table(a.head(10))}
</section>
<section class="card" id="by-tool" style="margin-top:14px">
<h2>Which tool applies</h2>
<p class="note" style="margin:0 0 6px">A post summary correction is possible until the earlier of 300 days after
entry and 15 days before scheduled liquidation. After liquidation an overpayment needs a protest within 180 days and
an underpayment a prior disclosure. A USMCA claim that was not made is a 19 U.S.C. 1520(d) claim within one year of
importation, never a PSC. IEEPA duty is not in these figures: it is recovered through the refund routes.</p>
{tool_tbl}
</section>
<section class="card" id="by-broker" style="margin-top:14px">
<h2>By broker</h2>
<p class="note" style="margin:0 0 6px">Each importer uses one broker for land-border entries and one for ocean
entries. {esc(tx['corr_psc_before_cape'])} PSC lines sit on entries that also have an IEEPA refund to claim in
CAPE: CBP asks for the PSC first.</p>
{broker_tbl}
<h2 style="margin-top:14px">Where the errors come from</h2>
{rate_tbl}
</section>
<footer id="report-footer">
Synthetic data: the importers, brokers, entries, parts and invoices are fictional. The correction rules are real and
sourced. Not legal advice; not affiliated with any firm.<br>
<a href="../README.md">README</a> &middot; <a href="../SOURCES.md">SOURCES.md</a> &middot;
<a href="{SUMMARY_FILE}">IEEPA refund summary</a> &middot; <a href="{FULL_FILE}">Full report</a>
</footer>
</main>"""


def main() -> None:
    m = build()
    t = pd.read_csv(OUTPUTS / "refund_triage_entries.csv")
    a = pd.read_csv(OUTPUTS / "refund_action_list.csv")
    REPORTS.mkdir(exist_ok=True)
    ca = pd.read_csv(OUTPUTS / "correction_action_list.csv")
    for name, title, body in [(SUMMARY_FILE, "IEEPA Refund Triage", summary_page(m["text"], t, a)),
                              (FULL_FILE, "IEEPA Refund Triage Full Report", full_page(m, t, a)),
                              (CORRECTIONS_FILE, "Corrections Due", corrections_page(m, ca))]:
        out = REPORTS / name
        out.write_text(page(title, body))
        print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
