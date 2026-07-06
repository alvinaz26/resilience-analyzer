"""
db.py — tiny SQLite layer for search history and saved companies.

Two tables:
  searches — every ticker the user looks up (for the "recent" list)
  saved    — companies the user starred, with the score at save time
"""

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resilience.db")


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = _connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS searches (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker     TEXT NOT NULL,
            name       TEXT,
            searched_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS saved (
            ticker   TEXT PRIMARY KEY,
            name     TEXT,
            score    INTEGER,
            saved_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS leaderboard (
            ticker      TEXT PRIMARY KEY,
            name        TEXT,
            sector      TEXT,
            score       INTEGER,
            label       TEXT,
            drawdown    INTEGER,
            revenue     INTEGER,
            profit      INTEGER,
            balance     INTEGER,
            cash        INTEGER,
            market_cap  REAL,
            worst_dd    REAL,
            updated_at  TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Migrations for databases created before these columns existed
    for stmt in ["ALTER TABLE leaderboard ADD COLUMN market_cap REAL",
                 "ALTER TABLE leaderboard ADD COLUMN worst_dd REAL"]:
        try:
            conn.execute(stmt)
        except Exception:
            pass
    conn.commit()
    conn.close()


def log_search(ticker, name):
    conn = _connect()
    conn.execute("INSERT INTO searches (ticker, name) VALUES (?, ?)", (ticker, name))
    conn.commit()
    conn.close()


def recent_searches(limit=8):
    """Most recent unique tickers, newest first."""
    conn = _connect()
    rows = conn.execute("""
        SELECT ticker, name, MAX(searched_at) AS last
        FROM searches GROUP BY ticker
        ORDER BY last DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_company(ticker, name, score):
    conn = _connect()
    conn.execute(
        "INSERT OR REPLACE INTO saved (ticker, name, score) VALUES (?, ?, ?)",
        (ticker, name, score))
    conn.commit()
    conn.close()


def unsave_company(ticker):
    conn = _connect()
    conn.execute("DELETE FROM saved WHERE ticker = ?", (ticker,))
    conn.commit()
    conn.close()


def saved_companies():
    conn = _connect()
    rows = conn.execute("SELECT * FROM saved ORDER BY saved_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def is_saved(ticker):
    conn = _connect()
    row = conn.execute("SELECT 1 FROM saved WHERE ticker = ?", (ticker,)).fetchone()
    conn.close()
    return row is not None


# ── Leaderboard cache ───────────────────────────────────────────────────────

def upsert_leaderboard(ticker, name, sector, result, market_cap=None, worst_dd=None):
    """Store one company's score + component breakdown. Components are
    looked up by name so the order in resilience.py doesn't matter.
    Called by the batch job AND every company page view, so the board
    grows organically as companies are searched."""
    parts = {c["name"]: c["score"] for c in result["breakdown"]}
    conn = _connect()
    conn.execute("""
        INSERT OR REPLACE INTO leaderboard
        (ticker, name, sector, score, label, drawdown, revenue, profit, balance, cash,
         market_cap, worst_dd, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    """, (ticker, name, sector, result["score"], result["label"],
          parts.get("Drawdown Recovery"), parts.get("Revenue Consistency"),
          parts.get("Profitability"), parts.get("Balance Sheet"),
          parts.get("Cash Generation"), market_cap, worst_dd))
    conn.commit()
    conn.close()


def get_leaderboard(sector=None):
    """Ranked list, best score first. Optionally filter to one sector."""
    conn = _connect()
    if sector:
        rows = conn.execute(
            "SELECT * FROM leaderboard WHERE sector = ? AND score IS NOT NULL ORDER BY score DESC",
            (sector,)).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM leaderboard WHERE score IS NOT NULL ORDER BY score DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def leaderboard_sectors():
    conn = _connect()
    rows = conn.execute(
        "SELECT DISTINCT sector FROM leaderboard WHERE sector IS NOT NULL ORDER BY sector").fetchall()
    conn.close()
    return [r["sector"] for r in rows]
