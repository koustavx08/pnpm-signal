"""Deterministic paper-portfolio construction and stress testing.

The LLM never touches this module. Forecast probabilities go in; weights that
provably satisfy the limits come out. Paper trading only.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel

from .mc import simulate
from .universe import SECTOR


@dataclass(frozen=True)
class Limits:
    max_position: float = 0.10
    max_sector: float = 0.25
    min_cash: float = 0.10
    max_stress_loss: float = 0.12  # worst scenario loss tolerated (drawdown limit)
    min_edge: float = 0.01  # only hold names with probability >= 0.5 + min_edge (forecasts are honest, so edges are small)


@dataclass
class Candidate:
    ticker: str
    probability: float
    vol: float  # annualised
    beta: float = 1.0


# Scenario shocks. market = Nifty move; sector = extra sector-specific move.
SCENARIOS: dict[str, dict] = {
    "Nifty -10%": {"market": -0.10, "sector": {}},
    "Nifty -20% (COVID-style crash)": {"market": -0.20, "sector": {}},
    "RBI +50bp rate shock": {"market": -0.03, "sector": {"Realty": -0.08, "Auto": -0.04, "Financials": -0.03, "IT": 0.01}},
    "Banking sector stress": {"market": -0.05, "sector": {"Financials": -0.15}},
    "IT demand slump": {"market": -0.03, "sector": {"IT": -0.12}},
}


class StressResult(BaseModel):
    scenario: str
    portfolio_loss: float  # negative = loss


class PortfolioReport(BaseModel):
    weights: dict[str, float]
    cash: float
    sector_exposure: dict[str, float]
    stress: list[StressResult]
    worst_case: float
    checks: dict[str, bool]
    compliant: bool
    scaled_down_by: float  # 1.0 = untouched; <1 means de-risked to meet drawdown limit
    monte_carlo: dict = {}  # simulated 4-week loss distribution (VaR, CVaR, breach probability)
    notes: list[str] = []
    disclaimer: str = "Paper portfolio for education only. Not investment advice. Past performance does not guarantee future results."


def _clip_sectors(w: dict[str, float], max_sector: float, sector_of: Callable[[str], str]) -> bool:
    """Scale down every sector above its cap, in place. Returns True if any weight changed."""
    by_sector: dict[str, float] = {}
    for k, v in w.items():
        by_sector[sector_of(k)] = by_sector.get(sector_of(k), 0) + v
    over = {s: max_sector / tot for s, tot in by_sector.items() if tot > max_sector + 1e-12}
    for k in w:
        if sector_of(k) in over:
            w[k] *= over[sector_of(k)]
    return bool(over)


def _cap_allocate(raw: dict[str, float], lim: Limits, sector_of: Callable[[str], str]) -> dict[str, float]:
    """Scale raw scores to the investable budget, then clip position and sector caps iteratively."""
    budget = 1.0 - lim.min_cash
    total = sum(raw.values())
    if total <= 0:
        return {}
    w = {k: v / total * budget for k, v in raw.items()}
    for _ in range(50):
        changed = False
        for k in w:
            if w[k] > lim.max_position + 1e-12:
                w[k] = lim.max_position
                changed = True
        changed = _clip_sectors(w, lim.max_sector, sector_of) or changed
        if not changed:
            break
    return {k: v for k, v in w.items() if v > 1e-6}  # excess stays in cash


def stress_test(weights: dict[str, float], betas: dict[str, float], sector_of: Callable[[str], str] | None = None) -> list[StressResult]:
    sector_of = sector_of or (lambda t: SECTOR.get(t, "Other"))
    out = []
    for name, sc in SCENARIOS.items():
        loss = sum(w * (betas.get(t, 1.0) * sc["market"] + sc["sector"].get(sector_of(t), 0.0)) for t, w in weights.items())
        out.append(StressResult(scenario=name, portfolio_loss=round(loss, 4)))
    return out


def build_portfolio(cands: list[Candidate], lim: Limits = Limits(), sector_of: Callable[[str], str] | None = None) -> PortfolioReport:
    sector_of = sector_of or (lambda t: SECTOR.get(t, "Other"))
    betas = {c.ticker: c.beta for c in cands}
    raw = {
        c.ticker: (c.probability - 0.5) / max(c.vol, 0.05)  # edge per unit of risk
        for c in cands
        if c.probability >= 0.5 + lim.min_edge
    }
    w = _cap_allocate(raw, lim, sector_of)
    notes: list[str] = []
    if len(cands) and not w:
        notes.append("No candidate cleared the minimum-edge threshold; portfolio is 100% cash.")

    stress = stress_test(w, betas, sector_of)
    worst = min((s.portfolio_loss for s in stress), default=0.0)
    scale = 1.0
    if worst < -lim.max_stress_loss:
        scale = lim.max_stress_loss / -worst
        w = {k: v * scale for k, v in w.items()}
        notes.append(
            f"De-risked by {1 - scale:.0%} so the worst stress scenario stays within the {lim.max_stress_loss:.0%} drawdown limit."
        )
        stress = stress_test(w, betas, sector_of)
        worst = min(s.portfolio_loss for s in stress)

    exposure: dict[str, float] = {}
    for k, v in w.items():
        exposure[sector_of(k)] = exposure.get(sector_of(k), 0) + v
    invested = sum(w.values())
    mc = simulate(w, betas, {c.ticker: c.vol for c in cands}, sector_of, limit=lim.max_stress_loss) if w else {}
    checks = {
        "position_limit": all(v <= lim.max_position + 1e-9 for v in w.values()),
        "sector_limit": all(v <= lim.max_sector + 1e-9 for v in exposure.values()),
        "cash_buffer": (1 - invested) >= lim.min_cash - 1e-9,
        "drawdown_limit": worst >= -lim.max_stress_loss - 1e-9,
    }
    return PortfolioReport(
        weights={k: round(v, 4) for k, v in w.items()},
        cash=round(1 - invested, 4),
        sector_exposure={k: round(v, 4) for k, v in exposure.items()},
        stress=stress,
        worst_case=round(worst, 4),
        checks=checks,
        compliant=all(checks.values()),
        scaled_down_by=round(scale, 4),
        monte_carlo=mc,
        notes=notes,
    )
