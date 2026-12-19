"""Command-line entry point.

Example (full pipeline, writes the report to reports/report.md):
    python main.py --portfolio portfolio.json \
        --query "Analyse my portfolio, check the market outlook and write a report with recommendations to reduce risk" \
        --output reports/report.md

Example (portfolio question only, no report):
    python main.py --query "Read my portfolio and summarise my holdings"

Behaviour:
  * Loads API keys from a local ``.env`` file when present (no hard
    dependency on python-dotenv: a tiny built-in parser is used as fallback).
  * Builds the LangGraph multi-agent system (supervisor pattern).
  * Invokes it once with the initial shared state and prints the routing
    trace, so the supervisor's decisions are visible/auditable.
  * Writes the generated report (required outline) if one was produced.
"""

import argparse
import os
import sys
from pathlib import Path

# Make ``app`` importable when running as ``python main.py`` from the root.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.graph import build_graph          # noqa: E402
from app.llm import get_llm, llm_available, llm_model_name, llm_provider  # noqa: E402
from app.tools import get_tavily_tool      # noqa: E402


def load_env_file(env_path: Path) -> None:
    """Load KEY=VALUE pairs from .env without overriding real env vars."""
    if not env_path.exists():
        return
    try:  # preferred, if installed
        from dotenv import load_dotenv

        load_dotenv(env_path)
        return
    except Exception:
        pass
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Multi-agent portfolio analysis (LangGraph supervisor pattern)"
    )
    parser.add_argument("--portfolio", default="portfolio.json",
                        help="Path to the portfolio JSON file (default: portfolio.json)")
    parser.add_argument(
        "--query",
        default="Analyse my portfolio, check the market outlook and write a report "
                "with recommendations to lower risk",
        help="User query routed by the team supervisor",
    )
    parser.add_argument("--output", default="reports/report.md",
                        help="Where to write the generated report (if any)")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    load_env_file(root / ".env")

    llm = get_llm()
    tavily_tool = get_tavily_tool()
    print(f"LLM mode        : {f'{llm_provider()} ({llm_model_name()})' if llm_available() else 'offline deterministic fallback'}")
    print(f"Tavily live     : {tavily_tool is not None}")
    print(f"Portfolio file  : {args.portfolio}")
    print(f"User query      : {args.query}")
    print("-" * 72)

    portfolio_path = Path(args.portfolio)
    if not portfolio_path.is_absolute():
        portfolio_path = (root / portfolio_path).resolve()

    graph = build_graph(llm=llm, tavily_tool=tavily_tool)
    initial_state = {
        "user_query": args.query,
        "portfolio_path": str(portfolio_path),
        "completed_steps": [],
        "supervision_notes": [],
        "errors": [],
    }
    final_state = graph.invoke(initial_state)

    print("Routing trace (supervisor decisions):")
    for note in final_state.get("supervision_notes", []):
        print(f"  - {note}")
    print("Completed steps:", " -> ".join(final_state.get("completed_steps", [])))
    if final_state.get("errors"):
        print("Errors:", final_state["errors"])
        return 1

    report = final_state.get("report")
    if report:
        output_path = Path(args.output)
        if not output_path.is_absolute():
            output_path = (root / output_path).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")
        print(f"\nReport written to: {output_path}")
    else:
        print("\nNo report requested/produced for this query; portfolio summary:")
        analysis = final_state.get("portfolio_analysis") or {}
        if analysis:
            print(f"  Total invested : ${analysis.get('total_invested', 0):,.2f}")
            print(f"  Holdings       : {analysis.get('n_holdings')}")
            print(f"  Sectors        : {analysis.get('sector_weights_pct')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
