"""Tools available to the agents.

The assignment requires ``search_agent`` to use ``tavily_tool``: a pre-built
LangChain tool for the Tavily search API. Tavily is a search API designed for
AI agents/LLMs: it returns clean, relevant web snippets (title, URL, content)
ranked for a query, which is exactly what a research agent needs before
writing. We therefore use the official LangChain integration
(``langchain_tavily``) instead of hand-rolling HTTP calls.

Two API generations exist and both are supported:
  * old tutorials import ``TavilySearchResults``  (langchain_tavily < 0.2)
  * current versions expose ``TavilySearch``      (langchain_tavily >= 0.2)
Importing the new name first, then falling back, keeps the code portable.

If no ``TAVILY_API_KEY`` is available (offline demo / no network), the tool
factory returns ``None`` and ``search_agent`` uses clearly-labelled offline
knowledge notes instead of inventing fake web results or fake URLs.
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

# Fields every holding in the JSON portfolio must contain.
# (Structure imposed by the project brief, e.g. the AAPL example.)
REQUIRED_FIELDS = {
    "symbol",
    "sector",
    "quantity",
    "purchase_price",
    "total_invested",
    "purchase_date",
}


# ---------------------------------------------------------------------------
# Tool 1: read_portfolio (used by read_portfolio_agent)
# ---------------------------------------------------------------------------
def read_portfolio_file(portfolio_path: str | Path) -> List[dict]:
    """Read and validate a portfolio JSON file.

    Validation is deliberate: a financial report built on silently malformed
    data would be misleading. We fail fast with an explicit message naming
    the broken holding/field, instead of letting the LLM guess.
    """
    path = Path(portfolio_path)
    if not path.exists():
        raise FileNotFoundError(f"Portfolio file not found: {path}")

    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)

    if not isinstance(data, list) or not data:
        raise ValueError("Portfolio JSON must be a non-empty list of holdings.")

    for i, holding in enumerate(data):
        if not isinstance(holding, dict):
            raise ValueError(f"Holding #{i} is not a JSON object: {holding!r}")
        missing = REQUIRED_FIELDS - holding.keys()
        if missing:
            raise ValueError(
                f"Holding #{i} ({holding.get('symbol', '?')}) is missing "
                f"required field(s): {sorted(missing)}"
            )
        # Basic type sanity checks (numbers must be positive).
        for numeric in ("quantity", "purchase_price", "total_invested"):
            if not isinstance(holding[numeric], (int, float)) or holding[numeric] <= 0:
                raise ValueError(
                    f"Holding '{holding.get('symbol', i)}': '{numeric}' must be "
                    f"a positive number, got {holding[numeric]!r}."
                )
    return data


# ---------------------------------------------------------------------------
# Tool 2: tavily_tool (used by search_agent)
# ---------------------------------------------------------------------------
def get_tavily_tool():
    """Build the pre-built LangChain Tavily tool, or None if unavailable.

    Returns None (instead of raising) when the key/package is missing so the
    caller can use the offline fallback and the demo never hard-crashes.
    """
    if not os.getenv("TAVILY_API_KEY"):
        return None
    try:
        # Current API (langchain-tavily >= 0.2)
        from langchain_tavily import TavilySearch

        return TavilySearch(max_results=5, search_depth="advanced")
    except Exception:
        try:
            # Legacy API used in many LangGraph tutorials
            from langchain_tavily import TavilySearchResults

            return TavilySearchResults(max_results=5, search_depth="advanced")
        except Exception:
            return None


def _normalise_tavily_output(raw: Any) -> List[Dict[str, str]]:
    """Normalise the different Tavily output shapes to [{title,url,content}].

    Depending on version/invocation, the tool may return a list of dicts, a
    dict with a "results" key, or objects with attributes. Normalising here
    isolates the rest of the system from those variations.
    """
    if raw is None:
        return []
    if isinstance(raw, dict):
        raw = raw.get("results", [])
    results: List[Dict[str, str]] = []
    for item in raw or []:
        if isinstance(item, dict):
            results.append(
                {
                    "title": str(item.get("title", "")).strip(),
                    "url": str(item.get("url", "")).strip(),
                    "content": str(item.get("content", "")).strip(),
                }
            )
        else:  # object with attributes (e.g. pydantic result)
            results.append(
                {
                    "title": str(getattr(item, "title", "")).strip(),
                    "url": str(getattr(item, "url", "")).strip(),
                    "content": str(getattr(item, "content", "")).strip(),
                }
            )
    return [r for r in results if r["content"] or r["title"]]


def tavily_search(tool, query: str) -> List[Dict[str, str]]:
    """Run one Tavily query through the LangChain tool and normalise it."""
    raw = tool.invoke(query)  # pre-built LangChain tool interface
    return _normalise_tavily_output(raw)


# ---------------------------------------------------------------------------
# Offline fallback for search_agent (no key / no network)
# ---------------------------------------------------------------------------
# Short, general, non-fabricated market context notes. They are intentionally
# generic (no invented prices, dates or URLs) and are always labelled
# "offline_fallback" in the report's References section.
_OFFLINE_NOTES = {
    "Technology": (
        "Technology equities are growth-oriented and typically more volatile "
        "than defensive sectors; diversification inside the sector does not "
        "remove sector-wide (systematic) risk."
    ),
    "Healthcare": (
        "Healthcare is often treated as a defensive sector because demand for "
        "care is relatively insensitive to the economic cycle, but it carries "
        "regulatory and product-specific risk."
    ),
    "Finance": (
        "Financials are sensitive to interest rates, credit cycles and "
        "regulation; their performance often follows the broader economy."
    ),
    "Energy": (
        "Energy stocks are commodity-linked and cyclical: earnings tend to "
        "rise and fall with oil/gas prices, which increases volatility."
    ),
    "Bonds / Fixed Income": (
        "Bond funds generally dampen portfolio volatility and provide "
        "income, at the cost of lower long-term growth potential than equities."
    ),
}


def offline_search_results(sectors: List[str], symbols: List[str]) -> List[Dict[str, str]]:
    """Return labelled offline context notes (no fake URLs are invented)."""
    results: List[Dict[str, str]] = []
    for sector in sectors:
        note = _OFFLINE_NOTES.get(sector)
        if note:
            results.append(
                {
                    "title": f"[Offline knowledge note] {sector} sector context",
                    "url": "",  # empty on purpose: nothing was fetched live
                    "content": note,
                }
            )
    if not results:
        results.append(
            {
                "title": "[Offline knowledge mode] Live search unavailable",
                "url": "",
                "content": (
                    "No TAVILY_API_KEY was configured, so no live web search was "
                    "performed. Set TAVILY_API_KEY in .env to retrieve real, "
                    f"dated sources for holdings such as {', '.join(symbols[:5])}."
                ),
            }
        )
    return results
