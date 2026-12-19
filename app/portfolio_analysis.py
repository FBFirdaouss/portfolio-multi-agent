"""Deterministic portfolio calculations.

Design choice (important):
    All numbers in the report are computed HERE, in plain Python, never by
    the LLM. LLMs are unreliable at arithmetic and can hallucinate figures;
    a financial report must be reproducible and auditable. The LLM (when
    present) only helps with routing and prose polish *around* these exact
    numbers. This separation "deterministic computation vs. language
    generation" is a standard, defensible architecture for finance AI.

Metrics computed (all from the brief's JSON fields only):
    * total invested capital
    * weight of each holding        w_i = total_invested_i / total
    * weight of each sector         W_s = sum(w_i for i in sector)
    * concentration                 HHI = sum(W_s^2)  (Herfindahl-Hirschman)
    * weighted-average holding period (years since purchase_date)
    * rule-based recommendations    (transparent thresholds, see below)

Known limitation (stated in the report): the JSON contains purchase prices
but no current prices, so true returns (P&L) cannot be computed. We therefore
analyse allocation, concentration and holding period, and use web search for
market context instead of inventing a performance figure.
"""

from collections import defaultdict
from datetime import date, datetime
from typing import Dict, List


def _parse_date(value: str) -> date:
    """Parse an ISO date (YYYY-MM-DD); fall back to today if malformed."""
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except Exception:
        return date.today()


def analyze_portfolio(portfolio: List[dict], today: date | None = None) -> dict:
    """Compute allocation / concentration metrics and draft recommendations."""
    today = today or date.today()
    total_invested = sum(float(h["total_invested"]) for h in portfolio)

    # --- Weights per holding and per sector --------------------------------
    holdings = []
    sector_totals: Dict[str, float] = defaultdict(float)
    weighted_age_years = 0.0
    for h in portfolio:
        invested = float(h["total_invested"])
        weight = invested / total_invested if total_invested else 0.0
        sector_totals[h["sector"]] += invested
        age_years = max((today - _parse_date(h["purchase_date"])).days / 365.25, 0.0)
        weighted_age_years += weight * age_years
        holdings.append(
            {
                "symbol": h["symbol"],
                "sector": h["sector"],
                "quantity": h["quantity"],
                "purchase_price": float(h["purchase_price"]),
                "total_invested": invested,
                "purchase_date": h["purchase_date"],
                "weight_pct": round(100 * weight, 2),
                "age_years": round(age_years, 2),
            }
        )
    holdings.sort(key=lambda x: x["total_invested"], reverse=True)

    sector_weights = {
        sector: round(100 * amount / total_invested, 2) if total_invested else 0.0
        for sector, amount in sorted(sector_totals.items(), key=lambda kv: -kv[1])
    }

    # --- Concentration: Herfindahl-Hirschman Index over sector weights -----
    # HHI in [0,1]: ~1 = everything in one sector; lower = more diversified.
    hhi = sum((pct / 100) ** 2 for pct in sector_weights.values()) if sector_weights else 0.0
    if hhi >= 0.25:
        diversification = "Highly concentrated"
    elif hhi >= 0.15:
        diversification = "Moderately concentrated"
    else:
        diversification = "Well diversified"

    top_holding = holdings[0] if holdings else None
    if sector_weights:
        top_sector, top_sector_pct = next(iter(sector_weights.items()))
    else:
        top_sector, top_sector_pct = None, 0.0

    recommendations = _build_recommendations(
        holdings=holdings,
        sector_weights=sector_weights,
        hhi=hhi,
        n_sectors=len(sector_weights),
    )

    return {
        "total_invested": round(total_invested, 2),
        "n_holdings": len(holdings),
        "n_sectors": len(sector_weights),
        "holdings": holdings,
        "sector_weights_pct": sector_weights,
        "top_holding": top_holding,
        "top_sector": top_sector,
        "top_sector_weight_pct": top_sector_pct,
        "hhi": round(hhi, 4),
        "diversification": diversification,
        "weighted_avg_holding_years": round(weighted_age_years, 2),
        "recommendations": recommendations,
    }


def _build_recommendations(
    holdings: List[dict], sector_weights: Dict[str, float], hhi: float, n_sectors: int
) -> List[str]:
    """Transparent rule-based recommendations.

    Thresholds are explicit business rules (documented in REPORT.md and
    printed in the report), so a reviewer can audit *why* each recommendation
    was made instead of trusting an opaque LLM opinion.
    """
    recs: List[str] = []
    if sector_weights:
        top_sector, top_pct = next(iter(sector_weights.items()))
        if top_pct > 50:
            recs.append(
                f"**Reduce sector concentration:** '{top_sector}' represents {top_pct:.1f}% of "
                "invested capital (threshold: > 50%). Consider gradually reallocating part of "
                "this exposure toward under-represented sectors to lower systematic risk."
            )
        elif top_pct > 35:
            recs.append(
                f"**Monitor sector concentration:** '{top_sector}' weighs {top_pct:.1f}% of the "
                "portfolio (watch threshold: > 35%). Avoid adding to this sector until its "
                "weight falls back toward a target range."
            )
        if "Bonds / Fixed Income" not in sector_weights:
            recs.append(
                "**Consider a defensive sleeve:** the portfolio holds no bonds/fixed income. "
                "Depending on the investor's risk profile, a bond allocation can dampen "
                "volatility during equity downturns."
            )
    top = holdings[0] if holdings else None
    if top and top["weight_pct"] > 30:
        recs.append(
            f"**Review the largest single position:** {top['symbol']} alone weighs "
            f"{top['weight_pct']:.1f}% (threshold: > 30%). A single-stock shock would "
            "materially move the whole portfolio; trim or hedge if this exceeds the target."
        )
    if n_sectors < 4:
        recs.append(
            f"**Broaden diversification:** only {n_sectors} sector(s) are represented. "
            "Adding economically distinct sectors reduces sector-specific risk."
        )
    if hhi >= 0.25:
        recs.append(
            f"**High concentration (HHI = {hhi:.2f} >= 0.25):** prioritise rebalancing trades "
            "that lower the HHI before seeking additional return."
        )
    if not recs:
        recs.append(
            "No rule-based red flag was triggered: allocation, sector count and concentration "
            "remain inside the monitored thresholds. Keep monitoring weights after each trade."
        )
    return recs
