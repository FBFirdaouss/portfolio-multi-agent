# Mini Project 3 — Multi-Agent Portfolio Analysis (LangGraph)

Multi-agent investment portfolio analysis built with **LangGraph** (supervisor pattern):

- `team_supervisor` — orchestrates the agents according to the user's query
- `read_portfolio_agent` — reads/validates the portfolio JSON, computes allocation metrics
- `search_agent` — retrieves web context with the pre-built **`tavily_tool`** (Tavily API)
- `doc_writer_agent` — writes the report with the required outline:
  *Introduction on market landscape → Portfolio Overview → Investment Strategy →
  Performance Analysis → Recommendations → Conclusion → References*

## Quick start (CLI)

```bash
pip install -r requirements.txt
python main.py --portfolio portfolio.json --query "Analyse my portfolio, check the market outlook and write a report with recommendations to lower risk"
python -m unittest discover -s tests -v
```

## Project layout

```text
main.py                    CLI entry point
portfolio.json             sample portfolio (brief structure)
app/                       state, tools, portfolio_analysis, llm, agents, report_writer, graph
tests/                     offline unit tests
```
