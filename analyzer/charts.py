"""
charts.py — builds Plotly figures as JSON strings.

Dark terminal theme to match the UI. The templates embed these with
Plotly.js (loaded from a CDN), so charts are interactive: hover, zoom, pan.
"""

import json

import plotly.graph_objects as go
import plotly.utils

# Terminal palette — keep in sync with static/style.css :root
BG = "rgba(0,0,0,0)"
GRID = "#2a2e39"
TEXT = "#d1d4dc"
MUTED = "#787b86"
BLUE = "#2962ff"
GREEN = "#26a69a"
RED = "#ef5350"
AMBER = "#ff9800"
PURPLE = "#ab47bc"

PALETTE = [BLUE, AMBER, GREEN, RED, PURPLE]

LAYOUT = dict(
    paper_bgcolor=BG,
    plot_bgcolor=BG,
    margin=dict(l=48, r=16, t=42, b=36),
    font=dict(family="'Trebuchet MS', 'Segoe UI', sans-serif", size=12, color=TEXT),
    title_font=dict(size=14, color=TEXT),
    hovermode="x unified",
    xaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID),
    yaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID),
    legend=dict(bgcolor="rgba(0,0,0,0)"),
    hoverlabel=dict(bgcolor="#1e222d", bordercolor=GRID, font_color=TEXT),
)


def _to_json(fig):
    return json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)


# Major market-wide downturns, shaded on price/drawdown charts so the
# user can see how THIS company handled each one.
EVENTS = [
    ("2018-10-01", "2018-12-24", "2018 rate-hike selloff"),
    ("2020-02-19", "2020-03-23", "COVID crash"),
    ("2022-01-03", "2022-10-12", "2022 rate hikes"),
]


def _add_events(fig, history_index):
    """Shade known downturn windows that overlap this company's data."""
    first = history_index.min()
    for start, end, label in EVENTS:
        if str(first.date()) <= end:  # skip events before the data begins
            fig.add_vrect(
                x0=start, x1=end,
                fillcolor="rgba(255, 255, 255, 0.04)",
                line_width=0,
                annotation_text=label,
                annotation_position="top left",
                annotation_font=dict(size=10, color=MUTED),
            )


def _range_buttons():
    """TradingView-style time-range selector for the x-axis."""
    return dict(
        buttons=[
            dict(count=1, label="1Y", step="year", stepmode="backward"),
            dict(count=3, label="3Y", step="year", stepmode="backward"),
            dict(count=5, label="5Y", step="year", stepmode="backward"),
            dict(step="all", label="All"),
        ],
        bgcolor="#1e222d",
        activecolor="#2962ff",
        bordercolor="#2a2e39",
        borderwidth=1,
        font=dict(color=TEXT, size=11),
        x=0, y=1.12,
    )


def price_chart(company):
    """10-year price line with the running peak shown faintly, so
    drawdowns and recoveries are visually obvious."""
    closes = company["history"]["Close"].dropna()
    peaks = closes.cummax()

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=peaks.index, y=peaks.values, name="Prior peak",
        line=dict(color=MUTED, dash="dot", width=1)))
    fig.add_trace(go.Scatter(
        x=closes.index, y=closes.values, name="Price",
        line=dict(color=BLUE, width=1.8),
        fill="tozeroy", fillcolor="rgba(41, 98, 255, 0.06)"))

    layout = {**LAYOUT, "xaxis": {**LAYOUT["xaxis"], "rangeselector": _range_buttons()}}
    fig.update_layout(title="Price — 10Y", yaxis_title="USD", **layout)
    _add_events(fig, closes.index)
    return _to_json(fig)


def drawdown_chart(company):
    """How far below its running peak the stock traded at every point —
    the crash-and-recovery picture behind the resilience score."""
    closes = company["history"]["Close"].dropna()
    if len(closes) < 52:
        return None
    peaks = closes.cummax()
    drawdown = (closes - peaks) / peaks * 100  # percent below peak

    fig = go.Figure(go.Scatter(
        x=drawdown.index, y=drawdown.values, name="Drawdown",
        line=dict(color=RED, width=1.5),
        fill="tozeroy", fillcolor="rgba(239, 83, 80, 0.12)"))

    layout = {**LAYOUT, "xaxis": {**LAYOUT["xaxis"], "rangeselector": _range_buttons()}}
    fig.update_layout(title="Drawdown from peak — 10Y", yaxis_title="%", **layout)
    _add_events(fig, drawdown.index)
    return _to_json(fig)


def revenue_chart(company):
    """Annual revenue bars. None when there's no data."""
    trend = company["revenue_trend"]
    if not trend:
        return None
    fig = go.Figure(go.Bar(
        x=[str(r["year"]) for r in trend],
        y=[r["revenue"] for r in trend],
        marker_color=BLUE, marker_line_width=0))
    fig.update_layout(title="Annual revenue", yaxis_title="USD", **LAYOUT)
    return _to_json(fig)


def net_income_chart(company):
    """Annual net income bars — green profit years, red loss years."""
    trend = company["net_income_trend"]
    if not trend:
        return None
    values = [r["net_income"] for r in trend]
    fig = go.Figure(go.Bar(
        x=[str(r["year"]) for r in trend],
        y=values,
        marker_color=[GREEN if v >= 0 else RED for v in values],
        marker_line_width=0))
    fig.update_layout(title="Annual net income", yaxis_title="USD", **LAYOUT)
    return _to_json(fig)


def comparison_chart(companies):
    """Normalized price performance for 2-3 companies. Every stock
    starts at 100 so different price levels compare fairly."""
    fig = go.Figure()
    for idx, company in enumerate(companies):
        closes = company["history"]["Close"].dropna()
        normalized = closes / closes.iloc[0] * 100
        fig.add_trace(go.Scatter(
            x=normalized.index, y=normalized.values,
            name=company["ticker"],
            line=dict(color=PALETTE[idx % len(PALETTE)], width=1.8)))
    fig.update_layout(title="Relative performance (start = 100)",
                      yaxis_title="Indexed", **LAYOUT)
    return _to_json(fig)


def score_comparison_chart(companies, results):
    """Grouped bars: each resilience component side by side per company."""
    fig = go.Figure()
    component_names = [c["name"] for c in results[0]["breakdown"]]
    for idx, (company, result) in enumerate(zip(companies, results)):
        fig.add_trace(go.Bar(
            name=company["ticker"],
            x=component_names,
            y=[c["score"] if c["score"] is not None else 0 for c in result["breakdown"]],
            marker_color=PALETTE[idx % len(PALETTE)], marker_line_width=0))
    fig.update_layout(title="Resilience components", yaxis_title="Score (0-100)",
                      barmode="group", **LAYOUT)
    return _to_json(fig)
