"""One rule for every chart on a page (DECISIONS.md D106, improvement 5): the heading states the finding, the
value axis starts at zero, every bar is labeled, at most four series, no empty category at the end, and no
title drawn inside the chart. deliver.charts.standard enforces it and deliver.report.chart_card is the only way
a chart reaches a page."""
import re

import plotly.graph_objects as go
import pytest

from common.paths import ROOT
from deliver.charts import MAX_SERIES, standard, total_labels
from deliver.report import chart_card

SITE = ROOT / "site"
X = ["Jan 2027", "Feb 2027", "Mar 2027"]


def _bars(n: int = 1, labeled: bool = True, y=(3.0, 2.0, 1.0)) -> go.Figure:
    fig = go.Figure()
    for i in range(n):
        fig.add_bar(x=X, y=list(y), name=f"series {i}", text=[str(v) for v in y] if labeled else None)
    return fig


def test_a_good_chart_passes_and_is_marked():
    fig = standard(_bars())
    assert fig.layout.meta["standard"] is True and fig.layout.yaxis.rangemode == "tozero"
    stacked = _bars(3, labeled=False)
    total_labels(stacked, X, [9.0, 6.0, 3.0], fmt=str)
    assert standard(stacked).layout.meta["standard"] is True       # a total on each stack counts as its label
    dense = go.Figure(go.Bar(x=[str(i) for i in range(12)], y=[1.0] * 12, text=["1"] * 12))
    assert standard(dense).layout.meta["narrow_text"] is True      # labels stand upright on a narrow screen


@pytest.mark.parametrize("broken, why", [
    (lambda: _bars(MAX_SERIES + 1), "series"),
    (lambda: _bars(labeled=False), "value"),
    (lambda: _bars(y=(3.0, 2.0, 0.0)), "empty category"),
    (lambda: _bars().update_layout(title={"text": "A title inside the chart"}), "heading"),
    (lambda: _bars().update_yaxes(range=[1, 4]), "zero"),
    (lambda: go.Figure(go.Scatter(x=X, y=[1, 2, 3])), "bars"),
])
def test_a_chart_that_breaks_the_rule_stops_the_build(broken, why):
    with pytest.raises(AssertionError, match=why):
        standard(broken())


def test_a_chart_heading_states_a_finding():
    html = chart_card(_bars(), "January 2027 is the heaviest month: 3 of 6", "t")
    assert html.startswith('<h2 class="finding" id="t-finding">January 2027 is the heaviest month: 3 of 6</h2>')
    with pytest.raises(AssertionError, match="finding"):
        chart_card(_bars(), "Duty by month", "t")                   # a label, not a finding


@pytest.mark.parametrize("page", sorted(p.name for p in SITE.glob("*.html")))
def test_every_chart_on_a_page_went_through_the_rule(page):
    html = (SITE / page).read_text()
    plots = len(re.findall(r"Plotly\.newPlot\(", html))
    marked = len(re.findall(r'"meta":\{[^}]*"standard":true', html))
    assert marked == plots, page                                     # no chart reaches a page another way
    assert html.count('<h2 class="finding"') == plots, page         # each has a heading that states its finding
    for finding in re.findall(r'<h2 class="finding"[^>]*>([^<]+)</h2>', html):
        assert re.search(r"\d", finding), finding
    assert not re.search(r'"title":\{[^}]*"text":"[^"]', html), page  # nothing titled inside a chart


def test_the_page_charts_are_the_ones_expected():
    counts = {p.name: len(re.findall(r"Plotly\.newPlot\(", p.read_text())) for p in SITE.glob("*.html")}
    assert counts == {"404.html": 0, "index.html": 0, "calendar.html": 0, "corrections.html": 1, "drawback.html": 2,
                      "tariffs-2026.html": 1, "section122.html": 1, "ieepa.html": 1, "full_report.html": 5}
