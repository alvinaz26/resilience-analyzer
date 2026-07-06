"""
resilience.py — the Resilience Score.

The score is intentionally NOT machine learning. It's a transparent,
weighted checklist of five things a financially durable company tends
to have. Each component is scored 0–100, then combined with fixed
weights that sum to 1.0.

Components and weights:
  35%  Drawdown recovery   — how far the stock fell in its worst crash
                             of the last 10 years, and whether it climbed back
  20%  Revenue consistency — how steadily revenue grew year over year
  15%  Profitability       — current profit margin vs. healthy benchmarks
  15%  Balance sheet       — debt-to-equity (less debt = more staying power)
  15%  Cash generation     — is operating cash flow positive and meaningful

The methodology page in the app explains this to users in plain English.
"""

import numpy as np

WEIGHTS = {
    "drawdown_recovery": 0.35,
    "revenue_consistency": 0.20,
    "profitability": 0.15,
    "balance_sheet": 0.15,
    "cash_generation": 0.15,
}

# Sector-relative benchmarks. A 10% margin is thin for software but
# healthy for a grocer; utilities normally carry debt that would sink a
# tech company. Profitability and balance-sheet scores are measured
# against the company's own sector, not one universal bar.
#   margin — a net margin at this level scores 75 (beat it to score higher)
#   debt   — a debt/equity %% at this level scores 50 (0 debt = 100, 2x = 0)
SECTOR_BENCHMARKS = {
    "Technology":             {"margin": 0.20, "debt": 80},
    "Communication Services": {"margin": 0.15, "debt": 100},
    "Consumer Defensive":     {"margin": 0.10, "debt": 120},
    "Consumer Cyclical":      {"margin": 0.08, "debt": 120},
    "Healthcare":             {"margin": 0.12, "debt": 90},
    "Financial Services":     {"margin": 0.20, "debt": 250},
    "Industrials":            {"margin": 0.10, "debt": 120},
    "Energy":                 {"margin": 0.10, "debt": 90},
    "Utilities":              {"margin": 0.10, "debt": 180},
    "Basic Materials":        {"margin": 0.10, "debt": 90},
    "Real Estate":            {"margin": 0.15, "debt": 200},
}
DEFAULT_BENCHMARK = {"margin": 0.15, "debt": 130}


def _clamp(value, low=0, high=100):
    return max(low, min(high, value))


def worst_drawdown(history):
    """Deepest peak-to-trough fall over the whole period, e.g. -0.61.
    Used for the leaderboard's Worst DD column. None if too little data."""
    closes = history["Close"].dropna()
    if len(closes) < 52:
        return None
    running_peak = closes.cummax()
    return float(((closes - running_peak) / running_peak).min())


def score_drawdown_recovery(history):
    """Worst peak-to-trough fall over the period, plus recovery.

    A company that fell 20% max scores much higher than one that fell
    80%. If the stock has recovered back near its old peak, it earns
    back up to 30 bonus points — resilience is about the bounce-back,
    not never falling."""
    closes = history["Close"].dropna()
    if len(closes) < 52:  # need at least ~1 year of weekly data
        return None, "Not enough price history."

    running_peak = closes.cummax()
    drawdowns = (closes - running_peak) / running_peak
    worst_drawdown = float(drawdowns.min())          # e.g. -0.55 = fell 55%

    # Base score: 0% fall → 100, 80%+ fall → 0
    base = _clamp((1 + worst_drawdown / 0.8) * 100)

    # Recovery bonus: how close is today's price to the all-time peak?
    recovery = float(closes.iloc[-1] / running_peak.iloc[-1])   # 1.0 = fully recovered
    bonus = _clamp(recovery * 30, 0, 30)

    detail = (f"Worst drawdown: {worst_drawdown:.0%}. "
              f"Currently at {recovery:.0%} of its 10-year peak.")
    return _clamp(base * 0.7 + bonus), detail


def score_revenue_consistency(revenue_trend):
    """Percentage of year-over-year revenue changes that were positive,
    softened by how volatile the changes were."""
    if len(revenue_trend) < 3:
        return None, "Not enough revenue history."

    revenues = [r["revenue"] for r in revenue_trend]
    changes = np.diff(revenues) / np.array(revenues[:-1])

    growth_years = float((changes > 0).mean())        # fraction of up years
    volatility = float(np.std(changes))               # choppiness of growth

    base = growth_years * 100
    penalty = _clamp(volatility * 100, 0, 30)         # cap the volatility penalty

    detail = (f"Revenue grew in {int(growth_years * len(changes))} of "
              f"{len(changes)} recent years.")
    return _clamp(base - penalty), detail


def score_profitability(profit_margin, sector):
    """Profit margin measured against the company's SECTOR norm.
    Hitting the sector benchmark scores 75; beating it by a third
    scores 100. Negative margins score 0."""
    if profit_margin is None:
        return None, "Profit margin unavailable."
    bench = SECTOR_BENCHMARKS.get(sector, DEFAULT_BENCHMARK)["margin"]
    score = _clamp(profit_margin / (bench * 4 / 3) * 100)
    detail = (f"Net margin {profit_margin:.1%} vs. ~{bench:.0%} typical for "
              f"{sector or 'its sector'}.")
    return score, detail


def score_balance_sheet(debt_to_equity, sector):
    """Debt-to-equity measured against the SECTOR norm. Zero debt
    scores 100, debt at the sector norm scores 50, twice the norm
    scores 0. yfinance reports the ratio as a percent (150 = 1.5x)."""
    if debt_to_equity is None:
        return None, "Debt-to-equity unavailable."
    norm = SECTOR_BENCHMARKS.get(sector, DEFAULT_BENCHMARK)["debt"]
    score = _clamp(100 - (debt_to_equity / (2 * norm) * 100))
    detail = (f"Debt is {debt_to_equity:.0f}% of equity vs. ~{norm}% typical for "
              f"{sector or 'its sector'}.")
    return score, detail


def score_cash_generation(operating_cf, market_cap):
    """Positive operating cash flow earns 60 points; the other 40 scale
    with cash flow yield (cash flow relative to company size)."""
    if operating_cf is None:
        return None, "Cash flow data unavailable."
    if operating_cf <= 0:
        return 0, "Operating cash flow is negative."

    base = 60
    bonus = 0
    if market_cap:
        cf_yield = operating_cf / market_cap        # e.g. 0.05 = 5% yield
        bonus = _clamp(cf_yield / 0.08 * 40, 0, 40)  # 8%+ yield = full bonus
    return _clamp(base + bonus), f"Operating cash flow: ${operating_cf/1e9:.1f}B."


def calculate_resilience(company):
    """Run all five components and combine them.

    Components with missing data are skipped and the remaining weights
    are re-normalized, so a company isn't punished for yfinance gaps —
    the breakdown shows exactly what was and wasn't measured."""
    raw = {
        "drawdown_recovery": score_drawdown_recovery(company["history"]),
        "revenue_consistency": score_revenue_consistency(company["revenue_trend"]),
        "profitability": score_profitability(company["profit_margin"], company["sector"]),
        "balance_sheet": score_balance_sheet(company["debt_to_equity"], company["sector"]),
        "cash_generation": score_cash_generation(
            company["operating_cash_flow"], company["market_cap"]),
    }

    breakdown = []
    total, weight_used = 0.0, 0.0
    for key, (score, detail) in raw.items():
        entry = {
            "name": key.replace("_", " ").title(),
            "weight": WEIGHTS[key],
            "score": round(score) if score is not None else None,
            "detail": detail,
        }
        breakdown.append(entry)
        if score is not None:
            total += score * WEIGHTS[key]
            weight_used += WEIGHTS[key]

    final = round(total / weight_used) if weight_used > 0 else None

    # A one-word label for the UI badge
    if final is None:
        label = "Unknown"
    elif final >= 75:
        label = "Highly Resilient"
    elif final >= 55:
        label = "Resilient"
    elif final >= 35:
        label = "Moderate"
    else:
        label = "Fragile"

    return {"score": final, "label": label, "breakdown": breakdown}
