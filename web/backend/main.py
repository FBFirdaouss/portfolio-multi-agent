"""FastAPI backend for the Intelligent Investment Portfolio web dashboard.

Role of this layer:
    The LangGraph multi-agent system (package ``app``) does all the
    intelligence. This FastAPI application is only a thin HTTP adapter
    around it, so the React frontend can:
      * fetch the sample portfolio and its deterministic analysis,
      * validate / import a user portfolio JSON,
      * launch the supervisor + the 3 worker agents on a user query and
        stream back the routing trace, the search evidence and the report.

    No business logic is duplicated here: validation reuses
    ``read_portfolio_file`` and analysis reuses ``analyze_portfolio``;
    agent execution reuses the compiled graph from ``app.graph``.

Authentication:
    Deliberately absent — this is a demonstration application: the user
    imports a portfolio JSON directly, with no account (see REPORT.md).
    Adding users later would only mean a database + login endpoints here;
    the agents themselves would not change.

Run (from the project root):
    uvicorn backend.main:app --app-dir web --reload --port 8000
"""

import json
import sys
import tempfile
from pathlib import Path
from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Make the project-root ``app`` package importable.
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.graph import build_graph                  # noqa: E402
from app.llm import get_llm, llm_available, llm_model_name, llm_provider  # noqa: E402
from app.portfolio_analysis import analyze_portfolio  # noqa: E402
from app.tools import get_tavily_tool, read_portfolio_file  # noqa: E402
from main import load_env_file                     # noqa: E402

load_env_file(ROOT / ".env")

app = FastAPI(
    title="Intelligent Investment Portfolio Analysis API",
    description="FastAPI adapter around the LangGraph multi-agent portfolio system.",
    version="1.0.0",
)

# Allow the Vite dev server (localhost:5173) to call this API in development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Build the LangGraph system once at startup (LLM/Tavily detection included).
_llm = get_llm()
_tavily_tool = get_tavily_tool()
_graph = build_graph(llm=_llm, tavily_tool=_tavily_tool)
SAMPLE_PORTFOLIO = ROOT / "portfolio.json"


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------
class PortfolioPayload(BaseModel):
    portfolio: List[dict] = Field(..., description="Holdings in the brief's JSON structure")


class AnalyzePayload(BaseModel):
    query: str = Field(..., description="User query routed by the team supervisor")
    portfolio: List[dict] = Field(..., description="Current portfolio holdings")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _validate_and_analyse(data) -> dict:
    """Validate raw JSON holdings with the agent's own reader, then analyse.

    Validation is delegated to ``read_portfolio_file`` via a temporary file
    so the web layer enforces exactly the same rules as
    ``read_portfolio_agent`` (single source of truth, no duplicated checks).
    """
    tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    try:
        json.dump(data, tmp)
        tmp.close()
        validated = read_portfolio_file(tmp.name)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return {"portfolio": validated, "analysis": analyze_portfolio(validated)}


def _serialisable_result(final_state: dict) -> dict:
    """Keep only JSON-friendly fields for the frontend."""
    return {
        "analysis": final_state.get("portfolio_analysis"),
        "portfolio": final_state.get("portfolio_data"),
        "search_mode": final_state.get("search_mode"),
        "search_queries": final_state.get("search_queries", []),
        "search_results": final_state.get("search_results", []),
        "report": final_state.get("report", ""),
        "completed_steps": final_state.get("completed_steps", []),
        "supervision_notes": final_state.get("supervision_notes", []),
        "errors": final_state.get("errors", []),
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
@app.get("/health")  # alias without prefix (cleaner logs / simple probes)
def health() -> dict:
    """Liveness + active-mode report (used by the UI status badges)."""
    return {
        "status": "ok",
        "llm_enabled": llm_available(),
        "llm_provider": llm_provider(),
        "llm_model": llm_model_name(),
        "tavily_live": _tavily_tool is not None,
        "agents": [
            "team_supervisor",
            "read_portfolio_agent",
            "search_agent",
            "doc_writer_agent",
        ],
    }


@app.get("/api/sample-portfolio")
def sample_portfolio() -> dict:
    """Return the bundled sample portfolio and its analysis (dashboard demo)."""
    try:
        data = read_portfolio_file(SAMPLE_PORTFOLIO)
    except Exception as exc:  # pragma: no cover - sample file ships with the project
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"portfolio": data, "analysis": analyze_portfolio(data)}


@app.post("/api/portfolio/validate")
def validate_portfolio(payload: PortfolioPayload) -> dict:
    """Validate holdings edited in the UI and recompute the analysis."""
    return _validate_and_analyse(payload.portfolio)


@app.post("/api/portfolio/upload")
async def upload_portfolio(file: UploadFile = File(...)) -> dict:
    """Import a portfolio JSON file uploaded from the browser."""
    try:
        raw = await file.read()
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid JSON file: {exc}") from exc
    return _validate_and_analyse(data)


@app.post("/api/analyze")
def analyze(payload: AnalyzePayload) -> dict:
    """Run the full LangGraph multi-agent pipeline on the current portfolio.

    The holdings are written to a temporary JSON file because
    ``read_portfolio_agent`` (per the brief) reads portfolios *from provided
    paths*; the temp file is deleted right after the run, and the temp path
    is replaced in the report text by a readable label.
    """
    # Validate first (same rules as the reader agent) for a clean 422.
    _validate_and_analyse(payload.portfolio)

    tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    try:
        json.dump(payload.portfolio, tmp)
        tmp.close()
        final_state = _graph.invoke(
            {
                "user_query": payload.query,
                "portfolio_path": tmp.name,
                "completed_steps": [],
                "supervision_notes": [],
                "errors": [],
            }
        )
    finally:
        Path(tmp.name).unlink(missing_ok=True)

    result = _serialisable_result(final_state)
    # Hide the internal temp path from the user-facing report.
    if result.get("report"):
        result["report"] = result["report"].replace(
            tmp.name, "portfolio.json (imported in the web interface)"
        )
    return result
