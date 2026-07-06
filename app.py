"""
Corporate Resilience Analyzer — Flask entry point.

Routes:
  /                     home: search box, recent searches, saved companies
  /company/<ticker>     full analysis page for one company
  /compare              side-by-side comparison of 2-3 tickers
  /methodology          plain-English explanation of the Resilience Score
  /save/<ticker>        (POST) star/unstar a company

Run locally:
  pip install -r requirements.txt
  python app.py
"""

from dotenv import load_dotenv
load_dotenv()  # pulls ANTHROPIC_API_KEY from .env, if present

from flask import Flask, render_template, request, redirect, url_for, flash

from analyzer import db
from analyzer.finance import get_company_data, get_company_news
from analyzer.resilience import calculate_resilience, worst_drawdown, WEIGHTS
from analyzer.crisis import crisis_reports
from analyzer.ai import ai_available, generate_analysis
from analyzer import charts

app = Flask(__name__)
app.secret_key = "resilience-analyzer-dev"  # only used for flash messages

db.init_db()


# ── Template helpers ────────────────────────────────────────────────────────

@app.template_filter("money")
def money(value):
    """Format big dollar amounts: 2530000000 -> $2.5B"""
    if value is None:
        return "—"
    for threshold, suffix in [(1e12, "T"), (1e9, "B"), (1e6, "M")]:
        if abs(value) >= threshold:
            return f"${value / threshold:.1f}{suffix}"
    return f"${value:,.0f}"


@app.template_filter("percent")
def percent(value):
    """Format a 0-1 ratio as a percentage: 0.253 -> 25.3%"""
    if value is None:
        return "—"
    return f"{value:.1%}"


# ── Routes ──────────────────────────────────────────────────────────────────

@app.route("/")
def home():
    return render_template(
        "index.html",
        recent=db.recent_searches(),
        saved=db.saved_companies(),
    )


@app.route("/search")
def search():
    """Redirects the search box to the company page."""
    ticker = request.args.get("ticker", "").strip().upper()
    if not ticker:
        return redirect(url_for("home"))
    return redirect(url_for("company", ticker=ticker))


@app.route("/company/<ticker>")
def company(ticker):
    data = get_company_data(ticker)
    if data is None:
        flash(f'No data found for "{ticker}". Check the ticker symbol and try again.')
        return redirect(url_for("home"))

    db.log_search(data["ticker"], data["name"])

    result = calculate_resilience(data)

    # Every viewed company joins the leaderboard, so the board grows
    # organically beyond the initial batch-scored universe.
    if result["score"] is not None:
        db.upsert_leaderboard(
            data["ticker"], data["name"], data["sector"], result,
            market_cap=data["market_cap"], worst_dd=worst_drawdown(data["history"]))
    articles = get_company_news(ticker)
    ai_analysis = generate_analysis(data, articles)  # None if no API key

    return render_template(
        "company.html",
        c=data,
        result=result,
        crises=crisis_reports(data["history"]),
        articles=articles,
        ai_analysis=ai_analysis,
        ai_on=ai_available(),
        saved=db.is_saved(data["ticker"]),
        price_chart=charts.price_chart(data),
        drawdown_chart=charts.drawdown_chart(data),
        revenue_chart=charts.revenue_chart(data),
        net_income_chart=charts.net_income_chart(data),
    )


@app.route("/save/<ticker>", methods=["POST"])
def save(ticker):
    """Toggle a company in the saved list."""
    if db.is_saved(ticker):
        db.unsave_company(ticker)
    else:
        name = request.form.get("name", ticker)
        score = request.form.get("score") or None
        db.save_company(ticker, name, score)
    return redirect(url_for("company", ticker=ticker))


@app.route("/compare")
def compare():
    """Compare 2-3 tickers, e.g. /compare?tickers=KO,PEP"""
    raw = request.args.get("tickers", "")
    symbols = [t.strip().upper() for t in raw.split(",") if t.strip()][:3]

    if len(symbols) < 2:
        # No tickers yet — show the input form
        return render_template("compare.html", companies=None)

    companies, results, failed = [], [], []
    for symbol in symbols:
        data = get_company_data(symbol)
        if data is None:
            failed.append(symbol)
            continue
        companies.append(data)
        results.append(calculate_resilience(data))

    if failed:
        flash(f"Couldn't find: {', '.join(failed)}")
    if len(companies) < 2:
        return render_template("compare.html", companies=None)

    return render_template(
        "compare.html",
        companies=companies,
        results=results,
        pairs=list(zip(companies, results)),
        perf_chart=charts.comparison_chart(companies),
        score_chart=charts.score_comparison_chart(companies, results),
    )


@app.route("/leaderboard")
def leaderboard():
    """Ranked resilience scores for the cached large-cap universe."""
    sector = request.args.get("sector") or None
    rows = db.get_leaderboard(sector)
    return render_template(
        "leaderboard.html",
        rows=rows,
        sectors=db.leaderboard_sectors(),
        active_sector=sector,
    )


@app.route("/methodology")
def methodology():
    return render_template("methodology.html", weights=WEIGHTS)


if __name__ == "__main__":
    app.run(debug=True)
