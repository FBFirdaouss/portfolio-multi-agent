"""LangGraph wiring: supervisor pattern as a cyclic graph.

Graph topology (exactly the architecture imposed by the brief):

                    +-------------------+
                    |  team_supervisor  |  (routes by inspecting state)
                    +---------+---------+
                              | conditional edges (next_agent)
            +-----------------+------------------+
            v                 v                  v
   read_portfolio      search_agent        doc_writer
       _agent          (tavily_tool)         _agent
            |                 |                  |
            +-----------------+------------------+
                              |
                    back to team_supervisor
                    (workers always return control;
                     supervisor then picks the next
                     worker or FINISH -> END)

Why a *cyclic* graph (LangGraph) rather than a fixed LangChain chain?
  * The order of work depends on the user query (read-only question vs.
    full report), so routing must be decided at runtime -> conditional edges.
  * Workers looping back to the supervisor gives one auditable coordination
    point and an obvious place to add retries/validation later.
  * The shared ``State`` + compiled graph provide checkpointing/streaming
    hooks (``graph.stream(...)`` / ``invoke``) for free.
"""

from typing import Any, Optional

from langgraph.graph import END, START, StateGraph

from app.agents import (
    DOC_WRITER_AGENT,
    FINISH,
    READ_PORTFOLIO_AGENT,
    SEARCH_AGENT,
    SUPERVISOR,
    make_doc_writer_agent,
    make_read_portfolio_agent,
    make_search_agent,
    make_supervisor,
)
from app.state import PortfolioState
from app.tools import get_tavily_tool


def _route_from_supervisor(state: PortfolioState) -> str:
    """Conditional-edge function: map supervisor's decision to a node/END."""
    nxt = state.get("next_agent", FINISH)
    if nxt in (READ_PORTFOLIO_AGENT, SEARCH_AGENT, DOC_WRITER_AGENT):
        return nxt
    return END


def build_graph(llm: Any = None, tavily_tool: Any = None):
    """Build and compile the multi-agent graph.

    Parameters are injectable for testing: unit tests pass ``llm=None`` and
    ``tavily_tool=None`` to exercise the deterministic offline path, while
    ``main.py`` passes real clients when API keys are configured.
    """
    if tavily_tool is None:
        tavily_tool = get_tavily_tool()

    graph = StateGraph(PortfolioState)

    # Nodes: one supervisor + the three specialised worker agents.
    graph.add_node(SUPERVISOR, make_supervisor(llm))
    graph.add_node(READ_PORTFOLIO_AGENT, make_read_portfolio_agent())
    graph.add_node(SEARCH_AGENT, make_search_agent(llm, tavily_tool))
    graph.add_node(DOC_WRITER_AGENT, make_doc_writer_agent(llm))

    # Entry point and supervisor routing.
    graph.add_edge(START, SUPERVISOR)
    graph.add_conditional_edges(
        SUPERVISOR,
        _route_from_supervisor,
        {
            READ_PORTFOLIO_AGENT: READ_PORTFOLIO_AGENT,
            SEARCH_AGENT: SEARCH_AGENT,
            DOC_WRITER_AGENT: DOC_WRITER_AGENT,
            END: END,
        },
    )

    # Every worker returns control to the supervisor (cyclic coordination).
    for worker in (READ_PORTFOLIO_AGENT, SEARCH_AGENT, DOC_WRITER_AGENT):
        graph.add_edge(worker, SUPERVISOR)

    return graph.compile()
