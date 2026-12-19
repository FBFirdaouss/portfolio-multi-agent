"""Shared graph state: the single communication channel between agents.

LangGraph justification:
    Instead of agents calling each other directly (tight coupling, hard to
    trace), every agent reads from and writes to ONE shared ``State`` object.
    The supervisor inspects this state to decide who acts next, workers only
    update their own fields, and LangGraph propagates the updates along the
    edges of the graph. This gives us:
      * traceability   -> ``completed_steps`` records who did what, in order
      * coordination   -> the supervisor routes based on what is missing
      * testability    -> a state can be built by hand in a unit test
"""

from typing import Annotated, Any, List, Optional, TypedDict


def _extend_list(left: Optional[List[str]], right: Optional[List[str]]) -> List[str]:
    """Reducer: append new step names instead of overwriting the list.

    LangGraph nodes return *partial* state updates. Without a reducer, two
    workers writing ``completed_steps`` would overwrite each other. This
    reducer concatenates the old and new values, preserving the full trace.
    """
    return list(left or []) + list(right or [])


class PortfolioState(TypedDict, total=False):
    """State passed from node to node through the graph.

    ``total=False`` makes every field optional, because nodes return partial
    updates (e.g. only the search agent writes ``search_results``).
    """

    # --- Inputs (provided once by the user / main.py) ---
    user_query: str            # free-text request, e.g. "Analyse my portfolio..."
    portfolio_path: str        # path to the JSON portfolio file

    # --- Written by read_portfolio_agent ---
    portfolio_data: List[dict]       # validated holdings read from JSON
    portfolio_analysis: dict         # deterministic metrics (see portfolio_analysis.py)

    # --- Written by search_agent ---
    search_queries: List[str]        # queries sent to Tavily (for transparency)
    search_results: List[dict]       # [{title, url, content}, ...]
    search_mode: str                 # "tavily_live" or "offline_fallback"

    # --- Written by doc_writer_agent ---
    report: str                      # final Markdown report

    # --- Written by team_supervisor (coordination) ---
    next_agent: str                  # next node name, or "FINISH"
    # Reducer-protected so every routing decision is kept, not overwritten.
    supervision_notes: Annotated[List[str], _extend_list]

    # --- Shared trace ---
    completed_steps: Annotated[List[str], _extend_list]
    errors: Annotated[List[str], _extend_list]
