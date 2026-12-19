import React, { useEffect, useState } from "react";
import { api } from "./api.js";
import { BarChart, DonutChart } from "./components/Charts.jsx";
import MarkdownReport from "./components/MarkdownReport.jsx";

const PAGES = [
  { id: "dashboard", label: "Dashboard", icon: "▦" },
  { id: "portfolio", label: "My Portfolio", icon: "▤" },
  { id: "analysis", label: "AI Analysis", icon: "✦" },
  { id: "insights", label: "Market Insights", icon: "◈" },
  { id: "reports", label: "Reports", icon: "▥" },
];

const AGENTS = [
  { id: "team_supervisor", name: "Supervisor Agent", desc: "Orchestrates the team and routes each task from the shared state." },
  { id: "read_portfolio_agent", name: "Read Portfolio Agent", desc: "Reads and validates the JSON portfolio, computes allocation metrics." },
  { id: "search_agent", name: "Search Agent", desc: "Retrieves market context for the held assets with tavily_tool." },
  { id: "doc_writer_agent", name: "Writer Agent", desc: "Writes the detailed report with the required structured outline." },
];

const EXAMPLE_QUERIES = [
  "Analyse my portfolio, check the market outlook and write a report with recommendations to lower risk",
  "Read my portfolio holdings",
  "Check the market outlook for my technology holdings",
];

const money = (v) =>
  Number(v || 0).toLocaleString("en-US", { style: "currency", currency: "USD" });

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function App() {
  const [page, setPage] = useState("dashboard");
  const [health, setHealth] = useState(null);
  const [portfolio, setPortfolio] = useState([]);
  const [analysis, setAnalysis] = useState(null);
  const [query, setQuery] = useState(EXAMPLE_QUERIES[0]);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null); // last /api/analyze response
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState({
    symbol: "", sector: "Technology", quantity: "", purchase_price: "", purchase_date: todayIso(),
  });

  // Initial load: backend health + sample portfolio (instant dashboard demo).
  useEffect(() => {
    api.health().then(setHealth).catch((e) => setError(`Backend unreachable: ${e.message}`));
    api.samplePortfolio()
      .then((data) => { setPortfolio(data.portfolio); setAnalysis(data.analysis); })
      .catch((e) => setError(`Could not load the sample portfolio: ${e.message}`));
  }, []);

  async function applyPortfolio(next, message) {
    setError(""); setNotice("");
    setPortfolio(next);
    if (!next.length) { setAnalysis(null); return; }
    try {
      const data = await api.validatePortfolio(next);
      setAnalysis(data.analysis);
      if (message) setNotice(message);
    } catch (e) {
      setError(`Invalid portfolio: ${e.message}`);
    }
  }

  async function onImportFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError(""); setNotice("");
    try {
      const parsed = JSON.parse(await file.text());
      if (!Array.isArray(parsed)) throw new Error("The JSON file must contain a list of holdings.");
      await applyPortfolio(parsed, `Imported ${parsed.length} holding(s) from "${file.name}".`);
    } catch (e) {
      setError(`Import failed: ${e.message}`);
    }
  }

  async function onAddHolding(e) {
    e.preventDefault();
    const quantity = Number(form.quantity);
    const price = Number(form.purchase_price);
    if (!form.symbol.trim() || !(quantity > 0) || !(price > 0)) {
      setError("Please enter a symbol and positive quantity / purchase price.");
      return;
    }
    const holding = {
      symbol: form.symbol.trim().toUpperCase(),
      sector: form.sector.trim() || "Other",
      quantity,
      purchase_price: price,
      total_invested: Math.round(quantity * price * 100) / 100,
      purchase_date: form.purchase_date || todayIso(),
    };
    await applyPortfolio([...portfolio, holding], `${holding.symbol} added to the portfolio.`);
    setForm({ symbol: "", sector: "Technology", quantity: "", purchase_price: "", purchase_date: todayIso() });
  }

  async function onDeleteHolding(index) {
    const removed = portfolio[index];
    await applyPortfolio(
      portfolio.filter((_, i) => i !== index),
      removed ? `${removed.symbol} removed from the portfolio.` : ""
    );
  }

  async function onAnalyze() {
    setError(""); setNotice(""); setRunning(true);
    try {
      const data = await api.analyze(query, portfolio);
      setResult(data);
      if (data.analysis) setAnalysis(data.analysis);
      if (data.portfolio) setPortfolio(data.portfolio);
      (data.errors || []).length
        ? setError(data.errors.join(" "))
        : setNotice("Analysis completed — see Market Insights and Reports.");
    } catch (e) {
      setError(`Analysis failed: ${e.message}`);
    } finally {
      setRunning(false);
    }
  }

  function downloadReport() {
    if (!result?.report) return;
    const blob = new Blob([result.report], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "portfolio_report.md"; a.click();
    URL.revokeObjectURL(url);
  }

  const stepsText = (result?.completed_steps || []).join(" ");
  const agentStatus = (id) => {
    // The trace records supervisor decisions as "supervisor:<agent>".
    const done = id === "team_supervisor" ? stepsText.includes("supervisor:") : stepsText.includes(id);
    if (result && done) return { label: "Completed", cls: "done" };
    if (running) return { label: "Running…", cls: "running" };
    return { label: "Waiting", cls: "waiting" };
  };

  return (
    <div className="layout">
      {/* ================= Sidebar ================= */}
      <aside className="sidebar">
        <div className="brand">
          <div className="logo">Portfolio<span>AI</span></div>
          <div className="tagline">Intelligent Investment Portfolio Analysis</div>
        </div>
        {PAGES.map((p) => (
          <button
            key={p.id}
            className={`nav-item ${page === p.id ? "active" : ""}`}
            onClick={() => setPage(p.id)}
          >
            <span className="ico">{p.icon}</span> {p.label}
          </button>
        ))}
        <div className="spacer" />
        <div className="mode-badges">
          <div>
            Tavily live search
            <span className={`badge ${health?.tavily_live ? "on" : "off"}`}>
              {health ? (health.tavily_live ? "LIVE" : "OFFLINE") : "…"}
            </span>
          </div>
          <div>
            LLM assistance
            <span className={`badge ${health?.llm_enabled ? "on" : "off"}`}>
              {health ? (health.llm_enabled ? "ON" : "OFFLINE") : "…"}
            </span>
          </div>
          <div>Demo mode — no account needed,<br />import your portfolio JSON.</div>
        </div>
      </aside>

      {/* ================= Main ================= */}
      <main className="main">
        {error && <div className="alert error">{error}</div>}
        {notice && <div className="alert ok">{notice}</div>}

        {page === "dashboard" && (
          <DashboardPage analysis={analysis} portfolio={portfolio} go={setPage} />
        )}
        {page === "portfolio" && (
          <PortfolioPage
            portfolio={portfolio} analysis={analysis}
            form={form} setForm={setForm}
            onImportFile={onImportFile} onAddHolding={onAddHolding} onDeleteHolding={onDeleteHolding}
            go={setPage}
          />
        )}
        {page === "analysis" && (
          <AnalysisPage
            query={query} setQuery={setQuery} running={running} onAnalyze={onAnalyze}
            agentStatus={agentStatus} result={result} go={setPage}
          />
        )}
        {page === "insights" && <InsightsPage result={result} analysis={analysis} />}
        {page === "reports" && (
          <ReportsPage result={result} downloadReport={downloadReport} go={setPage} />
        )}
      </main>
    </div>
  );
}

/* ============================== Pages ==================================== */

function Kpi({ label, value, sub, tone }) {
  return (
    <div className={`kpi ${tone || ""}`}>
      <div className="label">{label}</div>
      <div className="value">{value}</div>
      {sub && <div className="sub">{sub}</div>}
    </div>
  );
}

function DashboardPage({ analysis, portfolio, go }) {
  if (!analysis) return <p className="muted">Loading portfolio…</p>;
  const top = analysis.top_holding || {};
  return (
    <>
      <h1 className="page-title">Dashboard</h1>
      <p className="page-subtitle">Overview of your invested capital, allocation and concentration risk.</p>

      <div className="kpi-grid">
        <Kpi label="Total invested" value={money(analysis.total_invested)} sub={`${analysis.n_holdings} holdings`} tone="good" />
        <Kpi label="Sectors" value={analysis.n_sectors} sub={`Top sector: ${analysis.top_sector || "-"}`} />
        <Kpi label="Top holding" value={top.symbol || "-"} sub={top.weight_pct != null ? `${top.weight_pct.toFixed(1)}% of capital` : ""} />
        <Kpi label="Diversification (HHI)" value={analysis.hhi?.toFixed(2)} sub={analysis.diversification} tone={analysis.hhi >= 0.25 ? "warn" : "good"} />
        <Kpi label="Avg. holding period" value={`${analysis.weighted_avg_holding_years} yrs`} sub="weighted by invested amount" />
      </div>

      <div className="two-col">
        <section className="card">
          <h3>Allocation by sector</h3>
          <DonutChart weights={analysis.sector_weights_pct} totalLabel={money(analysis.total_invested).replace(".00", "")} />
        </section>
        <section className="card">
          <h3>Sector weights</h3>
          <BarChart weights={analysis.sector_weights_pct} />
        </section>
      </div>

      <section className="card">
        <h3>How to read this dashboard</h3>
        <p>
          The brief's JSON contains purchase prices but no current market prices, so
          "total invested" is the capital allocated — not a live market value — and no
          return is invented. Concentration (HHI) and sector weights are the risk
          indicators computed deterministically by the agents.
        </p>
        <div className="toolbar no-print">
          <button className="btn" onClick={() => go("analysis")}>Analyze My Portfolio →</button>
          <button className="btn secondary" onClick={() => go("portfolio")}>Manage portfolio</button>
        </div>
        <p className="muted">{portfolio.length} holding(s) currently loaded.</p>
      </section>
    </>
  );
}

function PortfolioPage({ portfolio, analysis, form, setForm, onImportFile, onAddHolding, onDeleteHolding, go }) {
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  return (
    <>
      <h1 className="page-title">My Portfolio</h1>
      <p className="page-subtitle">Import a JSON portfolio, review your holdings, add or remove investments.</p>

      <section className="card">
        <h3>Import / sample data</h3>
        <div className="toolbar">
          <label className="btn file-label secondary" htmlFor="portfolio-file">Import portfolio.json…</label>
          <input id="portfolio-file" type="file" accept=".json,application/json" onChange={onImportFile} />
          <span className="muted">Format: list of {"{symbol, sector, quantity, purchase_price, total_invested, purchase_date}"}</span>
        </div>

        <div style={{ overflowX: "auto" }}>
          <table>
            <thead>
              <tr>
                <th>Symbol</th><th>Sector</th><th className="num">Quantity</th>
                <th className="num">Purchase price</th><th className="num">Total invested</th>
                <th className="num">Weight</th><th>Bought on</th><th></th>
              </tr>
            </thead>
            <tbody>
              {(analysis?.holdings || []).map((h, i) => (
                <tr key={`${h.symbol}-${i}`}>
                  <td><strong>{h.symbol}</strong></td>
                  <td>{h.sector}</td>
                  <td className="num">{h.quantity}</td>
                  <td className="num">{money(h.purchase_price)}</td>
                  <td className="num">{money(h.total_invested)}</td>
                  <td className="num">{h.weight_pct.toFixed(1)}%</td>
                  <td>{h.purchase_date}</td>
                  <td>
                    <button className="btn danger" onClick={() => onDeleteHolding(i)}>Remove</button>
                  </td>
                </tr>
              ))}
              {!portfolio.length && (
                <tr><td colSpan="8" className="muted">No holdings — import a JSON file or add one below.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card">
        <h3>Add an investment</h3>
        <form onSubmit={onAddHolding}>
          <div className="form-grid">
            <div>
              <label className="field" htmlFor="f-symbol">Symbol *</label>
              <input id="f-symbol" type="text" placeholder="e.g. AAPL" value={form.symbol} onChange={set("symbol")} />
            </div>
            <div>
              <label className="field" htmlFor="f-sector">Sector</label>
              <input id="f-sector" type="text" list="sectors" value={form.sector} onChange={set("sector")} />
              <datalist id="sectors">
                {["Technology", "Healthcare", "Finance", "Energy", "Consumer", "Bonds / Fixed Income", "Real Estate", "Other"]
                  .map((s) => <option key={s} value={s} />)}
              </datalist>
            </div>
            <div>
              <label className="field" htmlFor="f-qty">Quantity *</label>
              <input id="f-qty" type="number" min="0" step="any" value={form.quantity} onChange={set("quantity")} />
            </div>
            <div>
              <label className="field" htmlFor="f-price">Purchase price ($) *</label>
              <input id="f-price" type="number" min="0" step="any" value={form.purchase_price} onChange={set("purchase_price")} />
            </div>
            <div>
              <label className="field" htmlFor="f-date">Purchase date</label>
              <input id="f-date" type="date" value={form.purchase_date} onChange={set("purchase_date")} />
            </div>
            <button className="btn" type="submit">Add holding</button>
          </div>
        </form>
        <p className="muted" style={{ marginTop: 10 }}>
          Total invested is computed as quantity × purchase price and re-validated by the backend.
        </p>
        <div className="toolbar no-print" style={{ marginTop: 8 }}>
          <button className="btn" onClick={() => go("analysis")}>Analyze My Portfolio →</button>
        </div>
      </section>
    </>
  );
}

function AnalysisPage({ query, setQuery, running, onAnalyze, agentStatus, result, go }) {
  return (
    <>
      <h1 className="page-title">AI Analysis</h1>
      <p className="page-subtitle">The Supervisor Agent routes your query to the specialised agents in real time.</p>

      <section className="card">
        <label className="field" htmlFor="query">Your request to the multi-agent system</label>
        <textarea id="query" value={query} onChange={(e) => setQuery(e.target.value)} />
        <div className="toolbar" style={{ marginTop: 12 }}>
          <button className="btn" onClick={onAnalyze} disabled={running}>
            {running ? "Agents working…" : "Analyze My Portfolio"}
          </button>
          {EXAMPLE_QUERIES.map((q, i) => (
            <button key={i} className="btn secondary" onClick={() => setQuery(q)} disabled={running}>
              Example {i + 1}
            </button>
          ))}
        </div>
        <p className="muted">
          Example 1 = full report · Example 2 = portfolio reading only · Example 3 = market search only.
          Watch the supervisor adapt the agent sequence to each query.
        </p>
      </section>

      <div className="agent-grid">
        {AGENTS.map((agent) => {
          const st = agentStatus(agent.id);
          return (
            <div className="agent-card" key={agent.id}>
              <div className="name">{agent.name}</div>
              <p className="desc">{agent.desc}</p>
              <span className={`status-pill ${st.cls}`}>{st.label}</span>
            </div>
          );
        })}
      </div>

      <section className="card">
        <h3>Supervisor routing trace</h3>
        <div className="trace">
          {!result && !running && "No run yet — click “Analyze My Portfolio”.\nEvery supervisor decision and completed step will appear here."}
          {running && "Running… the Supervisor is routing the agents."}
          {result && [
            ...(result.supervision_notes || []).map((n) => `• ${n}`),
            `Completed steps: ${(result.completed_steps || []).join(" → ")}`,
            `Search mode: ${result.search_mode || "-"}`,
            ...(result.errors?.length ? [`Errors: ${result.errors.join(" ")}`] : []),
          ].join("\n")}
        </div>
        {result?.report && (
          <div className="toolbar no-print" style={{ marginTop: 14 }}>
            <button className="btn" onClick={() => go("reports")}>Open the generated report →</button>
            <button className="btn secondary" onClick={() => go("insights")}>View market insights</button>
          </div>
        )}
      </section>
    </>
  );
}

function InsightsPage({ result, analysis }) {
  const results = result?.search_results || [];
  const live = result?.search_mode === "tavily_live";
  return (
    <>
      <h1 className="page-title">Market Insights</h1>
      <p className="page-subtitle">Evidence collected by the Search Agent (tavily_tool) for your holdings.</p>

      {!result && (
        <section className="card">
          <p>Run an analysis first (AI Analysis page) — the Search Agent's sources will appear here with their links.</p>
        </section>
      )}
      {result && !live && (
        <div className="alert warn">
          <strong>Offline mode:</strong> no <code>TAVILY_API_KEY</code> is configured, so the agent used
          labelled offline sector notes instead of live web sources. Add a Tavily key in <code>.env</code> and
          re-run to populate this page with real, dated articles.
        </div>
      )}
      {result?.search_queries?.length > 0 && (
        <section className="card">
          <h3>Queries sent to Tavily</h3>
          {result.search_queries.map((q, i) => <span className="chip" key={i}>{q}</span>)}
        </section>
      )}
      {results.length > 0 ? (
        results.map((r, i) => (
          <article className="insight-card" key={i}>
            {r.url ? (
              <a href={r.url} target="_blank" rel="noreferrer">{r.title || "Untitled source"}</a>
            ) : (
              <strong>{r.title}</strong>
            )}
            <p>{(r.content || "").slice(0, 420)}</p>
          </article>
        ))
      ) : (
        result && <p className="muted">The Search Agent returned no evidence for this run{analysis ? ` (top sector: ${analysis.top_sector})` : ""}.</p>
      )}
    </>
  );
}

function ReportsPage({ result, downloadReport, go }) {
  return (
    <>
      <h1 className="page-title">Reports</h1>
      <p className="page-subtitle">Detailed report written by the Writer Agent, following the required outline.</p>

      <div className="toolbar no-print">
        <button className="btn" onClick={downloadReport} disabled={!result?.report}>
          Download report (.md)
        </button>
        <button className="btn secondary" onClick={() => window.print()} disabled={!result?.report}>
          Export / Print (PDF)
        </button>
        {!result?.report && (
          <button className="btn secondary" onClick={() => go("analysis")}>Run an analysis first →</button>
        )}
      </div>

      <section className="card">
        {result?.report ? (
          <MarkdownReport markdown={result.report} />
        ) : (
          <p className="muted">
            No report yet. Go to <strong>AI Analysis</strong>, run the full example query, and the
            Writer Agent's report (market landscape, portfolio overview, strategy, performance,
            recommendations, conclusion, references) will be displayed here.
          </p>
        )}
      </section>
    </>
  );
}
