"""
ai.py — optional Claude-powered analysis.

If ANTHROPIC_API_KEY is set in .env, this module generates a news
summary, opportunities, risks, and a SWOT analysis for a company.
If the key is missing, ai_available() returns False and the app
shows a friendly notice instead. Nothing else breaks.
"""

import json
import os

try:
    import anthropic
except ImportError:       # package not installed — treat as "no AI"
    anthropic = None

MODEL = "claude-sonnet-5"  # good balance of quality and cost for this use


def ai_available():
    """True only if the library is installed AND a key is configured."""
    return anthropic is not None and bool(os.environ.get("ANTHROPIC_API_KEY"))


def generate_analysis(company, articles):
    """Ask Claude for a structured business analysis.

    Returns a dict with keys: news_summary, opportunities, risks, swot
    (swot itself has strengths/weaknesses/opportunities/threats lists).
    Returns None if AI is unavailable or the call fails."""
    if not ai_available():
        return None

    headlines = "\n".join(f"- {a['title']} ({a['publisher']})" for a in articles) or "None available."

    # Compact financial snapshot so the model grounds its answer in real numbers
    snapshot = {
        "name": company["name"],
        "sector": company["sector"],
        "profit_margin": company["profit_margin"],
        "debt_to_equity": company["debt_to_equity"],
        "operating_cash_flow": company["operating_cash_flow"],
        "revenue_trend": company["revenue_trend"][-4:],
    }

    prompt = f"""You are a business analyst. Analyze this company using the data below.

Financial snapshot:
{json.dumps(snapshot, indent=2)}

Recent headlines:
{headlines}

Respond with ONLY valid JSON in exactly this shape:
{{
  "news_summary": "2-3 sentence summary of what the news means for the company",
  "opportunities": ["...", "...", "..."],
  "risks": ["...", "...", "..."],
  "swot": {{
    "strengths": ["...", "..."],
    "weaknesses": ["...", "..."],
    "opportunities": ["...", "..."],
    "threats": ["...", "..."]
  }}
}}"""

    try:
        client = anthropic.Anthropic()  # reads key from environment
        response = client.messages.create(
            model=MODEL,
            max_tokens=1200,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        # Strip markdown code fences if the model added them
        if text.startswith("```"):
            text = text.split("```")[1].lstrip("json").strip()
        return json.loads(text)
    except Exception:
        return None   # any failure just hides the AI section
