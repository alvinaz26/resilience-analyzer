# 📊 Corporate Resilience Analyzer

A Flask web app that analyzes **what makes companies financially resilient** — not
predicting stock prices, but measuring how well companies survive downturns and
bounce back, using 10 years of real market and financial-statement data.

Search any public company by ticker and get:

- A transparent, rules-based **Resilience Score (0–100)** with a full breakdown
- Interactive Plotly charts: 10-year price with drawdown context, annual revenue
- Profitability, balance-sheet, and cash-flow highlights
- Recent company news
- Optional **AI analysis** (news summary, opportunities, risks, SWOT) via the Claude API
- A **comparison page** to line up 2–3 competitors side by side

![Made with Flask, yfinance, Plotly](https://img.shields.io/badge/stack-Flask%20·%20yfinance%20·%20Plotly-blue)

---

## Why "resilience" instead of prediction?

Predicting prices is guesswork. Measuring resilience is analysis. This app asks
questions an analyst would ask:

- How far did the stock fall in its worst crash of the decade — and did it recover?
- Does revenue grow steadily, or boom and bust?
- Are margins healthy enough to absorb a bad year?
- Is the balance sheet carrying dangerous debt?
- Does the business actually generate cash?

Each question becomes a scored component with a fixed weight. The
[methodology page](/methodology) in the app explains every formula in plain English.

| Component | Weight | What it measures |
|---|---|---|
| Drawdown recovery | 35% | Worst 10-year crash + bounce-back |
| Revenue consistency | 20% | Share of years with revenue growth |
| Profitability | 15% | Net margin vs. benchmarks |
| Balance sheet | 15% | Debt-to-equity |
| Cash generation | 15% | Operating cash flow strength |

No machine learning. No black box. If a data point is unavailable, the component
is skipped and weights re-normalize — companies aren't punished for data gaps.

---

## Quick start

```bash
# 1. Clone and enter the project
git clone <your-repo-url>
cd resilience-analyzer

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run it
python app.py
```

Open **http://127.0.0.1:5000** and search a ticker (try `KO`, `DAL`, or `NKE`).

### Enabling AI analysis (optional, ~2 minutes)

1. Get an API key at [console.anthropic.com](https://console.anthropic.com) — new accounts include $5 free credit
2. Copy `.env.example` to `.env`
3. Paste your key: `ANTHROPIC_API_KEY=sk-ant-...`
4. Restart the app — the AI section appears on every company page

The app is fully functional without a key; the AI card simply shows setup instructions.

---

## Project structure

```
resilience-analyzer/
├── app.py                  # Flask routes and template filters
├── analyzer/
│   ├── finance.py          # yfinance data fetching (prices, statements, news)
│   ├── resilience.py       # the five-component Resilience Score
│   ├── charts.py           # Plotly figure builders
│   ├── ai.py               # optional Claude-powered SWOT/risk analysis
│   └── db.py               # SQLite: search history + saved companies
├── templates/              # Jinja2 HTML (base, home, company, compare, methodology)
├── static/style.css        # single hand-written stylesheet, mobile-friendly
├── requirements.txt
└── .env.example            # template for the optional API key
```

## Tech stack

- **Flask** — routing and server-side templates (no frontend framework)
- **yfinance** — free market data, financial statements, and news
- **pandas / numpy** — drawdown and consistency math
- **Plotly** — interactive charts rendered client-side
- **SQLite** — zero-setup persistence for history and saved companies
- **Anthropic Claude** *(optional)* — structured business analysis

## Honest limitations

- yfinance exposes ~4 years of financial statements, so revenue consistency sees a short window
- Benchmarks are industry-blind (utilities naturally carry more debt than software)
- Price history reflects market sentiment, not only fundamentals
- **Educational tool — not investment advice**

## Suggested commit history

If you're rebuilding this step by step, these commits tell a clean story:

1. `Scaffold Flask app with home page and search`
2. `Add yfinance data layer with defensive statement parsing`
3. `Implement five-component Resilience Score with transparent weights`
4. `Add interactive Plotly price and revenue charts`
5. `Add company comparison page with normalized performance chart`
6. `Add SQLite search history and saved companies`
7. `Integrate optional Claude AI analysis (SWOT, risks, opportunities)`
8. `Write methodology page and polish responsive styling`
