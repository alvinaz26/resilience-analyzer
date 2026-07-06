"""
finance.py — pulls real financial data for a company using yfinance.

Everything the rest of the app knows about a company comes from
get_company_data(), which returns one big dictionary. If a piece of
data isn't available for a company (common for smaller ones), the
value is None and the templates handle it gracefully.
"""

import pandas as pd
import yfinance as yf


def _safe(series_or_df, *keys):
    """Pull a value out of a yfinance DataFrame without crashing if the
    row is missing. Financial statements differ company to company, so
    we try several row names and return None if none exist."""
    for key in keys:
        try:
            if key in series_or_df.index:
                return series_or_df.loc[key]
        except Exception:
            pass
    return None


def get_company_data(ticker_symbol):
    """Fetch price history, financial statements, and key metrics for
    one company. Returns None if the ticker doesn't exist."""
    ticker = yf.Ticker(ticker_symbol)
    info = ticker.info or {}

    # yfinance returns an almost-empty dict for bad tickers.
    if not info.get("longName") and not info.get("shortName"):
        return None

    # ── Price history (10 years, weekly candles keep charts fast) ──
    history = ticker.history(period="10y", interval="1wk")
    if history.empty:
        return None

    # ── Financial statements (annual, most recent 4 years) ──
    income = ticker.income_stmt if ticker.income_stmt is not None else pd.DataFrame()
    balance = ticker.balance_sheet if ticker.balance_sheet is not None else pd.DataFrame()
    cashflow = ticker.cashflow if ticker.cashflow is not None else pd.DataFrame()

    # Revenue trend: one number per year, oldest first
    revenue_trend = []
    if not income.empty:
        revenue_row = _safe(income, "Total Revenue", "Operating Revenue")
        if revenue_row is not None:
            for date, value in sorted(revenue_row.items()):
                if pd.notna(value):
                    revenue_trend.append({"year": date.year, "revenue": float(value)})

    # Net income trend (used for margin stability in the score)
    net_income_trend = []
    if not income.empty:
        ni_row = _safe(income, "Net Income", "Net Income Common Stockholders")
        if ni_row is not None:
            for date, value in sorted(ni_row.items()):
                if pd.notna(value):
                    net_income_trend.append({"year": date.year, "net_income": float(value)})

    # Balance sheet highlights (most recent year)
    total_debt = cash_on_hand = total_equity = None
    if not balance.empty:
        latest = balance.iloc[:, 0]  # first column = most recent year
        debt = _safe(latest, "Total Debt", "Long Term Debt")
        cash = _safe(latest, "Cash And Cash Equivalents",
                     "Cash Cash Equivalents And Short Term Investments")
        equity = _safe(latest, "Stockholders Equity", "Total Equity Gross Minority Interest")
        total_debt = float(debt) if debt is not None and pd.notna(debt) else None
        cash_on_hand = float(cash) if cash is not None and pd.notna(cash) else None
        total_equity = float(equity) if equity is not None and pd.notna(equity) else None

    # Cash flow highlights (most recent year)
    operating_cf = free_cf = None
    if not cashflow.empty:
        latest_cf = cashflow.iloc[:, 0]
        ocf = _safe(latest_cf, "Operating Cash Flow", "Cash Flow From Continuing Operating Activities")
        fcf = _safe(latest_cf, "Free Cash Flow")
        operating_cf = float(ocf) if ocf is not None and pd.notna(ocf) else None
        free_cf = float(fcf) if fcf is not None and pd.notna(fcf) else None

    return {
        "ticker": ticker_symbol.upper(),
        "name": info.get("longName") or info.get("shortName"),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "summary": info.get("longBusinessSummary"),
        "market_cap": info.get("marketCap"),
        "profit_margin": info.get("profitMargins"),        # e.g. 0.25 = 25%
        "operating_margin": info.get("operatingMargins"),
        "return_on_equity": info.get("returnOnEquity"),
        "debt_to_equity": info.get("debtToEquity"),         # yfinance gives this as a percent
        "current_ratio": info.get("currentRatio"),
        "history": history,                                 # DataFrame, used for charts + score
        "revenue_trend": revenue_trend,
        "net_income_trend": net_income_trend,
        "total_debt": total_debt,
        "cash_on_hand": cash_on_hand,
        "total_equity": total_equity,
        "operating_cash_flow": operating_cf,
        "free_cash_flow": free_cf,
    }


def get_company_news(ticker_symbol, limit=8):
    """Fetch recent news headlines from yfinance (free, no API key).
    Returns a list of {title, publisher, link, date} dicts."""
    try:
        raw = yf.Ticker(ticker_symbol).news or []
    except Exception:
        raw = []

    articles = []
    for item in raw[:limit]:
        # yfinance changed its news format in 2024+: fields live under "content"
        content = item.get("content", item)
        title = content.get("title")
        if not title:
            continue
        provider = content.get("provider") or {}
        click = content.get("clickThroughUrl") or content.get("canonicalUrl") or {}
        articles.append({
            "title": title,
            "publisher": provider.get("displayName", item.get("publisher", "")),
            "link": click.get("url", item.get("link", "")),
            "date": (content.get("pubDate") or "")[:10],
        })
    return articles
