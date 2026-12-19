"""Multi-agent investment portfolio analysis system (LangGraph).

Package layout:
    state.py               shared graph state (communication between agents)
    tools.py               Tavily search tool + portfolio reader tool
    portfolio_analysis.py  deterministic financial calculations (no LLM)
    llm.py                 optional LLM factory: OpenAI or Google Gemini (offline fallback)
    agents.py              the 3 worker agents + the team supervisor
    report_writer.py       structured report generator (doc_writer_agent)
    graph.py               LangGraph wiring (supervisor routing / cycles)
"""

__all__ = ["__version__"]
__version__ = "1.0.0"
