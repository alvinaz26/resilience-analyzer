"""
build_leaderboard.py — one-time batch job that scores ~70 large caps
and caches the results, powering the /leaderboard page.

Run it once (takes a few minutes — it's polite to Yahoo's servers),
and re-run whenever you want fresh scores:

    python build_leaderboard.py
"""

import time

from analyzer import db
from analyzer.finance import get_company_data
from analyzer.resilience import calculate_resilience, worst_drawdown

# ~70 well-known US large caps across every sector
UNIVERSE = [
    # Technology
    "AAPL", "MSFT", "NVDA", "GOOGL", "META", "AVGO", "ORCL", "CRM",
    "ADBE", "AMD", "INTC", "IBM", "CSCO", "QCOM", "TXN",
    # Consumer Defensive
    "WMT", "PG", "KO", "PEP", "COST", "CL", "KMB", "GIS",
    # Consumer Cyclical
    "AMZN", "TSLA", "HD", "MCD", "NKE", "SBUX", "LOW", "TJX",
    # Financial Services
    "JPM", "BAC", "WFC", "GS", "MS", "V", "MA", "AXP", "BLK",
    # Healthcare
    "JNJ", "UNH", "PFE", "MRK", "ABBV", "LLY", "TMO", "ABT",
    # Industrials
    "CAT", "BA", "HON", "UPS", "GE", "DE", "LMT", "RTX",
    # Energy
    "XOM", "CVX", "COP", "SLB",
    # Utilities
    "NEE", "DUK", "SO", "D",
    # Communication Services
    "DIS", "NFLX", "CMCSA", "T", "VZ",
    # Basic Materials
    "LIN", "SHW", "FCX",
    # Real Estate
    "PLD", "AMT", "O",
]

if __name__ == "__main__":
    db.init_db()
    done, failed = 0, []

    for i, ticker in enumerate(UNIVERSE, 1):
        print(f"[{i}/{len(UNIVERSE)}] {ticker}...", end=" ", flush=True)
        try:
            data = get_company_data(ticker)
            if data is None:
                raise ValueError("no data")
            result = calculate_resilience(data)
            db.upsert_leaderboard(
                ticker, data["name"], data["sector"], result,
                market_cap=data["market_cap"],
                worst_dd=worst_drawdown(data["history"]))
            print(f"{result['score']} ({result['label']})")
            done += 1
        except Exception as e:
            print(f"FAILED ({e})")
            failed.append(ticker)
        time.sleep(0.6)   # be polite to Yahoo

    print(f"\nDone: {done} scored, {len(failed)} failed.")
    if failed:
        print("Failed tickers:", ", ".join(failed))
