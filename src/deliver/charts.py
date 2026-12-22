"""Plotly figures shared by the static report and the Streamlit app, so both show the same chart."""
from __future__ import annotations

import textwrap

import pandas as pd
import plotly.graph_objects as go

from common.labels import ROUTE_ORDER
from deliver.metrics import usd

# Reference categorical palette (fixed order, validated for adjacent-pair CVD separation). A route always gets
# the same color: color follows the entity, never its rank or which routes happen to be on screen.
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SERIES_DARK = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"]
ROUTE_COLORS = dict(zip(ROUTE_ORDER, SERIES, strict=False))
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e6e5e1", "#ffffff"


def style(fig: go.Figure, title: str | None, height: int = 380, yfmt: str = "$~s") -> go.Figure:
    fig.update_layout(
        title={"text": title, "x": 0, "font": {"size": 15, "color": INK}} if title else None, height=height,
        margin={"l": 56, "r": 12, "t": 64 if title else 28, "b": 40}, paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font={"family": "Inter, system-ui, sans-serif", "size": 12, "color": INK2},
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0, "xanchor": "left",
                "traceorder": "normal"}, hoverlabel={"font_size": 12}, bargap=0.3, barcornerradius=4,
    )
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickformat=yfmt)
    fig.update_xaxes(showgrid=False, linecolor=GRID)
    return fig


def deadline_frame(t: pd.DataFrame) -> pd.DataFrame:
    """IEEPA duty by deadline month and route, for entries with an open deadline. Every month between the first
    and last deadline is present, so an empty month shows as a gap instead of being skipped."""
    d = t[t.days_remaining.notna() & (t.days_remaining >= 0)].copy()
    d["month"] = pd.to_datetime(d.deadline_date).dt.to_period("M")
    p = d.pivot_table(index="month", columns="route", values="ieepa_duty", aggfunc="sum").fillna(0)
    if len(p):
        p = p.reindex(pd.period_range(p.index.min(), p.index.max(), freq="M"), fill_value=0)
    return p[[r for r in ROUTE_ORDER if r in p.columns]]


def chart_deadlines(t: pd.DataFrame, title: str | None = None, height: int = 300) -> go.Figure:
    p = deadline_frame(t)
    x = [m.strftime("%b %Y") for m in p.index]
    fig = go.Figure()
    for r in p.columns:
        fig.add_bar(x=x, y=p[r], name=r, customdata=[usd(v) for v in p[r]],
                    marker={"color": ROUTE_COLORS[r], "line": {"color": SURFACE, "width": 2}},
                    hovertemplate="%{x}<br>" + r + ": %{customdata}<extra></extra>")
    fig.update_layout(barmode="stack")
    return style(fig, title, height)


# ---------- the one rule every chart on a page follows (DECISIONS.md D106) ----------
MAX_SERIES = 4          # more series than this is a table, not a chart
DENSE = 8               # more columns than this, and the value labels stand upright on a narrow screen
WRAP = 22               # characters per line of a category name beside a horizontal bar


def total_labels(fig: go.Figure, cats: list, totals, fmt=usd, horizontal: bool = False) -> go.Figure:
    """One value label per bar of a stacked chart: a bar of no length on top of the stack that carries the total
    as its text. A bar, not a text trace, so the label can stand upright on a narrow screen."""
    text = [fmt(v) if v else "" for v in totals]
    zeros = [0] * len(cats)
    fig.add_bar(**({"y": cats, "x": zeros, "orientation": "h"} if horizontal else {"x": cats, "y": zeros}),
                text=text, textposition="outside", cliponaxis=False, constraintext="none", showlegend=False,
                hoverinfo="skip", marker={"color": "rgba(0,0,0,0)"}, name="total")
    return fig


def standard(fig: go.Figure, horizontal: bool = False, diverging: bool = False) -> go.Figure:
    """The finishing step of every chart on a page. It fails the build when a chart breaks the rule:

    - the card heading states the finding, so the chart carries no title of its own
    - at most MAX_SERIES series
    - every bar is labeled with its value, on the bar or as a total on a stack
    - the value axis starts at zero (a diverging chart straddles it)
    - no empty category at either end
    and it marks dense column charts so their labels stand upright on a narrow screen."""
    bars = [t for t in fig.data if t.type == "bar"]
    assert bars, "a page chart is drawn with bars"
    assert not (fig.layout.title and fig.layout.title.text), "the card heading is the title"
    series = [t for t in bars if t.showlegend is not False]
    assert len(series) <= MAX_SERIES, f"{len(series)} series: make it a table"
    value = (lambda t: t.x) if horizontal else (lambda t: t.y)
    cats = list(bars[0].y if horizontal else bars[0].x)
    totals = [sum(abs(float(value(t)[i])) for t in bars) for i in range(len(cats))]
    assert totals and totals[0] > 0 and totals[-1] > 0, "an empty category at the end of the axis"
    label_bars = [t for t in bars if t.showlegend is False and t.text is not None and not any(value(t))]
    per_bar = all(t.text is not None and [bool(x) for x in t.text] == [bool(v) for v in value(t)] for t in series)
    assert per_bar or label_bars or (len(bars) == 1 and bars[0].text is not None and all(bars[0].text)), \
        "every bar needs its value"
    axis = fig.layout.xaxis if horizontal else fig.layout.yaxis
    if axis.range is None:
        axis.rangemode = "tozero"
    else:
        lo, hi = axis.range
        assert lo <= 0 <= hi and (diverging or lo == 0), "the value axis starts at zero"
    if horizontal:
        # long category names wrap, and the label at the end of the longest bar gets room, so the bars keep
        # their width on a narrow screen
        for t in bars:
            t.y = ["<br>".join(textwrap.wrap(str(c), WRAP)) if "<br>" not in str(c) else str(c) for c in t.y]
        fig.update_layout(margin={"r": max(int(fig.layout.margin.r or 0), 60)})
    meta = dict(fig.layout.meta or {})
    meta["standard"] = True
    if not horizontal and len(cats) > DENSE:
        meta["narrow_text"] = True
    fig.update_layout(meta=meta)
    return fig
