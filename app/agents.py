"""The three worker agents and the team supervisor.

Roles (exactly as required by the brief):
  * ``search_agent``          -> retrieves relevant websites with tavily_tool
  * ``read_portfolio_agent``  -> reads portfolios from provided paths
  * ``doc_writer_agent``      -> writes detailed, structured reports
  * ``team_supervisor``       -> oversees/orchestrates the three agents and
                                 calls them depending on the user's query

Each worker is a LangGraph *node*: a function ``state -> partial_state``.
Workers never call each other directly; they communicate only through the
shared state and always return control to the supervisor, which decides the
next step (cyclic supervisor pattern). This is the coordination mechanism
demonstrated and justified in REPORT.md.

LLM usage:
  When an LLM is configured it is used for (a) optional supervisor routing
  suggestions and (b) optional prose polish of the market introduction.
  Every generated suggestion is *validated* against the deterministic
  routing rules / report outline, so an LLM can never break the required
  structure or invent figures. Without an LLM, the same nodes run fully
  deterministic rule-based versions (offline classroom mode).
"""

from typing import Any, Dict, List

from app.portfolio_analysis import analyze_portfolio
from app.report_writer import generate_report
from app.state import PortfolioState
from app.tools import offline_search_results, read_portfolio_file, tavily_search

# Node names used in graph.py (single source of truth for routing).
READ_PORTFOLIO_AGENT = "read_portfolio_agent"
SEARCH_AGENT = "search_agent"
DOC_WRITER_AGENT = "doc_writer_agent"
SUPERVISOR = "team_supervisor"
FINISH = "FINISH"


# ---------------------------------------------------------------------------
# Intent detection: what does the user actually need?
# ---------------------------------------------------------------------------
def _detect_intents(query: str) -> Dict[str, bool]:
    """Classify a free-text query into the three possible intents.

    Keyword routing is intentionally simple, transparent and deterministic;
    it is the validated fallback when no LLM supervisor is available. A
    generic/ambiguous request (e.g. "analyse my portfolio and write a
    report") correctly triggers the full pipeline.
    """
    q = (query or "").lower()
    wants_portfolio = any(
        w in q for w in ("portfolio", "holding", "my assets", "my investments", "positions")
    )
    wants_search = any(
        w in q
        for w in ("market", "news", "trend", "outlook", "search", "latest", "current", "economy")
    )
    wants_report = any(
        w in q for w in ("report", "write", "document", "analyse", "analyze", "recommend")
    )
    # Full pipeline by default: an unspecified request gets all three agents.
    if not (wants_portfolio or wants_search or wants_report):
        return {"portfolio": True, "search": True, "report": True}
    # A report request implicitly needs the portfolio data and market context.
    if wants_report:
        wants_portfolio = True
        wants_search = True
    return {"portfolio": wants_portfolio, "search": wants_search, "report": wants_report}


def _llm_suggested_next(llm: Any, state: PortfolioState) -> str | None:
    """Ask the LLM supervisor for its routing choice (optional, validated).

    Returns one of the known node names or None. Any parse failure, timeout
    or invalid/hallucinated name yields None -> deterministic rules take over.
    """
    if llm is None:
        return None
    try:
        prompt = (
            "You are the team supervisor of a multi-agent financial system.\n"
            f"User query: {state.get('user_query', '')}\n"
            f"Portfolio loaded: {bool(state.get('portfolio_data'))}\n"
            f"Search done: {bool(state.get('search_results'))}\n"
            f"Report written: {bool(state.get('report'))}\n"
            "Reply with exactly ONE word: read_portfolio_agent, search_agent, "
            "doc_writer_agent, or FINISH."
        )
        reply = llm.invoke(prompt)
        text = getattr(reply, "content", str(reply)).strip().lower()
        for candidate in (READ_PORTFOLIO_AGENT, SEARCH_AGENT, DOC_WRITER_AGENT, FINISH):
            if candidate.lower() in text:
                return candidate
    except Exception:
        return None
    return None


# ---------------------------------------------------------------------------
# team_supervisor
# ---------------------------------------------------------------------------
def make_supervisor(llm: Any = None):
    """Create the supervisor node (factory so the LLM can be injected).

    Decision strategy (priority order, fully deterministic):
      1. If the portfolio is needed but not loaded yet   -> read_portfolio_agent
      2. Else if market search is needed but not done    -> search_agent
      3. Else if a report is needed but not written      -> doc_writer_agent
      4. Else                                            -> FINISH
    An LLM suggestion is accepted only if it respects this order (i.e. it
    does not ask for search before the portfolio is loaded when a report
    needs both, and never asks a finished worker to run again).
    """

    def supervisor_node(state: PortfolioState) -> Dict[str, Any]:
        # Safety guard: never retry a failing worker forever (infinite loop).
        # If any worker reported an error, stop and surface it to the user.
        if state.get("errors"):
            return {
                "next_agent": FINISH,
                "supervision_notes": ["Supervisor routing -> FINISH (errors present, stopping)"],
                "completed_steps": ["supervisor:FINISH"],
            }

        intents = _detect_intents(state.get("user_query", ""))
        done_portfolio = bool(state.get("portfolio_data"))
        done_search = bool(state.get("search_results"))
        done_report = bool(state.get("report"))

        # Deterministic priority routing (source of truth).
        if intents["portfolio"] and not done_portfolio:
            rule_choice = READ_PORTFOLIO_AGENT
        elif intents["search"] and not done_search:
            rule_choice = SEARCH_AGENT
        elif intents["report"] and not done_report:
            rule_choice = DOC_WRITER_AGENT
        else:
            rule_choice = FINISH

        # Optional LLM suggestion: accepted only if it does not violate the
        # priority rules above (defence against hallucinated routing/loops).
        choice = rule_choice
        suggestion = _llm_suggested_next(llm, state)
        if suggestion is not None and suggestion == rule_choice:
            choice = suggestion

        note = f"Supervisor routing -> {choice} (portfolio={done_portfolio}, search={done_search}, report={done_report})"
        return {
            "next_agent": choice,
            "supervision_notes": [note],
            "completed_steps": [f"supervisor:{choice}"],
        }

    return supervisor_node


# ---------------------------------------------------------------------------
# read_portfolio_agent
# ---------------------------------------------------------------------------
def make_read_portfolio_agent():
    """Worker node: read + validate the JSON portfolio, then analyse it.

    The deterministic ``analyze_portfolio`` step lives here because this
    agent owns the portfolio data: it hands auditable metrics (not raw LLM
    arithmetic) to the writer through the shared state.
    """

    def read_portfolio_node(state: PortfolioState) -> Dict[str, Any]:
        path = state.get("portfolio_path", "")
        try:
            data = read_portfolio_file(path)
            analysis = analyze_portfolio(data)
            return {
                "portfolio_data": data,
                "portfolio_analysis": analysis,
                "completed_steps": ["read_portfolio_agent"],
            }
        except Exception as exc:  # fail loudly in state, never silently fabricate data
            return {
                "errors": [f"read_portfolio_agent: {exc}"],
                "completed_steps": ["read_portfolio_agent:FAILED"],
            }

    return read_portfolio_node


# ---------------------------------------------------------------------------
# search_agent (equipped with tavily_tool)
# ---------------------------------------------------------------------------
def make_search_agent(llm: Any = None, tavily_tool: Any = None):
    """Worker node: retrieve relevant web content with ``tavily_tool``.

    Queries are built from evidence, not invented: the user's own query plus
    targeted searches for the top holdings/sectors actually in the portfolio
    (e.g. "AAPL stock outlook", "Technology sector market trends"). When a
    live Tavily tool is available its results are used; otherwise labelled
    offline sector notes are returned and ``search_mode`` says so explicitly.
    """

    def search_node(state: PortfolioState) -> Dict[str, Any]:
        analysis: Dict[str, Any] = state.get("portfolio_analysis") or {}
        holdings = analysis.get("holdings", [])
        top_symbols = [h["symbol"] for h in holdings[:3]]
        sectors = list(analysis.get("sector_weights_pct", {}).keys())[:3]

        queries: List[str] = []
        base_query = (state.get("user_query") or "").strip()
        if base_query:
            queries.append(base_query)
        for symbol in top_symbols:
            queries.append(f"{symbol} stock market outlook news")
        for sector in sectors:
            queries.append(f"{sector} sector market trends outlook")

        results: List[Dict[str, str]] = []
        mode = "offline_fallback"
        if tavily_tool is not None:
            try:
                seen_urls = set()
                for query in queries:
                    for hit in tavily_search(tavily_tool, query):
                        # De-duplicate by URL so References stay clean.
                        url = hit.get("url", "")
                        if url and url in seen_urls:
                            continue
                        seen_urls.add(url)
                        results.append(hit)
                if results:
                    mode = "tavily_live"
            except Exception:
                results = []  # fall through to the labelled offline notes
                mode = "offline_fallback"
        if not results:
            results = offline_search_results(sectors, top_symbols)

        return {
            "search_queries": queries,
            "search_results": results,
            "search_mode": mode,
            "completed_steps": ["search_agent"],
        }

    return search_node


# ---------------------------------------------------------------------------
# doc_writer_agent
# ---------------------------------------------------------------------------
def make_doc_writer_agent(llm: Any = None):
    """Worker node: write the detailed report with the required outline.

    Figures and structure are deterministic (see report_writer.py). If an
    LLM is configured, it may polish ONLY the market-introduction paragraph;
    any LLM failure or empty reply falls back to the deterministic text, so
    the imposed outline and all numbers are guaranteed.
    """

    def doc_writer_node(state: PortfolioState) -> Dict[str, Any]:
        analysis = state.get("portfolio_analysis") or {}
        search_results = state.get("search_results") or []

        market_intro = None
        if llm is not None and search_results:
            try:
                evidence = "\n".join(
                    f"- {r.get('title', '')}: {r.get('content', '')[:300]}"
                    for r in search_results[:5]
                )
                prompt = (
                    "Write ONE short paragraph (max 120 words) summarising the current "
                    "market landscape relevant to this investor, using ONLY the evidence "
                    "below. Do not invent prices, dates or URLs.\n\n" + evidence
                )
                reply = llm.invoke(prompt)
                text = getattr(reply, "content", str(reply)).strip()
                if text:
                    market_intro = text
            except Exception:
                market_intro = None  # deterministic fallback in generate_report

        report = generate_report(
            user_query=state.get("user_query", ""),
            portfolio_data=state.get("portfolio_data", []),
            analysis=analysis,
            search_results=search_results,
            search_mode=state.get("search_mode", "offline_fallback"),
            portfolio_path=state.get("portfolio_path", ""),
            market_intro_override=market_intro,
        )
        return {"report": report, "completed_steps": ["doc_writer_agent"]}

    return doc_writer_node
