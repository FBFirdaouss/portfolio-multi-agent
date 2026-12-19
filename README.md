# Mini Project 3 — Implementing Multi-Agent Systems Using LangGraph

## Intelligent Investment Portfolio Analysis

A **multi-agent investment portfolio analysis system** built with **LangGraph**
(supervisor pattern), following the project brief exactly. The user provides an
investment portfolio as a JSON file and a natural-language query; a
**`team_supervisor`** orchestrates three specialised agents —
`read_portfolio_agent`, `search_agent` (equipped with the pre-built LangChain
**`tavily_tool`**), and `doc_writer_agent` — which together produce a detailed,
structured analysis report with actionable recommendations.

> **Instructor:** E. Nfaoui · **Module:** Multi-agent AI systems (LangGraph) ·
> **Deliverables in this repo:** source code (CLI + desktop GUI + web app),
> [`REPORT.md`](REPORT.md) (detailed project report), [`TEST_CASES.md`](TEST_CASES.md)
> (manual verification cases mapped to the brief).

### Table of contents

1. [Project overview](#1-project-overview)
2. [Demonstration scenario](#2-demonstration-scenario)
3. [System architecture and agents](#3-system-architecture-and-agents)
4. [Why LangGraph and the supervisor pattern?](#4-why-langgraph-and-the-supervisor-pattern)
5. [Communication and coordination](#5-communication-and-coordination)
6. [Supervisor decision-making](#6-supervisor-decision-making)
7. [Tools — Tavily search and the portfolio reader](#7-tools--tavily-search-and-the-portfolio-reader)
8. [Deterministic financial analysis](#8-deterministic-financial-analysis)
9. [Optional LLM assistance (OpenAI / Google Gemini)](#9-optional-llm-assistance-openai--google-gemini)
10. [Input data format](#10-input-data-format)
11. [Generated report outline](#11-generated-report-outline)
12. [Interfaces](#12-interfaces)
13. [Diagrams](#13-diagrams)
14. [Installation](#14-installation)
15. [Configuration (API keys)](#15-configuration-api-keys)
16. [How to run](#16-how-to-run)
17. [Sample results](#17-sample-results)
18. [Project structure](#18-project-structure)
19. [Testing and verification](#19-testing-and-verification)
20. [Limitations and extensions](#20-limitations-and-extensions)
21. [Security and privacy](#21-security-and-privacy)
22. [References](#22-references)

---

## 1. Project overview

### 1.1 Problem statement

Managing an investment portfolio requires constantly following market trends,
asset performance and risk exposure. As the brief states, many individual
investors and financial advisors struggle to manually analyse the vast amounts
of financial data needed for informed decisions.

The work actually combines **three different kinds of tasks**:

| Kind of task | Example | Naive single-LLM behaviour |
|---|---|---|
| Structured data processing | Read JSON holdings, compute sector weights | Arithmetic errors, invented figures |
| Open-web information retrieval | Current market news/outlook for held assets | Stale training knowledge, fake sources |
| Document generation | A long report with a imposed section outline | Skipped sections, inconsistent format |

A single prompt therefore performs all three poorly and unauditably.

### 1.2 Objectives (mapped to the brief)

1. Build a multi-agent application with **LangGraph** using the exact required
   structure: `team_supervisor` + `search_agent` + `read_portfolio_agent` +
   `doc_writer_agent`.
2. Equip `search_agent` with the pre-built LangChain **`tavily_tool`**
   (Tavily API) to retrieve relevant websites.
3. Read the portfolio from a **JSON file** with the structure imposed by the
   brief (`symbol`, `sector`, `quantity`, `purchase_price`, `total_invested`,
   `purchase_date`).
4. Make `doc_writer_agent` produce a detailed report following the imposed
   outline: *Introduction on market landscape → Portfolio Overview →
   Investment Strategy → Performance Analysis → Recommendations → Conclusion →
   References*.
5. Clearly demonstrate, for the chosen (finance) domain: the **roles and
   interactions** of the agents, the **communication/coordination mechanism**,
   the **decision-making strategy**, and the **practical benefits** of the
   multi-agent architecture.

## 2. Demonstration scenario

1. The user opens an interface (web dashboard, desktop GUI, or CLI).
2. The user imports/provides a `portfolio.json` file.
3. The user consults the holdings and allocation metrics.
4. The user clicks **Analyze My Portfolio** with a query such as
   *"Analyse my portfolio, check the market outlook and write a report with
   recommendations to lower risk"*.
5. The **Supervisor** detects the intents in the query and calls the needed
   agents in order, inspecting the shared state after each one.
6. The **Read Portfolio Agent** validates the JSON and computes the metrics;
   the **Search Agent** retrieves live market context with Tavily (or labelled
   offline notes); the **Writer Agent** assembles the structured report.
7. The user consults the insights and downloads/exports the report.

## 3. System architecture and agents

```text
                         User query + JSON portfolio path
                                      │
                                      v
                           ┌─────────────────────┐
                           │   team_supervisor   │  inspects the shared State,
                           │  (routing decision) │  chooses the next worker
                           └──────────┬──────────┘
              conditional edges       │       (next_agent)
        ┌─────────────────────────────┼─────────────────────────────┐
        v                             v                             v
 read_portfolio_agent         search_agent                  doc_writer_agent
 reads + validates the        retrieves web context         writes the report
 JSON file, computes          with tavily_tool              with the required
 deterministic metrics        (Tavily API)                  outline
        │                             │                             │
        └─────────────────────────────┴─────────────────────────────┘
                                      │  every worker returns control
                                      v  to the supervisor (cycle)
                              supervisor ──► FINISH ──► END
```

### Agents

| Agent | Role (per the brief) | Inputs (from state) | Outputs (to state) | Tools / logic |
|---|---|---|---|---|
| `team_supervisor` | Oversees and orchestrates the three agents; calls them depending on the user's query | whole shared state | `next_agent`, `supervision_notes` | Priority routing rules; optional validated LLM suggestion |
| `read_portfolio_agent` | Specialised in reading portfolios from provided paths | `portfolio_path`, `user_query` | `portfolio_data`, `portfolio_analysis` | Portfolio reader tool (strict JSON validation) + deterministic analysis |
| `search_agent` | Specialised in retrieving relevant websites to answer the user's questions | `user_query`, top holdings/sectors | `search_queries`, `search_results`, `search_mode` | **`tavily_tool`** (pre-built LangChain Tavily tool) |
| `doc_writer_agent` | Specialised in writing detailed reports with the imposed structured outline | analysis + search evidence | `report` (Markdown) | Structured report generator; optional LLM polish of the introduction only |

Each worker is a LangGraph node (`state -> partial state update`). Workers
never call each other: they update their own fields and always return control
to the supervisor, which decides the next step. Each agent is therefore
independently testable and replaceable (e.g. swap the JSON reader for a
database/API without touching the writer).

## 4. Why LangGraph and the supervisor pattern?

A plain LangChain chain is a fixed linear pipeline (`step1 → step2 → step3`).
That is insufficient here because (a) the workflow depends on the user's query
(read-only question vs. full report), so the order must be decided **at
runtime**, and (b) coordination must be **inspectable**. LangGraph models the
app as a cyclic graph over a shared state, with *conditional edges* for
runtime routing — exactly the supervisor pattern required by the brief.

| Alternative considered | Why it was rejected |
|---|---|
| One single LLM prompt doing everything | No separation of concerns; unreliable arithmetic and web retrieval; hard to test each function |
| Fixed LangChain sequential chain | Cannot adapt the agent order to the query; no coordinator loop |
| Agents calling each other directly (peer-to-peer) | Tight coupling, difficult to trace, cannot guarantee the required report structure |
| **LangGraph supervisor graph (chosen)** | Runtime conditional routing, one auditable coordination point, shared typed state, full execution trace — and it is the architecture imposed by the brief |

## 5. Communication and coordination

- **Shared state as the only channel.** Agents communicate exclusively through
  `PortfolioState` (`app/state.py`). No hidden globals, no direct calls.

  | State field | Written by | Content |
  |---|---|---|
  | `user_query`, `portfolio_path` | user / entry point | inputs |
  | `portfolio_data`, `portfolio_analysis` | `read_portfolio_agent` | validated holdings + computed metrics |
  | `search_queries`, `search_results`, `search_mode` | `search_agent` | Tavily queries, evidence, `tavily_live`/`offline_fallback` |
  | `report` | `doc_writer_agent` | final Markdown report |
  | `next_agent`, `supervision_notes` | `team_supervisor` | routing decision + auditable trace |
  | `completed_steps`, `errors` | all agents | execution trace / failure reporting |

- **Cyclic loop.** `START → team_supervisor → (conditional edge) → worker →
  team_supervisor → … → FINISH → END`. After each worker, the supervisor
  re-inspects the updated state and decides what is still missing.
- **Traceability.** Reducers on `completed_steps`/`supervision_notes` *append*
  instead of overwriting, preserving the full history, e.g.
  `supervisor:read_portfolio_agent → read_portfolio_agent → supervisor:search_agent
  → search_agent → supervisor:doc_writer_agent → doc_writer_agent → supervisor:FINISH`.
- **Failure safety.** If a worker reports an error (e.g. invalid JSON), the
  supervisor routes straight to `FINISH` instead of retrying forever, and the
  error is surfaced to the user — never hidden behind fabricated data.

## 6. Supervisor decision-making

The supervisor first **detects intents** in the free-text query (portfolio
reading / market search / report writing). A generic request activates the
full pipeline; a report request implicitly needs portfolio data and market
context; a narrow request runs only the needed workers. It then applies a
**deterministic priority order** — the next worker is the first needed step
whose output is still missing:

| Priority | Condition | Decision |
|---|---|---|
| 1 | Portfolio needed but `portfolio_data` empty | `read_portfolio_agent` |
| 2 | Search needed but `search_results` empty | `search_agent` |
| 3 | Report needed but `report` empty | `doc_writer_agent` |
| 4 | Nothing missing, or an error occurred | `FINISH` |

This ordering is justified because the search queries are built from the
actual top holdings/sectors (so the portfolio must be read first), and the
report needs both previous outputs. It also guarantees progress (no infinite
loops) and makes every decision explainable.

**The three canonical examples** (try them all — they demonstrate the routing):

| # | Query | Agents called | Report? |
|---|---|---|---|
| 1 | "Analyse my portfolio, check the market outlook and write a report…" | read → search → writer | ✅ yes |
| 2 | "Read my portfolio holdings" | read only | ❌ no |
| 3 | "Check the market outlook for my technology holdings" | read → search | ❌ no |

*Optional LLM assistance:* when an LLM key is configured (Section 9), the
supervisor may ask the LLM which agent should run next, but the suggestion is
accepted **only if it matches the validated rule-based decision** — the LLM
assists without ever being able to break the workflow or loop forever.
Without a key, the identical deterministic strategy runs.

## 7. Tools — Tavily search and the portfolio reader

### 7.1 `tavily_tool` (`search_agent`)

Required by the brief: the pre-built LangChain tool for the **Tavily API**.
Tavily is a search API designed for AI agents — instead of raw HTML it returns
clean, query-relevant results (`title`, `url`, `content`) ranked for the
question, which is exactly the evidence a research agent must cite. We use the
official `langchain_tavily` integration (current `TavilySearch`, with fallback
to the legacy `TavilySearchResults` name) rather than hand-written HTTP calls.

`search_agent` builds evidence-based queries — the user's query plus one per
top holding (`"NVDA stock market outlook news"`) and per top sector
(`"Technology sector market trends outlook"`) — invokes the tool **per query**,
normalises the output shape across library versions, and de-duplicates results
by URL so the References section stays clean.

**Offline fallback (by design):** with no `TAVILY_API_KEY`, inventing sources
would be dishonest. The agent then returns clearly labelled offline sector
notes with **empty URLs**, sets `search_mode = "offline_fallback"`, and the
report states this explicitly. Adding a key in `.env` switches the same code
path to live, dated sources — no agent code changes.

### 7.2 Portfolio reader (`read_portfolio_agent`)

`read_portfolio_file` reads the JSON from the provided path and **validates**
every holding against the brief's structure (all six fields present, positive
numeric `quantity`/`purchase_price`/`total_invested`, non-empty list).
Validation fails fast with a message naming the file/holding/field, because a
financial report built on silently malformed data would be misleading. The web
API reuses this exact validator (HTTP 422 on invalid input).

## 8. Deterministic financial analysis

**All numbers in the report are computed in plain Python
(`app/portfolio_analysis.py`), never by the LLM.** LLMs are unreliable at
arithmetic and can hallucinate figures; a financial report must be
reproducible and auditable. The LLM (when present) only helps with routing
suggestions and prose polish *around* exact figures.

Metrics computed from the JSON fields only:

- **Holding weight:** `w_i = total_invested_i / Σ total_invested`
- **Sector weight:** sum of holding weights per sector
- **Concentration (HHI):** `HHI = Σ (sector_weight)²` ∈ [0, 1];
  ≥ 0.25 = highly concentrated, ≥ 0.15 = moderately concentrated,
  otherwise well diversified
- **Weighted-average holding period** from `purchase_date`
- **Rule-based recommendations** with explicit, printed thresholds:

| Rule | Threshold | Recommendation |
|---|---|---|
| Sector concentration | top sector > 50 % (watch > 35 %) | Gradually reallocate toward under-represented sectors |
| Single position | one holding > 30 % | Review/trim/hedge the largest position |
| Overall concentration | HHI ≥ 0.25 | Prioritise rebalancing trades that lower HHI |
| Diversification breadth | fewer than 4 sectors | Broaden into economically distinct sectors |
| Defensive sleeve | no bonds/fixed income held | Consider a bond allocation per risk profile |

**Known limitation (stated in the report):** the imposed JSON contains
purchase prices but **no current prices**, so true returns/P&L cannot be
computed from it — and none is invented. Performance *risk* is assessed
through allocation/concentration and holding-period exposure, enriched by web
context. Adding a `current_price` field later would let the same deterministic
module compute unrealised P&L with no LLM involvement.

## 9. Optional LLM assistance (OpenAI / Google Gemini)

The system is a genuine LLM multi-agent system when a key is configured, and
runs fully offline without one (Section 4 rationale: classroom demos must not
depend on paid keys/network).

| Variable | Provider | Where to get a key | Default model |
|---|---|---|---|
| `OPENAI_API_KEY` | OpenAI (`ChatOpenAI`) | <https://platform.openai.com/api-keys> | `gpt-4o-mini` (`OPENAI_MODEL`) |
| `GEMINI_API_KEY` (alias `GOOGLE_API_KEY`) | Google Gemini (`ChatGoogleGenerativeAI`) | <https://aistudio.google.com/app/apikey> | `gemini-2.5-flash` (`GEMINI_MODEL`) |

Priority: OpenAI first, then Gemini. The LLM is used **only** for (a) optional
supervisor routing suggestions — validated against the deterministic rules —
and (b) optional polish of the report's market-introduction paragraph, from
the retrieved evidence only (the prompt forbids inventing prices/dates/URLs).
Structure, headings order and every figure remain deterministic regardless.
See [Section 15](#15-configuration-api-keys) for setup.

## 10. Input data format

The portfolio is a JSON **list of holdings** with the brief's structure:

```json
[
  {
    "symbol": "AAPL",
    "sector": "Technology",
    "quantity": 13,
    "purchase_price": 1202.57,
    "total_invested": 15633.41,
    "purchase_date": "2022-03-12"
  }
]
```

Rules: `total_invested` should equal `quantity × purchase_price`;
quantities/prices must be positive numbers; `purchase_date` is ISO
`YYYY-MM-DD`; `sector` is free text. A ready-to-edit model is provided in
[`my_portfolio_template.json`](my_portfolio_template.json); the bundled
[`portfolio.json`](portfolio.json) is the worked sample (its first holding is
the brief's AAPL example) used in the sample results below.

## 11. Generated report outline

`doc_writer_agent` (`app/report_writer.py`) renders the report with the
brief's exact titles, in order (enforced by an automated test):

| # | Section | Content source |
|---|---|---|
| 1 | Introduction on market landscape | How the agents produced the report + retrieved evidence (+ optional LLM polish) |
| 2 | Portfolio Overview | Deterministic totals, holdings table, sector allocation, HHI |
| 3 | Investment Strategy | Strategy implied by the allocation, matched to the user's stated goal |
| 4 | Performance Analysis | Concentration/holding-period risk assessment + explicit data limitation |
| 5 | Recommendations | Prioritised, threshold-justified actions (Section 8) |
| 6 | Conclusion | Auditable summary of findings |
| 7 | References | Portfolio file, live Tavily URLs — or an explicit offline-mode statement; framework docs |

## 12. Interfaces

The same agents/graph are exposed through three interfaces (no duplicated
business logic):

### 12.1 Web application (recommended for the demo)

**Stack:** React + JavaScript frontend (Vite) · Python + FastAPI backend ·
LangGraph/LangChain agents · Tavily API · optional OpenAI/Gemini LLM · JSON
data. *Why Python for the backend? LangGraph is designed for the Python
ecosystem and integrates directly with LangChain; FastAPI then exposes the
agents to the frontend over HTTP.*

**FinTech design:** navy sidebar (`#0b2239`), emerald accents (`#0e9f6e`),
white cards on a light grey-blue background, slate text — clear, readable and
professional.

| API endpoint | Purpose |
|---|---|
| `GET /api/health` (alias `/health`) | Liveness + active modes (LLM provider/model, Tavily) |
| `GET /api/sample-portfolio` | Bundled sample portfolio + analysis |
| `POST /api/portfolio/validate` | Validate edited holdings, recompute analysis |
| `POST /api/portfolio/upload` | Import an uploaded portfolio JSON file |
| `POST /api/analyze` | Run the full LangGraph pipeline (trace, evidence, report) |

| Page | Contents |
|---|---|
| **Dashboard** | KPI cards (total invested, holdings, sectors, HHI, top holding/sector, avg. holding period), sector donut + bar charts |
| **My Portfolio** | JSON import, holdings table (quantity, purchase price, weight), add/remove holdings with live recomputation |
| **AI Analysis** | Query editor + 3 example queries, the 4 agent cards with live status, supervisor routing trace |
| **Market Insights** | Search Agent evidence: queries sent, result cards with source links (explicit offline banner when no Tavily key) |
| **Reports** | The structured report (§11), **Download (.md)**, **Export/Print (PDF)** |

*Demonstration mode:* **no authentication** — the user imports `portfolio.json`
directly. Adding accounts later would only concern the FastAPI layer, not the
agents. Frontend charts are lightweight SVG (no heavy chart dependency); the
advanced Tavily search depth is used for higher-quality evidence.

### 12.2 Desktop GUI

`python gui.py` — Tkinter (Python standard library **only**, nothing to
install): portfolio table, KPI summary, canvas donut/bar charts, query
execution with the supervisor trace, report tab and save-to-file.

### 12.3 Command-line interface

`python main.py` — flags `--portfolio`, `--query`, `--output`; prints the
active LLM/Tavily modes, the routing trace, and writes the report (Section 16).

## 13. Diagrams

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

## 14. Installation

**Prerequisites:** Python ≥ 3.10 (developed and tested on Windows/Python 3.14);
Node.js ≥ 18 **only for the web frontend**.

```bash
# Python dependencies (agents, CLI, GUI, web backend, tests)
pip install -r requirements.txt

# Web frontend dependencies (once)
cd web/frontend
npm install
```

## 15. Configuration (API keys)

Copy [`.env.example`](.env.example) to `.env` in the project root and fill in
your keys (see Section 9 table for providers/models). **Both keys are
optional:** without them the project runs in deterministic offline mode.

- `TAVILY_API_KEY` — live web search in `search_agent`.
- `OPENAI_API_KEY` **or** `GEMINI_API_KEY`/`GOOGLE_API_KEY` — LLM assistance.

Changes to `.env` require **restarting** the CLI/backend (keys are loaded at
startup). Verify activation: CLI prints `Tavily live: True` and
`LLM mode: google_gemini (…)` / `openai (…)`; web badge shows **LIVE/ON**;
`GET /api/health` reports `tavily_live`/`llm_provider`/`llm_model`.

## 16. How to run

### CLI

```bash
# Full pipeline (Example 1) -> writes the report
python main.py --portfolio portfolio.json \
  --query "Analyse my portfolio, check the market outlook and write a report with recommendations to lower risk" \
  --output reports/report.md

# Read-only (Example 2) — portfolio summary only, no report
python main.py --query "Read my portfolio holdings"

# Market only (Example 3) — read + search, no report
python main.py --query "Check the market outlook for my technology holdings"
```

### Web application (2 terminals)

```bash
# Terminal 1 — backend (from the project root)
python -m uvicorn backend.main:app --app-dir web --port 8000

# Terminal 2 — frontend
cd web/frontend
npm run dev
# → open http://localhost:5173
```

### Desktop GUI

```bash
python gui.py
```

## 17. Sample results

On the bundled [`portfolio.json`](portfolio.json) (8 holdings, 5 sectors), the
full pipeline produces (see [`reports/sample_report.md`](reports/sample_report.md)):

| Metric | Value |
|---|---|
| Total invested capital | $61,464.61 |
| Largest sector | Technology — 74.6 % |
| Largest position | NVDA — 35.2 % ($21,609.00) |
| Diversification (HHI) | 0.57 — Highly concentrated |
| Weighted-average holding period | 4.44 years |

Priority recommendations triggered by the rules: (1) reduce the Technology
concentration (> 50 % threshold), (2) review the oversized NVDA position
(> 30 %), (3) prioritise rebalancing to lower the HHI (≥ 0.25) before seeking
additional return.

## 18. Project structure

```text
main.py                    CLI entry point (.env loading, graph invocation)
portfolio.json             sample portfolio (brief structure)
my_portfolio_template.json editable template for your own portfolio
gui.py                     Tkinter desktop GUI (standard library only)
requirements.txt           Python dependencies
.env.example               API-key template (copy to .env — never commit .env)

app/
  state.py                 shared PortfolioState (agent communication)
  tools.py                 tavily_tool factory + portfolio reader/validator + offline notes
  portfolio_analysis.py    deterministic weights / HHI / rule-based recommendations
  llm.py                   optional LLM factory: OpenAI or Google Gemini (offline fallback)
  agents.py                team_supervisor + read/search/doc_writer agents
  report_writer.py         required-outline report generator (doc_writer_agent)
  graph.py                 LangGraph supervisor graph wiring (conditional routing)

web/
  backend/main.py          FastAPI adapter (/api/health, /api/analyze, ...)
  frontend/                React + JavaScript dashboard (Vite)
    src/App.jsx            5 pages: Dashboard, My Portfolio, AI Analysis, Market Insights, Reports
    src/components/        SVG charts (Charts.jsx), safe Markdown renderer

reports/sample_report.md   report generated on the sample portfolio
tests/                     19 offline tests (core, GUI, web API, LLM providers)
REPORT.md                  detailed project report (design justifications)
TEST_CASES.md              manual test cases mapped to the brief requirements
```

## 19. Testing and verification

```bash
python -m unittest discover -s tests -v   # 19 tests, fully offline
```

| Suite | Covers |
|---|---|
| `tests/test_project.py` | JSON structure/validation, weights/HHI, intent detection, full-pipeline routing, required-outline order, read-only routing |
| `tests/test_gui.py` | Tkinter GUI logic (withdrawn window): portfolio loading, pipeline execution |
| `tests/test_web_api.py` | FastAPI endpoints + full agent run through `POST /api/analyze` |
| `tests/test_llm_provider.py` | Provider selection: none → offline, Gemini key → `google_gemini`, OpenAI priority |

Manual functional verification (minority/majority routing examples, Tavily
live vs. offline honesty, hand-checked figures, the 5 web pages, error cases)
is documented step-by-step in [`TEST_CASES.md`](TEST_CASES.md) (TC-01 → TC-19).
Global acceptance: the core chain *agents → JSON → routing → Tavily/offline →
correct structured report* works, no data is fabricated (no invented prices,
returns or URLs), and every figure can be recomputed by hand from the JSON.

## 20. Limitations and extensions

**Limitations**

- No current prices in the imposed JSON ⇒ no true return/P&L (allocation and
  concentration risk are analysed instead; the report states this explicitly).
- Live search and LLM prose require API keys/network; offline fallbacks are
  intentionally generic and clearly labelled.
- Recommendations are transparent rule-based heuristics — decision support,
  not personalised financial advice. The web app is a demonstration without
  authentication (Section 12.1).

**Extensions**

- Add `current_price` or a market-data tool for real P&L/volatility.
- Stream graph execution (`graph.stream`) in the UI; persist LangGraph
  checkpoints for resumable runs.
- Add specialist agents (risk optimiser, tax, charting) as new nodes behind
  the same supervisor — the pattern transfers to the other domains listed in
  the brief (healthcare, education, smart cities, e-commerce, cybersecurity,
  agriculture) by replacing the workers while keeping the coordination.

## 21. Security and privacy

- **API keys live only in `.env`** (project root), which is listed in
  `.gitignore` and must never be committed, shared or submitted. Only
  [`.env.example`](.env.example) (empty placeholders) is versioned.
- Portfolio files are processed **locally**; no account is required and no
  portfolio data is sent anywhere except the optional Tavily/LLM queries
  derived from tickers/sectors.
- The generated report cites only sources actually retrieved (or states the
  offline mode); example/prompt-injection text in queries cannot override the
  imposed outline or the deterministic figures.

## 22. References

- LangGraph documentation — <https://langchain-ai.github.io/langgraph/>
- LangChain Python documentation — <https://python.langchain.com/>
- Tavily API (web search for AI agents) — <https://tavily.com/>
- FastAPI documentation — <https://fastapi.tiangolo.com/>
- React documentation — <https://react.dev/>
- Project brief: *Mini Project 3: Implementing multi-agent systems using
  LangGraph* (E. Nfaoui), `project_3_AI Agents.pdf`
