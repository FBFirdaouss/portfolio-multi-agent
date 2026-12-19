"""Graphical user interface (GUI) for the multi-agent portfolio system.

Purpose:
    Visualise the work of the LangGraph multi-agent system without the
    command line: load/browse a portfolio JSON, see its allocation metrics
    and charts, type (or pick) a user query, run the agents, watch the
    supervisor's routing trace, and read/save the generated report.

Technology choice:
    Tkinter + ttk from the Python standard library, on purpose:
      * the professor can open it on any standard Windows Python install
        with NO extra dependency to install (unlike Streamlit/Plotly);
      * charts are drawn with the Tk canvas (donut chart + horizontal bars),
        so the GUI stays dependency-free;
      * all intelligence is reused from the ``app`` package (same graph,
        same agents, same report writer as the CLI in main.py) — the GUI is
        only a presentation layer, it contains no business logic duplication.

Run it with:
    python gui.py
"""

import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

# Make the ``app`` package importable when launched as ``python gui.py``.
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.graph import build_graph                 # noqa: E402
from app.llm import get_llm                        # noqa: E402
from app.portfolio_analysis import analyze_portfolio  # noqa: E402
from app.tools import get_tavily_tool, read_portfolio_file  # noqa: E402
from main import load_env_file                     # noqa: E402 (shared .env loader)

# Colour palette for the charts (colour-blind-friendly enough, prints well).
PALETTE = [
    "#4C78A8", "#F58518", "#54A24B", "#E45756", "#72B7B2",
    "#EECA3B", "#B279A2", "#FF9DA6", "#9D755D", "#BAB0AC",
]

# Example queries (the same three scenarios used in the CLI demo/tests).
EXAMPLE_QUERIES = [
    "Analyse my portfolio, check the market outlook and write a report with recommendations to lower risk",
    "Read my portfolio holdings",
    "Check the market outlook for my technology holdings",
]


class PortfolioApp:
    """Main window: portfolio overview tab, agent-run tab, report tab."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Multi-Agent Portfolio Analysis — LangGraph Supervisor System")
        self.root.geometry("1150x780")
        self.root.minsize(950, 620)

        # --- Optional live services (same detection as the CLI) ----------
        load_env_file(ROOT / ".env")
        self.llm = get_llm()
        self.tavily_tool = get_tavily_tool()
        self.graph = build_graph(llm=self.llm, tavily_tool=self.tavily_tool)

        # --- Mutable GUI state --------------------------------------------
        self.portfolio_path = tk.StringVar(value=str(ROOT / "portfolio.json"))
        self.portfolio_data = []
        self.analysis = {}
        self.last_report = ""
        self.status_var = tk.StringVar(value="Ready.")
        self.mode_var = tk.StringVar(
            value=(
                f"LLM: {'enabled' if self.llm else 'offline fallback'}   |   "
                f"Tavily live search: {'enabled' if self.tavily_tool else 'offline fallback'}"
            )
        )

        self._build_widgets()
        self.load_portfolio(announce=False)

    # ------------------------------------------------------------------
    # Widget construction
    # ------------------------------------------------------------------
    def _build_widgets(self) -> None:
        # Header -----------------------------------------------------------
        header = ttk.Frame(self.root, padding=(12, 10, 12, 4))
        header.pack(fill="x")
        ttk.Label(
            header,
            text="Multi-Agent Investment Portfolio Analysis (LangGraph)",
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            header,
            text="team_supervisor → read_portfolio_agent → search_agent (tavily_tool) → doc_writer_agent",
            foreground="#555555",
        ).pack(anchor="w", pady=(2, 6))
        ttk.Label(header, textvariable=self.mode_var, foreground="#2563eb").pack(anchor="w")

        # Portfolio file controls ------------------------------------------
        controls = ttk.Frame(self.root, padding=(12, 4))
        controls.pack(fill="x")
        ttk.Label(controls, text="Portfolio JSON:").pack(side="left")
        ttk.Entry(controls, textvariable=self.portfolio_path, width=72).pack(side="left", padx=6)
        ttk.Button(controls, text="Browse...", command=self._browse_portfolio).pack(side="left", padx=2)
        ttk.Button(controls, text="Reload", command=lambda: self.load_portfolio()).pack(side="left", padx=2)

        # Tabs --------------------------------------------------------------
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=8)
        self._build_overview_tab()
        self._build_run_tab()
        self._build_report_tab()

        # Status bar ---------------------------------------------------------
        ttk.Label(self.root, textvariable=self.status_var, relief="sunken", anchor="w") \
            .pack(fill="x", side="bottom")

    def _build_overview_tab(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Portfolio Overview")

        # Summary KPI labels (values filled by load_portfolio).
        self.kpi_labels = {}
        kpis = [
            ("Total invested capital", "total_invested"),
            ("Holdings", "n_holdings"),
            ("Sectors", "n_sectors"),
            ("Diversification (HHI)", "diversification"),
            ("Top holding", "top_holding"),
            ("Top sector", "top_sector"),
            ("Weighted-average holding period", "avg_years"),
        ]
        summary = ttk.LabelFrame(tab, text="Summary (computed deterministically — no LLM maths)")
        summary.pack(fill="x", padx=10, pady=8)
        for row, (label, key) in enumerate(kpis):
            ttk.Label(summary, text=f"{label}:", font=("Segoe UI", 10, "bold")) \
                .grid(row=row, column=0, sticky="e", padx=8, pady=2)
            var = tk.StringVar(value="-")
            ttk.Label(summary, textvariable=var).grid(row=row, column=1, sticky="w", padx=8, pady=2)
            self.kpi_labels[key] = var

        # Holdings table -----------------------------------------------------
        table_frame = ttk.LabelFrame(tab, text="Holdings")
        table_frame.pack(fill="both", expand=True, padx=10, pady=4)
        columns = ("Symbol", "Sector", "Quantity", "Purchase price", "Total invested", "Weight %", "Bought on")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=8)
        widths = (80, 190, 80, 130, 140, 90, 110)
        for col, width in zip(columns, widths):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=width, anchor="center")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Charts ---------------------------------------------------------------
        charts = ttk.LabelFrame(tab, text="Allocation by sector")
        charts.pack(fill="x", padx=10, pady=8)
        self.pie_canvas = tk.Canvas(charts, width=560, height=240, bg="white")
        self.pie_canvas.pack(side="left", padx=8, pady=6)
        self.bar_canvas = tk.Canvas(charts, width=520, height=240, bg="white")
        self.bar_canvas.pack(side="left", padx=8, pady=6)

    def _build_run_tab(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Run Agents")

        ttk.Label(tab, text="User query (the supervisor routes the agents from this text):",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=10, pady=(10, 2))

        self.query_var = tk.StringVar(value=EXAMPLE_QUERIES[0])
        query_row = ttk.Frame(tab)
        query_row.pack(fill="x", padx=10)
        ttk.Entry(query_row, textvariable=self.query_var).pack(side="left", fill="x", expand=True)
        ttk.Button(query_row, text="Run agents", command=self._on_run_clicked) \
            .pack(side="left", padx=6)
        self.save_button = ttk.Button(query_row, text="Save report...", command=self._save_report, state="disabled")
        self.save_button.pack(side="left")

        ttk.Label(tab, text="Example queries:").pack(anchor="w", padx=10, pady=(8, 2))
        examples = ttk.Frame(tab)
        examples.pack(fill="x", padx=10)
        for i, example in enumerate(EXAMPLE_QUERIES, start=1):
            ttk.Button(
                examples,
                text=f"Example {i}",
                command=lambda q=example: self.query_var.set(q),
            ).pack(side="left", padx=3)

        ttk.Label(tab, text="Supervisor routing trace & agent activity:",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=10, pady=(12, 2))
        trace_frame = ttk.Frame(tab)
        trace_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.trace_text = tk.Text(trace_frame, wrap="word", font=("Consolas", 10), height=14)
        trace_scroll = ttk.Scrollbar(trace_frame, orient="vertical", command=self.trace_text.yview)
        self.trace_text.configure(yscrollcommand=trace_scroll.set)
        self.trace_text.pack(side="left", fill="both", expand=True)
        trace_scroll.pack(side="right", fill="y")
        self.trace_text.insert(
            "1.0",
            "Press 'Run agents' to execute the LangGraph pipeline.\n"
            "You will see every supervisor decision and completed step here.\n",
        )

    def _build_report_tab(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Generated Report")
        report_frame = ttk.Frame(tab)
        report_frame.pack(fill="both", expand=True, padx=10, pady=10)
        self.report_text = tk.Text(report_frame, wrap="word", font=("Consolas", 10))
        report_scroll = ttk.Scrollbar(report_frame, orient="vertical", command=self.report_text.yview)
        self.report_text.configure(yscrollcommand=report_scroll.set)
        self.report_text.pack(side="left", fill="both", expand=True)
        report_scroll.pack(side="right", fill="y")
        self._set_report_text("Run the agents with a report query to see the generated report here.")

    # ------------------------------------------------------------------
    # Portfolio loading / visualisation (no business logic duplicated)
    # ------------------------------------------------------------------
    def _browse_portfolio(self) -> None:
        chosen = filedialog.askopenfilename(
            title="Choose a portfolio JSON file",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if chosen:
            self.portfolio_path.set(chosen)
            self.load_portfolio()

    def load_portfolio(self, announce: bool = True) -> bool:
        """Load + validate + analyse the JSON, then refresh table/KPIs/charts."""
        path = self.portfolio_path.get()
        try:
            self.portfolio_data = read_portfolio_file(path)
            self.analysis = analyze_portfolio(self.portfolio_data)
        except Exception as exc:
            self.status_var.set(f"Error loading portfolio: {exc}")
            if announce:
                messagebox.showerror("Cannot load portfolio", str(exc))
            return False

        self._refresh_overview()
        self.status_var.set(f"Portfolio loaded: {path} ({self.analysis['n_holdings']} holdings)")
        return True

    def _refresh_overview(self) -> None:
        a = self.analysis
        top = a.get("top_holding") or {}
        self.kpi_labels["total_invested"].set(f"${a.get('total_invested', 0):,.2f}")
        self.kpi_labels["n_holdings"].set(str(a.get("n_holdings", "-")))
        self.kpi_labels["n_sectors"].set(str(a.get("n_sectors", "-")))
        self.kpi_labels["diversification"].set(f"{a.get('diversification', '-')} (HHI = {a.get('hhi', 0):.2f})")
        self.kpi_labels["top_holding"].set(
            f"{top.get('symbol', '-')} — {top.get('weight_pct', 0):.1f}%" if top else "-"
        )
        self.kpi_labels["top_sector"].set(
            f"{a.get('top_sector', '-')} — {a.get('top_sector_weight_pct', 0):.1f}%"
        )
        self.kpi_labels["avg_years"].set(f"{a.get('weighted_avg_holding_years', 0):.2f} years")

        for item in self.tree.get_children():
            self.tree.delete(item)
        for h in a.get("holdings", []):
            self.tree.insert("", "end", values=(
                h["symbol"], h["sector"], h["quantity"],
                f"${h['purchase_price']:,.2f}", f"${h['total_invested']:,.2f}",
                f"{h['weight_pct']:.1f}%", h["purchase_date"],
            ))

        self._draw_donut_chart()
        self._draw_bar_chart()

    def _draw_donut_chart(self) -> None:
        """Donut chart of sector weights drawn with the Tk canvas."""
        canvas = self.pie_canvas
        canvas.delete("all")
        weights = self.analysis.get("sector_weights_pct", {})
        if not weights:
            canvas.create_text(280, 120, text="No sector data", fill="#888888")
            return
        x0, y0, x1, y1 = 20, 25, 190, 205
        start = 90.0  # start at the top
        for i, (sector, pct) in enumerate(weights.items()):
            extent = 360.0 * pct / 100.0
            canvas.create_arc(x0, y0, x1, y1, start=start, extent=extent,
                              fill=PALETTE[i % len(PALETTE)], outline="white", width=2)
            start += extent
        # Donut hole + centre label.
        canvas.create_oval(70, 75, 140, 155, fill="white", outline="")
        canvas.create_text(105, 108, text=f"${self.analysis.get('total_invested', 0):,.0f}",
                           font=("Segoe UI", 10, "bold"))
        canvas.create_text(105, 126, text="invested", fill="#555555", font=("Segoe UI", 8))
        # Legend.
        for i, (sector, pct) in enumerate(weights.items()):
            y = 35 + i * 22
            canvas.create_rectangle(215, y - 7, 229, y + 7, fill=PALETTE[i % len(PALETTE)], outline="")
            canvas.create_text(236, y, anchor="w", text=f"{sector} — {pct:.1f}%",
                               font=("Segoe UI", 10))

    def _draw_bar_chart(self) -> None:
        """Horizontal bar chart of sector weights (proportional bars)."""
        canvas = self.bar_canvas
        canvas.delete("all")
        weights = self.analysis.get("sector_weights_pct", {})
        if not weights:
            canvas.create_text(260, 120, text="No sector data", fill="#888888")
            return
        max_pct = max(weights.values()) or 1.0
        label_w, bar_max, row_h = 150, 280, 34
        canvas.create_text(10, 14, anchor="w", text="Sector weight (% of invested capital)",
                           font=("Segoe UI", 10, "bold"))
        for i, (sector, pct) in enumerate(weights.items()):
            y = 34 + i * row_h
            label = sector if len(sector) <= 22 else sector[:21] + "…"
            canvas.create_text(10, y + 9, anchor="w", text=label, font=("Segoe UI", 9))
            bar_len = max(int(bar_max * pct / max_pct), 2)
            canvas.create_rectangle(label_w, y, label_w + bar_len, y + 18,
                                    fill=PALETTE[i % len(PALETTE)], outline="")
            canvas.create_text(label_w + bar_len + 8, y + 9, anchor="w",
                               text=f"{pct:.1f}%", font=("Segoe UI", 9, "bold"))

    # ------------------------------------------------------------------
    # Running the multi-agent system
    # ------------------------------------------------------------------
    def _execute(self, query: str, portfolio_path: str) -> dict:
        """Run the compiled LangGraph graph once (pure logic, GUI-free).

        Kept separate from the widgets so it can be unit-tested with a
        withdrawn Tk window (see tests/test_gui.py).
        """
        initial_state = {
            "user_query": query,
            "portfolio_path": portfolio_path,
            "completed_steps": [],
            "supervision_notes": [],
            "errors": [],
        }
        return self.graph.invoke(initial_state)

    def _on_run_clicked(self) -> None:
        query = self.query_var.get().strip()
        path = self.portfolio_path.get()
        if not query:
            messagebox.showwarning("Empty query", "Please type a user query first.")
            return
        # Run in a background thread: with live Tavily/OpenAI the pipeline
        # performs network calls and must not freeze the window.
        self.status_var.set("Running the multi-agent system...")
        threading.Thread(target=self._worker, args=(query, path), daemon=True).start()

    def _worker(self, query: str, portfolio_path: str) -> None:
        try:
            final_state = self._execute(query, portfolio_path)
            self.root.after(0, self._on_run_finished, final_state, None)
        except Exception as exc:  # never let a thread crash the GUI silently
            self.root.after(0, self._on_run_finished, None, exc)

    def _on_run_finished(self, final_state, error) -> None:
        self.status_var.set("Ready.")
        if error is not None:
            self._append_trace(f"\nERROR: {error}\n")
            messagebox.showerror("Agent run failed", str(error))
            return

        lines = ["", "=" * 60, "Supervisor routing trace:"]
        lines += [f"  - {note}" for note in final_state.get("supervision_notes", [])]
        lines.append(f"Completed steps: {' -> '.join(final_state.get('completed_steps', []))}")
        lines.append(f"Search mode: {final_state.get('search_mode', '-')}")
        if final_state.get("errors"):
            lines.append(f"Errors: {final_state['errors']}")
        self._append_trace("\n".join(lines) + "\n")

        report = final_state.get("report") or ""
        if report:
            self.last_report = report
            self._set_report_text(report)
            self.save_button.configure(state="normal")
            self.status_var.set("Report generated — see the 'Generated Report' tab.")
            self.notebook.select(2)  # jump to the report tab
        else:
            self.status_var.set("Run finished (no report requested for this query).")
            self.notebook.select(1)  # stay on the trace tab

    def _append_trace(self, text: str) -> None:
        self.trace_text.insert("end", text)
        self.trace_text.see("end")

    def _set_report_text(self, text: str) -> None:
        self.report_text.configure(state="normal")
        self.report_text.delete("1.0", "end")
        self.report_text.insert("1.0", text)
        self.report_text.configure(state="disabled")

    def _save_report(self) -> None:
        if not self.last_report:
            return
        chosen = filedialog.asksaveasfilename(
            title="Save the generated report",
            defaultextension=".md",
            initialfile="report.md",
            filetypes=[("Markdown files", "*.md"), ("Text files", "*.txt")],
        )
        if chosen:
            Path(chosen).write_text(self.last_report, encoding="utf-8")
            self.status_var.set(f"Report saved to {chosen}")


def main() -> None:
    root = tk.Tk()
    try:
        ttk.Style().theme_use("clam")  # nicer, modern widgets when available
    except tk.TclError:
        pass
    PortfolioApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
