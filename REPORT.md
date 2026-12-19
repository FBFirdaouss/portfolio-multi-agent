# Mini Project 3 — Implementing Multi-Agent Systems Using LangGraph

## Multi-Agent Investment Portfolio Analysis System

| | |
|---|---|
| Student name | ______________________ |
| Group / Class | ______________________ |
| Module | ______________________ |
| Instructor | E. Nfaoui |
| Academic year | 2026/2027 |

---

## Table of Contents

1. Introduction
2. Problem Statement and Objectives
3. Theoretical Background: Why LangGraph?
4. System Architecture
5. The Agents: Roles, Inputs, Outputs and Tools
6. Communication and Coordination Mechanism
7. Decision-Making Strategy of the Supervisor
8. Tools: Tavily Search and the Portfolio Reader
9. Deterministic Financial Analysis (Why the LLM Does Not Do the Maths)
10. The Generated Report and the Required Outline
11. Implementation Structure
12. Experiment: Running the System on the Sample Portfolio
13. Discussion: Benefits, Limitations and Extensions
14. Conclusion
15. References
16. Appendix: How to Run the Project

---

## 1. Introduction

Managing an investment portfolio is a complex, information-intensive task. An investor must simultaneously follow market trends, track the performance of each asset, and monitor concentration and risk exposure. Doing this manually requires reading large amounts of financial data and news, which is exactly the weakness identified in the project brief: individual investors and financial advisors struggle to analyse vast amounts of financial data in order to make informed decisions.

This project implements an **application composed of a team of intelligent agents** that automates this work. The user provides (a) a portfolio described as a JSON file and (b) a natural-language request. A **supervisor agent** coordinates three specialised agents — one that reads the portfolio, one that searches the web for market context, and one that writes the final report — and the system automatically produces a **comprehensive, structured report** that helps the user optimise the portfolio for better returns or lower risk.

The system is built with **LangGraph**, the graph-based orchestration extension of the LangChain ecosystem, following the supervisor multi-agent pattern prescribed by the brief.

## 2. Problem Statement and Objectives

**Problem.** Portfolio analysis joins three different kinds of work — structured data processing (JSON holdings), open-web information retrieval (market news and outlook), and document generation (a structured report) — and a single monolithic prompt/LLM call performs all three poorly and unauditably: it tends to miscalculate weights, mix stale knowledge with current events, and skip required report sections.

**Objectives.**

1. Implement a multi-agent system in LangGraph with the exact architecture required by the brief: `team_supervisor`, `search_agent`, `read_portfolio_agent`, `doc_writer_agent`.
2. Equip `search_agent` with the pre-built LangChain **`tavily_tool`** (Tavily API) for retrieving relevant websites.
3. Assume the portfolio is a JSON file with the structure imposed by the brief (`symbol`, `sector`, `quantity`, `purchase_price`, `total_invested`, `purchase_date`).
4. Make `doc_writer_agent` produce a detailed report following the imposed outline (market landscape introduction, portfolio overview, investment strategy, performance analysis, recommendations, conclusion, references).
5. Demonstrate, as required for any multi-agent application: the role and interaction of the agents, the communication/coordination mechanism, the decision-making strategy, and the practical benefits of the architecture.

## 3. Theoretical Background: Why LangGraph?

A plain LangChain chain is a fixed, linear pipeline: step 1 → step 2 → step 3. That is insufficient here for two reasons:

- **The workflow is not fixed.** Depending on the user's query ("read my portfolio" vs. "analyse my portfolio and write a report"), different agents must run, in an order decided at runtime.
- **Coordination must be inspectable.** A supervisor must repeatedly look at what has already been done and decide the next step.

LangGraph models an application as a **cyclic directed graph** whose nodes are agents/tools and whose edges are normal or *conditional* (routing) transitions, operating on a shared **state** object. This directly provides runtime routing, loops back to a coordinator, and a full execution trace. We therefore adopt the well-known **supervisor pattern**: one supervisor node routes work; worker nodes execute one specialised job and always return control to the supervisor.

Alternatives considered and rejected:

| Alternative | Why not chosen |
|---|---|
| One single LLM prompt doing everything | No separation of concerns; arithmetic and web retrieval are unreliable/unverifiable; hard to test each function. |
| Fixed LangChain sequential chain | Cannot adapt the agent order to the query; no loop back to a coordinator. |
| Agents calling each other directly (peer-to-peer) | Tight coupling, difficult to trace and to guarantee the required report structure. |
| **LangGraph supervisor graph (chosen)** | Runtime conditional routing, single auditable coordination point, shared typed state, built-in execution visibility — and it is the architecture explicitly required by the brief. |

## 4. System Architecture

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

All communication passes through a single shared state (`PortfolioState`, `app/state.py`):

| State field | Written by | Meaning |
|---|---|---|
| `user_query`, `portfolio_path` | user / `main.py` | inputs |
| `portfolio_data`, `portfolio_analysis` | `read_portfolio_agent` | validated holdings + computed metrics |
| `search_queries`, `search_results`, `search_mode` | `search_agent` | Tavily queries, evidence, live/offline mode |
| `report` | `doc_writer_agent` | final Markdown report |
| `next_agent`, `supervision_notes` | `team_supervisor` | routing decision + auditable trace |
| `completed_steps`, `errors` | all agents | execution trace / failure reporting |

## 5. The Agents: Roles, Inputs, Outputs and Tools

| Agent | Role (per the brief) | Inputs | Outputs | Tools / logic |
|---|---|---|---|---|
| `team_supervisor` | Oversees and orchestrates the three agents; calls them depending on the user's query | Shared state (what is already done) | `next_agent` ∈ {`read_portfolio_agent`, `search_agent`, `doc_writer_agent`, `FINISH`} | Priority routing rules; optional validated LLM suggestion |
| `read_portfolio_agent` | Specialised in reading portfolios from provided paths | `portfolio_path` | `portfolio_data`, `portfolio_analysis` | Portfolio reader tool with strict JSON validation + deterministic analysis |
| `search_agent` | Specialised in retrieving relevant websites to answer the user's questions | `user_query`, top holdings/sectors from the analysis | `search_queries`, `search_results`, `search_mode` | **`tavily_tool`** (pre-built LangChain Tavily tool) |
| `doc_writer_agent` | Specialised in writing detailed reports with the imposed structured outline | Analysis + search evidence | `report` (Markdown) | Structured report generator; optional LLM prose polish of the introduction only |

Each agent is a LangGraph node (`state -> partial state update`). Workers never call each other: they update their own fields and return control to the supervisor. This keeps every agent independently testable and replaceable.

## 6. Communication and Coordination Mechanism

- **Shared state as the only channel.** Agents communicate exclusively by reading/writing `PortfolioState` fields (Section 4). There are no hidden globals and no direct agent-to-agent calls.
- **Cyclic supervisor loop.** `START → team_supervisor → (conditional edge) → worker → team_supervisor → … → END`. After each worker finishes, the supervisor re-inspects the updated state and decides what is still missing.
- **Traceability.** Reducers on `completed_steps` and `supervision_notes` *append* instead of overwriting, so the full routing history is preserved and printed by `main.py`:
  `supervisor:read_portfolio_agent → read_portfolio_agent → supervisor:search_agent → search_agent → supervisor:doc_writer_agent → doc_writer_agent → supervisor:FINISH`.
- **Failure safety.** If a worker reports an error (e.g. invalid JSON), the supervisor immediately routes to `FINISH` instead of retrying the failing worker forever. Errors are surfaced to the user, never hidden behind invented data.

## 7. Decision-Making Strategy of the Supervisor

The supervisor first **detects the user's intents** from the query (portfolio reading / market search / report writing). A generic request such as *"Analyse my portfolio, check the market outlook and write a report"* activates all three; a report request implicitly needs portfolio data and market context; a narrow request such as *"Read my portfolio holdings"* runs only the reader.

It then applies a **deterministic priority order** — the next worker is the first needed step whose output is still missing in the state:

| Priority | Condition on the state | Decision |
|---|---|---|
| 1 | Portfolio needed but `portfolio_data` is empty | `read_portfolio_agent` |
| 2 | Search needed but `search_results` is empty | `search_agent` |
| 3 | Report needed but `report` is empty | `doc_writer_agent` |
| 4 | Nothing needed is missing, or an error occurred | `FINISH` |

*Justification.* Portfolio data must come first because the search queries are built from the actual top holdings/sectors, and the report needs both previous outputs. This order guarantees progress (no loops) and makes every decision explainable to the user.

*Role of the LLM.* When an `OPENAI_API_KEY` is configured, the supervisor may also ask the LLM which agent should run next — but the suggestion is accepted **only if it matches the validated rule-based decision**. The LLM therefore assists without ever being able to break the workflow, loop forever, or skip a required agent. Without a key, the identical deterministic strategy runs (offline classroom mode).

## 8. Tools: Tavily Search and the Portfolio Reader

### 8.1 `tavily_tool` (search_agent)

The brief requires the pre-built LangChain tool for the **Tavily API**. Tavily is a search API designed for AI agents: instead of raw HTML, it returns clean, query-relevant results (`title`, `url`, `content`) ranked for the question — exactly the evidence a research agent must cite. We use the official integration (`langchain_tavily`, current `TavilySearch` class, with fallback to the legacy `TavilySearchResults` name used in older tutorials) rather than hand-written HTTP calls, as the brief prescribes.

`search_agent` builds evidence-based queries — the user's own query plus one per top holding (`"NVDA stock market outlook news"`) and per top sector (`"Technology sector market trends outlook"`) — invokes the tool **per query**, normalises the output shape (list/dict/object variants across versions), and de-duplicates results by URL for a clean References section.

*Offline fallback (justified).* If no `TAVILY_API_KEY` is configured, live search is impossible and inventing sources would be academically dishonest. The agent then returns clearly labelled offline sector-context notes with **empty URLs**, sets `search_mode = "offline_fallback"`, and the report states this explicitly in References. The full pipeline remains demonstrable offline, and adding a key in `.env` switches the same code path to live, dated sources with no change to the agents or graph.

### 8.2 Portfolio reader tool (read_portfolio_agent)

`read_portfolio_file` reads the JSON from the provided path and **validates** every holding against the brief's structure (all six fields present, positive numeric `quantity`/`purchase_price`/`total_invested`, non-empty list). Failure is fast and explicit (file, holding and field named) because a financial report built on silently malformed data would be dangerous.

## 9. Deterministic Financial Analysis (Why the LLM Does Not Do the Maths)

All figures in the report are computed in plain Python (`app/portfolio_analysis.py`), never by the LLM. LLMs are unreliable at arithmetic and may hallucinate numbers; a financial report must be reproducible and auditable. The LLM (when present) only helps with routing suggestions and polishing the market-introduction prose *around* exact figures.

Metrics computed from the JSON fields only:

- **Holding weight:** `w_i = total_invested_i / Σ total_invested`
- **Sector weight:** sum of holding weights per sector
- **Concentration (HHI):** `HHI = Σ (sector_weight)²` ∈ [0, 1]; ≥ 0.25 = highly concentrated, ≥ 0.15 = moderately concentrated, otherwise well diversified
- **Weighted-average holding period** from `purchase_date`
- **Rule-based recommendations** with explicit, printed thresholds (sector > 50%, single position > 30%, HHI ≥ 0.25, fewer than 4 sectors, missing defensive sleeve), so a reviewer can audit *why* each recommendation was made.

**Known limitation, stated in the report:** the imposed JSON has purchase prices but no current prices, so true returns/P&L cannot be computed from it and none is invented. Performance risk is assessed through allocation/concentration and holding-period exposure, enriched by web context. Extending the JSON with a `current_price` field would let the same deterministic module compute unrealised P&L without any LLM involvement.

## 10. The Generated Report and the Required Outline

`doc_writer_agent` renders the report (`app/report_writer.py`) with the brief's exact section titles, in the brief's order — a property enforced by an automated test:

1. **Introduction on market landscape** — how the agents produced the report + key retrieved evidence
2. **Portfolio Overview** — totals, holdings table, sector allocation, diversification
3. **Investment Strategy** — strategy implied by the allocation (e.g. buy-and-hold concentration), matched to the user's goal
4. **Performance Analysis** — concentration/holding-period risk assessment + explicit data limitation
5. **Recommendations** — prioritised, threshold-justified actions
6. **Conclusion** — auditable summary of findings
7. **References** — portfolio file, live Tavily sources (or explicit offline-mode statement), framework documentation

*Compliance note:* when an LLM is configured it may polish only the introduction paragraph, and only from the retrieved evidence (prompt forbids inventing prices/dates/URLs). The outline, headings order and every figure remain deterministic regardless.

## 11. Implementation Structure

```text
project_3_AI_Agents/
├── REPORT.md                  # this report
├── README.md                  # short run instructions
├── main.py                    # CLI entry point (loads .env, runs the graph, writes the report)
├── portfolio.json             # sample portfolio (brief structure; first holding = brief's AAPL example)
├── requirements.txt
├── .env.example               # optional TAVILY_API_KEY / OPENAI_API_KEY template
├── app/
│   ├── state.py               # shared PortfolioState (agent communication)
│   ├── tools.py               # tavily_tool factory + portfolio reader/validator + offline notes
│   ├── portfolio_analysis.py  # deterministic weights / HHI / recommendations
│   ├── llm.py                 # optional LLM factory: OpenAI or Google Gemini (offline fallback)
│   ├── agents.py              # team_supervisor + the 3 worker agents
│   ├── report_writer.py       # doc_writer_agent: required-outline report generator
│   └── graph.py               # LangGraph wiring (supervisor conditional routing, cycles)
├── gui.py                     # optional Tkinter desktop GUI (standard library only)
├── web/                       # web application (demonstration mode, no authentication)
│   ├── backend/main.py        # FastAPI adapter around the LangGraph system (/api/*)
│   └── frontend/              # React + JavaScript dashboard (Vite)
│       └── src/               # App.jsx (5 pages), components/Charts.jsx, MarkdownReport.jsx
├── reports/
│   └── sample_report.md       # report generated by the system on the sample portfolio
└── tests/
    ├── test_project.py        # core: JSON structure, routing, outline order
    ├── test_gui.py            # Tkinter GUI logic (withdrawn window)
    └── test_web_api.py        # FastAPI endpoints + full agent run via HTTP
```

All code comments are in English, and each module documents *why* its design choice was made.

## 12. Experiment: Running the System on the Sample Portfolio

Command:

```bash
python main.py --portfolio portfolio.json \
  --query "Analyse my portfolio, check the market outlook and write a report with recommendations to lower risk" \
  --output reports/sample_report.md
```

Observed routing trace (offline deterministic mode — no API keys configured):

```text
supervisor:read_portfolio_agent -> read_portfolio_agent
  -> supervisor:search_agent -> search_agent
  -> supervisor:doc_writer_agent -> doc_writer_agent
  -> supervisor:FINISH
```

Key computed results for the sample portfolio (8 holdings, 5 sectors):

| Metric | Value |
|---|---|
| Total invested capital | $61,464.61 |
| Largest sector | Technology — 74.6% |
| Largest position | NVDA — 35.2% ($21,609.00) |
| Diversification (HHI) | 0.57 — Highly concentrated |
| Weighted-average holding period | 4.44 years |

The system therefore triggered its transparent rules and recommended, in priority order: (1) reduce the Technology concentration (> 50% threshold), (2) review the oversized NVDA position (> 30% threshold), and (3) prioritise rebalancing to lower the HHI (≥ 0.25) before seeking additional return. The full generated report is available in `reports/sample_report.md`, and all 14 automated tests pass (`python -m unittest discover -s tests`): JSON structure/validation, weight/HHI computation, intent detection, full-pipeline routing, required-outline order, read-only query routing, Tkinter GUI logic, and the FastAPI web endpoints (health, sample, validation, full agent run through `POST /api/analyze`).

## 13. Discussion: Benefits, Limitations and Extensions

**Practical benefits of the multi-agent architecture.**

- *Separation of concerns:* reading, searching and writing are independent, testable units; the reader can be swapped for a database/API without touching the writer.
- *Auditability:* every figure is deterministic and traceable to the JSON; every web claim is traceable to a Tavily result (or explicitly labelled offline); every routing decision is logged in the state trace.
- *Adaptability:* the same graph answers a portfolio question, a market question, or produces a full report, depending on the query.
- *Extensibility:* adding a risk agent, a tax agent, or a charting tool means adding one node and one supervisor route — the pattern scales to the other domains listed in the brief (healthcare, education, smart cities, e-commerce, cybersecurity, agriculture) by replacing the workers while keeping the supervisor coordination mechanism.

**Limitations.**

- No current prices in the imposed JSON ⇒ no true return/P&L (see Section 9); the report states this rather than fabricating performance.
- Live search and LLM prose require API keys/network; the offline fallback is intentionally generic (no dated sources) until keys are provided.
- Recommendations are rule-based heuristics over allocation — decision support, not personalised financial advice.

**Extensions.** Add `current_price` (or a market-data tool) for real P&L and volatility; stream graph execution (`graph.stream`) for a live UI; add a dedicated risk/optimisation agent that proposes target weights; persist checkpoints with LangGraph's checkpointer for resumable long-running analyses.

## 14. Conclusion

This project delivers exactly the system required by the brief: a LangGraph multi-agent application with a `team_supervisor` orchestrating a `read_portfolio_agent`, a Tavily-equipped `search_agent`, and a `doc_writer_agent`, operating on a JSON portfolio and producing a detailed report in the imposed outline. Beyond compliance, the design choices — shared-state communication with a full routing trace, validated supervisor decision-making, deterministic financial mathematics separated from LLM language generation, and honest offline fallbacks — make the system auditable, testable and demonstrable in a classroom without API keys, while remaining a genuine LLM multi-agent system when keys are configured.

## 15. References

- LangGraph documentation — https://langchain-ai.github.io/langgraph/
- LangChain Python documentation — https://python.langchain.com/
- Tavily API (web search for AI agents) — https://tavily.com/
- Project brief: *Mini Project 3: Implementing multi-agent systems using LangGraph* (E. Nfaoui), `project_3_AI Agents.pdf`

## 16. Appendix: How to Run the Project

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) configure live search / LLM — copy .env.example to .env
#    TAVILY_API_KEY=...        enables live web search in search_agent
#    OPENAI_API_KEY=...        enables LLM routing suggestions + prose polish
#    Without keys the project still runs fully offline.

# 3. Run the full pipeline (generates reports/sample_report.md by default)
python main.py --portfolio portfolio.json \
  --query "Analyse my portfolio, check the market outlook and write a report with recommendations to lower risk" \
  --output reports/sample_report.md

# 4. Run the offline test suite
python -m unittest discover -s tests -v

# 5. (Optional) desktop GUI — Python standard library only, nothing to install
python gui.py
```

### Web application (React + FastAPI)

An optional modern web dashboard (FinTech theme: navy sidebar, emerald accents,
white cards on light grey, readable slate text) exposes the same agents through
a browser. It is a **demonstration application without authentication**: the user
imports `portfolio.json` directly, with no account — adding users later would only
concern the FastAPI layer, not the agents. The frontend is React + JavaScript
(Vite), with charts drawn as lightweight SVG (no heavy chart dependency) and the
backend is Python + FastAPI wrapping the unchanged LangGraph system (`/api/health`,
`/api/sample-portfolio`, `/api/portfolio/validate`, `/api/portfolio/upload`,
`/api/analyze`). Its five pages are: **Dashboard** (totals, KPIs, sector donut/bar
charts), **My Portfolio** (JSON import, holdings table, add/remove holdings),
**AI Analysis** (query + the four agent cards with live status + supervisor trace),
**Market Insights** (Search Agent evidence, queries and sources, with an explicit
offline-mode banner when no Tavily key is set), and **Reports** (the structured
report with Markdown download and PDF export via print).

```bash
# Terminal 1 — backend (from the project root)
pip install -r requirements.txt
python -m uvicorn backend.main:app --app-dir web --port 8000

# Terminal 2 — frontend
cd web/frontend
npm install
npm run dev
# then open http://localhost:5173
```
