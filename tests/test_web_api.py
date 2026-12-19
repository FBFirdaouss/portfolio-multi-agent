"""Web API tests (FastAPI TestClient — fully offline, no server needed).

Covers: health, sample portfolio, validation recomputation, and a full
agent run through POST /api/analyze producing the required report outline.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))

try:
    from fastapi.testclient import TestClient

    from backend.main import app

    client = TestClient(app)
    WEB_AVAILABLE = True
except Exception:
    WEB_AVAILABLE = False


@unittest.skipUnless(WEB_AVAILABLE, "FastAPI/TestClient unavailable")
class TestWebApi(unittest.TestCase):
    def test_health(self):
        r = client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["status"], "ok")
        self.assertIn("team_supervisor", body["agents"])

    def test_sample_portfolio(self):
        r = client.get("/api/sample-portfolio")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["analysis"]["n_holdings"], 8)
        self.assertEqual(body["portfolio"][0]["symbol"], "AAPL")

    def test_validate_recomputes_analysis(self):
        payload = {"portfolio": [{
            "symbol": "TEST", "sector": "Technology", "quantity": 2,
            "purchase_price": 50.0, "total_invested": 100.0, "purchase_date": "2024-01-01",
        }]}
        r = client.post("/api/portfolio/validate", json=payload)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["analysis"]["total_invested"], 100.0)

    def test_validate_rejects_invalid_holding(self):
        r = client.post("/api/portfolio/validate", json={"portfolio": [{"symbol": "X"}]})
        self.assertEqual(r.status_code, 422)

    def test_analyze_runs_agents_and_returns_report(self):
        sample = client.get("/api/sample-portfolio").json()
        r = client.post("/api/analyze", json={
            "query": "Analyse my portfolio, check the market outlook and write a report",
            "portfolio": sample["portfolio"],
        })
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertFalse(body["errors"])
        steps = " ".join(body["completed_steps"])
        for name in ("read_portfolio_agent", "search_agent", "doc_writer_agent"):
            self.assertIn(name, steps)
        for title in ("Introduction on market landscape", "Portfolio Overview",
                      "Investment Strategy", "Performance Analysis",
                      "Recommendations", "Conclusion", "References"):
            self.assertIn(title, body["report"])


if __name__ == "__main__":
    unittest.main()
