# Manual Test Cases — Verification Against the Professor's Requirements

Mini Project 3: Implementing multi-agent systems using LangGraph (Portfolio domain)

**How to use this document:** for each case, follow the *Procedure* exactly, then compare
with the *Expected result*. A case passes only if the observed behaviour matches the
expected result. "Status" below records the author's verification on Windows /
Python 3.14 (CLI, API tests, web build + live HTTP checks, GUI launch). Re-run the
manual UI cases (TC-14 to TC-17) before the defence.

Prerequisites: project installed (`pip install -r requirements.txt`,
`cd web/frontend && npm install`). Start the backend and frontend where indicated.

---

## A. Architecture imposed by the brief (1 supervisor + 3 agents)

| ID | Professor requirement | Procedure | Expected result | Status |
|---|---|---|---|---|
| TC-01 | `team_supervisor` + `read_portfolio_agent` + `search_agent` + `doc_writer_agent` exist | `GET http://127.0.0.1:8000/api/health` (backend running) | `agents` lists exactly the 4 names; `status: ok` | ✅ Verified |
| TC-02 | Supervisor orchestrates and calls agents **depending on the user's query** | CLI, three queries (TC-06/07/08 below) | Different agent sequences per query, always starting/ending with the supervisor | ✅ Verified |
| TC-03 | Agents communicate and return control (coordination visible) | CLI full query; read the printed routing trace | Trace: `supervisor:read_portfolio_agent → read_portfolio_agent → supervisor:search_agent → search_agent → supervisor:doc_writer_agent → doc_writer_agent → supervisor:FINISH` | ✅ Verified |

## B. `read_portfolio_agent` — reading portfolios from provided paths

| ID | Requirement | Procedure | Expected result | Status |
|---|---|---|---|---|
| TC-04 | Reads the JSON structure imposed by the brief (`symbol, sector, quantity, purchase_price, total_invested, purchase_date`) | CLI: `python main.py --portfolio portfolio.json --query "Read my portfolio holdings"` | Holdings loaded; summary shows Total invested **$61,464.61**, 8 holdings, 5 sectors; first holding is the brief's AAPL example | ✅ Verified |
| TC-05 | Robustness: invalid input must be rejected, never silently invented | (a) `--portfolio does_not_exist.json` (b) a JSON holding missing `sector` (c) `quantity: -3` | Clear error naming the file / holding / field; no report is fabricated; in the web API these return HTTP 422 | ✅ Verified (API) / ⚠️ manual check CLI message |

## C. Supervisor decision-making (routing by query intent)

| ID | Requirement | Procedure | Expected result | Status |
|---|---|---|---|---|
| TC-06 | Read-only request | CLI query: `Read my portfolio holdings` | Only `read_portfolio_agent` runs, then `FINISH`; summary printed, **no report file** created | ✅ Verified |
| TC-07 | Market/search request | CLI query: `Check the market outlook for my technology holdings` | `read_portfolio_agent → search_agent → FINISH`; no report | ✅ Verified |
| TC-08 | Full analysis request | CLI query: `Analyse my portfolio, check the market outlook and write a report with recommendations to lower risk` | All 3 workers run in order; report written to the `--output` path | ✅ Verified |

## D. `search_agent` + `tavily_tool`

| ID | Requirement | Procedure | Expected result | Status |
|---|---|---|---|---|
| TC-09 | Uses the pre-built LangChain `tavily_tool` when a key is configured | Put `TAVILY_API_KEY=tvly-…` in `.env`, restart backend/CLI, run the full query (TC-08) | Console: `Tavily live: True`; report header: `Web-search mode: tavily_live`; *References* contains **real URLs**; web sidebar badge = **LIVE** | ✅ Verified (live run: `tavily_live`, Gemini LLM also active) |
| TC-10 | Honest behaviour without a key (no fake sources) | Leave `TAVILY_API_KEY` empty, run TC-08 | `Tavily live: False`, `search_mode: offline_fallback`; Market Insights shows the offline banner; **no invented URLs** anywhere in References | ✅ Verified |
| TC-11 | Queries are built from the actual portfolio | Web: AI Analysis page → run → *Market Insights* → "Queries sent to Tavily" | Queries mention the real top holdings/sectors (e.g. `NVDA stock market outlook news`, `Technology sector market trends outlook`) | ✅ Verified (offline queries generated) |

## E. `doc_writer_agent` — report with the imposed outline

| ID | Requirement | Procedure | Expected result | Status |
|---|---|---|---|---|
| TC-12 | Exact outline, in order | Open `reports/report.md` (or `reports/sample_report.md`) and check headings | 1 Introduction on market landscape · 2 Portfolio Overview · 3 Investment Strategy · 4 Performance Analysis · 5 Recommendations · 6 Conclusion · 7 References — in this order, no missing/extra section | ✅ Verified |
| TC-13 | Report content is correct and complete | Read the generated report | Holdings table (all 8, sorted by invested amount), sector allocation (Technology 74.6 %, Healthcare 7.4 %, Energy 6.4 %, Bonds 5.9 %, Finance 5.8 %), HHI = 0.57 "Highly concentrated", prioritised recommendations (reduce Technology > 50 %; review NVDA 35.2 % > 30 %; rebalance HHI ≥ 0.25); the no-current-prices limitation is stated, no fake return is shown | ✅ Verified |

## F. Deterministic calculations (auditable numbers)

| ID | Requirement | Procedure | Expected result | Status |
|---|---|---|---|---|
| TC-14 | Figures in the report are correct (not LLM-invented) | Hand-check: AAPL `13 × 1202.57 = 15633.41`; sum all `total_invested` in `portfolio.json`; Technology share = (AAPL+MSFT+NVDA+AMZN)/total | AAPL = $15,633.41; total = **$61,464.61**; Technology ≈ **74.6 %** — identical to the report/Dashboard KPIs | ✅ Verified |

## G. Web application (5 pages, demo scenario of the brief)

| ID | Requirement | Procedure | Expected result | Status |
|---|---|---|---|---|
| TC-15 | Dashboard: totals + sector chart | Backend + frontend running → open `http://localhost:5173` → *Dashboard* | KPI cards (total invested, holdings, sectors, HHI, top holding, avg. holding) + donut and bars matching TC-14 | ✅ Verified (live HTTP + build) / ⚠️ visual check |
| TC-16 | My Portfolio: import JSON, add & remove holdings | *My Portfolio* → import a JSON file → add a holding via the form → remove a row | Table updates; KPIs/weights recomputed by the backend; invalid JSON shows a clear error, portfolio unchanged | ⚠️ Manual check before defence |
| TC-17 | AI Analysis + Market Insights + Reports pages | *AI Analysis* → Example 1 → **Analyze My Portfolio** → open *Market Insights*, then *Reports* → Download (.md) / Export PDF | 4 agent cards turn "Completed"; trace lists supervisor decisions; Insights shows sources (or offline banner); Reports shows the TC-12 outline; download works; print/PDF shows only the report | ⚠️ Manual check before defence |

## H. Desktop GUI & offline reproducibility

| ID | Requirement | Procedure | Expected result | Status |
|---|---|---|---|---|
| TC-18 | Tkinter GUI visualises the work | `python gui.py` → *Portfolio Overview* tab → *Run Agents* tab → Run → *Save report…* | Window opens; table + donut/bar charts of the sample; run shows the supervisor trace; report tab fills and saves to the chosen `.md` file | ✅ Verified (launch + logic) |
| TC-19 | Whole system demonstrable without any API key | Empty `TAVILY_API_KEY`/`OPENAI_API_KEY`, run TC-08 + `python -m unittest discover -s tests` | Full pipeline + report still produced (offline fallback); test suite ends with `OK` (14 tests) | ✅ Verified |

---

### Global acceptance criteria (all must hold)

1. TC-01 → TC-04 → TC-08 → TC-12 → TC-13 pass (the professor's core chain: agents → JSON → routing → Tavily/offline → correct structured report).
2. No fabricated data anywhere: no invented prices, returns or URLs (TC-10, TC-13).
3. Every number in the report/Dashboard can be recomputed by hand from `portfolio.json` (TC-14).
4. The same portfolio + query always produces the same figures and routing (deterministic mode).
