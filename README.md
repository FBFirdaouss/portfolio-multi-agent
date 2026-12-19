# Mini Project 3 — Multi-Agent Portfolio Analysis (LangGraph)

Multi-agent investment portfolio analysis built with **LangGraph** (supervisor pattern),
following the brief exactly:

- `team_supervisor` — orchestrates the agents according to the user's query
- `read_portfolio_agent` — reads/validates the portfolio JSON, computes allocation metrics
- `search_agent` — retrieves web context with the pre-built **`tavily_tool`** (Tavily API)
- `doc_writer_agent` — writes the report with the required outline:
  *Introduction on market landscape → Portfolio Overview → Investment Strategy →
  Performance Analysis → Recommendations → Conclusion → References*

See **[REPORT.md](REPORT.md)** for the detailed report and justification of every design choice.

## Interfaces

Three ways to use the same multi-agent system (identical agents/graph):

1. **Web application (recommended for the demo)** — React + JavaScript dashboard
   (navy/emerald FinTech theme, clear and professional) + FastAPI backend.
   Five pages: Dashboard, My Portfolio (JSON import, add/remove holdings),
   AI Analysis (agent cards + supervisor trace), Market Insights, Reports
   (download `.md`, export PDF via print). Demonstration mode: **no login**,
   the user imports `portfolio.json` directly.
2. **Desktop GUI** — `python gui.py` (Tkinter, standard library only).
3. **CLI** — `python main.py ...` (see below).

### Run the web application (2 terminals)

```bash
# Terminal 1 — backend, from the project root
pip install -r requirements.txt
python -m uvicorn backend.main:app --app-dir web --port 8000

# Terminal 2 — frontend
cd web/frontend
npm install
npm run dev
# → open http://localhost:5173
```

## Diagrams

### Use case diagram

```mermaid
flowchart LR
    User["Investor / User"]
    Tavily[("Tavily API<br/>(external)")]
    LLM[("LLM<br/>OpenAI / Gemini (optional)")]

    subgraph System["Intelligent Investment Portfolio Analysis System"]
        UC1(("Import portfolio JSON"))
        UC2(("View dashboard<br/>& charts"))
        UC3(("Add / remove holdings"))
        UC4(("Run AI portfolio analysis"))
        UC5(("Consult market insights"))
        UC6(("Download / export report"))
        UC10(("Route query<br/>(Supervisor)"))
        UC7(("Read & validate<br/>portfolio"))
        UC8(("Search market<br/>on the web"))
        UC9(("Write structured<br/>report"))
    end

    User --> UC1
    User --> UC2
    User --> UC3
    User --> UC4
    User --> UC5
    User --> UC6
    UC4 --> UC10
    UC10 -.->|"include<br/>(depending on query)"| UC7
    UC10 -.->|"include<br/>(market / report)"| UC8
    UC10 -.->|"include<br/>(report only)"| UC9
    UC8 -.->|"uses tavily_tool"| Tavily
    UC9 -.->|"optional polish"| LLM
```

### Sequence diagram (full analysis run)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant UI as Web UI (React)
    participant API as FastAPI Backend
    participant SUP as team_supervisor
    participant READ as read_portfolio_agent
    participant SEARCH as search_agent
    participant TAV as Tavily API (tavily_tool)
    participant WRITE as doc_writer_agent
    participant LLM as LLM (optional)

    U->>UI: Import portfolio.json / edit holdings
    UI->>API: POST /api/portfolio/validate
    API-->>UI: validated holdings + analysis (weights, HHI)
    U->>UI: Run AI analysis (query)
    UI->>API: POST /api/analyze
    API->>SUP: invoke graph (initial shared state)
    SUP->>READ: read_portfolio_agent (priority 1)
    READ->>READ: read + validate JSON, deterministic metrics
    READ-->>SUP: portfolio_data + portfolio_analysis
    SUP->>SEARCH: search_agent (priority 2)
    SEARCH->>TAV: queries on top holdings / sectors
    TAV-->>SEARCH: web results (title, url, content)
    SEARCH-->>SUP: search_results (+ search_mode)
    opt Report requested in query
        SUP->>WRITE: doc_writer_agent (priority 3)
        WRITE->>LLM: polish market intro only (validated, optional)
        LLM-->>WRITE: polished paragraph (fallback: template text)
        WRITE-->>SUP: report (required outline)
    end
    SUP-->>API: FINISH — final state (trace, results, report)
    API-->>UI: supervision_notes, completed_steps, report
    UI-->>U: agent cards completed, insights, report download / PDF

    Note over SUP,WRITE: Read-only or market-only queries stop<br/>earlier (SUP -> FINISH) without calling later agents.
```

## Quick start (CLI)

```bash
pip install -r requirements.txt

# Optional: live search / LLM. Copy .env.example to .env and set
# TAVILY_API_KEY (live web search) and/or OPENAI_API_KEY or GEMINI_API_KEY
# (LLM assistance). Without keys, the project runs fully offline.

# Full pipeline -> writes reports/sample_report.md
python main.py --portfolio portfolio.json --query "Analyse my portfolio, check the market outlook and write a report with recommendations to lower risk" --output reports/sample_report.md

# Tests (offline, 19 tests: core + GUI + web API + LLM providers)
python -m unittest discover -s tests -v
```

## Project layout

```text
main.py                    CLI entry point
portfolio.json             sample portfolio (brief structure)
app/state.py               shared LangGraph state (agent communication)
app/tools.py               tavily_tool + portfolio reader/validator
app/portfolio_analysis.py  deterministic weights / HHI / recommendations
app/llm.py                 optional LLM: OpenAI or Google Gemini (offline fallback)
app/agents.py              team_supervisor + 3 worker agents
app/report_writer.py       required-outline report generator
app/graph.py               LangGraph supervisor graph wiring
gui.py                     Tkinter desktop GUI (standard library only)
web/backend/main.py        FastAPI adapter (/api/health, /api/analyze, ...)
web/frontend/              React dashboard (src/App.jsx — 5 pages)
reports/sample_report.md   generated report on the sample portfolio
tests/                     offline tests (core, GUI, web API)
REPORT.md                  detailed project report (design justifications)
```
