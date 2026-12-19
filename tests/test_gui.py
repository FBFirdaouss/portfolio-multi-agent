"""GUI logic tests (withdrawn Tk window — no visible window required).

Run with:  python -m unittest discover -s tests -v
Skipped automatically on machines without a Tk display.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import tkinter as tk

    import gui as gui_module

    _probe = tk.Tk()
    _probe.withdraw()
    _probe.destroy()
    TK_AVAILABLE = True
except Exception:
    TK_AVAILABLE = False


@unittest.skipUnless(TK_AVAILABLE, "Tk display unavailable")
class TestGuiLogic(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()  # never show the window during tests
        self.app = gui_module.PortfolioApp(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_initial_portfolio_loaded_and_table_filled(self):
        self.assertEqual(self.app.analysis.get("n_holdings"), 8)
        self.assertEqual(len(self.tree_rows()), 8)

    def tree_rows(self):
        return self.app.tree.get_children()

    def test_execute_full_query_produces_report(self):
        final = self.app._execute(
            "Analyse my portfolio, check the market outlook and write a report",
            str(ROOT / "portfolio.json"),
        )
        self.assertFalse(final.get("errors"), final.get("errors"))
        self.assertTrue(final.get("report"))
        steps = " ".join(final.get("completed_steps", []))
        for name in ("read_portfolio_agent", "search_agent", "doc_writer_agent"):
            self.assertIn(name, steps)


if __name__ == "__main__":
    unittest.main()
