"""
crisis.py — per-crisis report cards.

For each major market downturn, measure how THIS company handled it:
  fell    — drop from its pre-crisis peak to its crisis trough
  months  — how long from the crisis start until the stock reclaimed
            that pre-crisis peak (None = still hasn't)
  rating  — plain-English verdict based on depth + recovery speed

This is the metric mainstream finance sites don't show: not "what's
the price," but "how fast does this company get back up."
"""

import pandas as pd

# (name, crisis start, crisis trough window end)
CRISES = [
    ("2018 rate-hike selloff", "2018-10-01", "2018-12-24"),
    ("COVID crash", "2020-02-19", "2020-03-23"),
    ("2022 rate hikes", "2022-01-03", "2022-10-12"),
]


def _rating(fell, months):
    """Verdict bands. A shallow fall is its own kind of win; otherwise
    judge by how quickly the pre-crisis peak was reclaimed."""
    if fell > -0.15:
        return "Barely dented", "good"
    if months is None:
        return "Not yet recovered", "bad"
    if months <= 12:
        return "Fast recovery", "good"
    if months <= 24:
        return "Solid recovery", "ok"
    if months <= 48:
        return "Slow recovery", "warn"
    return "Very slow recovery", "bad"


def crisis_reports(history):
    """Build a report card for every crisis this company's data covers."""
    closes = history["Close"].dropna()
    if closes.empty:
        return []
    tz = closes.index.tz

    reports = []
    for name, start, end in CRISES:
        start_ts = pd.Timestamp(start, tz=tz)

        # Pre-crisis peak: highest close in the 12 months before the crisis.
        window_start = start_ts - pd.DateOffset(years=1)
        pre = closes.loc[window_start:start_ts]
        if len(pre) < 8:          # company wasn't public long enough
            continue
        peak = float(pre.max())

        # Trough during the crisis window
        during = closes.loc[start:end]
        if during.empty:
            continue
        trough = float(during.min())
        trough_date = during.idxmin()
        fell = (trough - peak) / peak

        # Recovery: first close at/above the pre-crisis peak after the trough
        after = closes.loc[trough_date:]
        recovered = after[after >= peak]
        months = None
        if len(recovered) > 0:
            months = round((recovered.index[0] - start_ts).days / 30.44, 1)

        label, tone = _rating(fell, months)
        reports.append({
            "name": name,
            "fell": fell,                       # e.g. -0.61
            "trough_date": str(trough_date.date()),
            "months": months,                   # None = never reclaimed peak
            "label": label,
            "tone": tone,                       # good / ok / warn / bad → CSS
        })
    return reports
