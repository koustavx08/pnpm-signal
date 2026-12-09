"""Statistical baseline for the 4-week "beat the Nifty" probability.

Deliberately simple and transparent: volatility-scaled excess momentum mapped to a
probability bounded to [0.45, 0.55] (unvalidated: see baseline_prob). The Judge may only nudge this prior by a
bounded amount from verified evidence. A walk-forward backtest/calibration module
validates the mapping (see backtest()).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .agents import Metric

LOOKBACK = 63  # ~3 months of trading days
HORIZON = 20  # ~4 weeks


def _ret(s: pd.Series, n: int) -> float:
    return float(s.iloc[-1] / s.iloc[-n - 1] - 1.0)


def metrics_for(prices: pd.Series, index: pd.Series, source: str = "yfinance") -> list[Metric]:
    prices, index = prices.dropna(), index.dropna()
    if len(prices) <= LOOKBACK + 1 or len(index) <= LOOKBACK + 1:
        return []
    excess = _ret(prices, LOOKBACK) - _ret(index, LOOKBACK)
    daily = prices.pct_change().dropna()
    vol = float(daily.iloc[-LOOKBACK:].std() * np.sqrt(252))
    return [
        Metric(name="excess_momentum_63d", value=round(excess, 4), source=source),
        Metric(name="annual_vol", value=round(vol, 4), source=source),
    ]


def baseline_prob(metrics: list[Metric]) -> float:
    m = {x.name: x.value for x in metrics}
    if "excess_momentum_63d" not in m or m.get("annual_vol", 0) <= 0:
        return 0.5  # no data: the honest prior
    horizon_vol = m["annual_vol"] * np.sqrt(LOOKBACK / 252)
    z = m["excess_momentum_63d"] / horizon_vol
    # Amplitude kept small on purpose: a real-data backtest (5y, 14 NSE stocks) showed this heuristic does
    # NOT beat a constant 0.5 forecaster (Brier 0.258 vs 0.250), so it only tilts the prior slightly.
    return float(0.5 + 0.05 * np.tanh(z))


def backtest(prices: pd.Series, index: pd.Series, step: int = 10) -> dict:
    """Walk-forward: at each date use only past data, then score the next HORIZON days.

    Returns Brier score of the model vs a constant 0.5 forecaster and a reliability
    table, so we can show calibration honestly (including when it is no better).
    """
    df = pd.concat([prices, index], axis=1, keys=["p", "i"]).dropna()
    probs, outcomes = [], []
    for t in range(LOOKBACK + 1, len(df) - HORIZON, step):
        past = df.iloc[: t + 1]
        ms = metrics_for(past["p"], past["i"], "backtest")
        probs.append(baseline_prob(ms))
        fut = df.iloc[t : t + HORIZON + 1]
        beat = (fut["p"].iloc[-1] / fut["p"].iloc[0]) > (fut["i"].iloc[-1] / fut["i"].iloc[0])
        outcomes.append(float(beat))
    if not probs:
        return {"n": 0}
    p, y = np.array(probs), np.array(outcomes)
    brier = float(np.mean((p - y) ** 2))
    base = float(np.mean((0.5 - y) ** 2))
    bins = np.linspace(0.35, 0.65, 4)
    table = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        mask = (p >= lo) & (p <= hi)
        if mask.sum():
            table.append(
                {
                    "bin": f"{lo:.2f}-{hi:.2f}",
                    "n": int(mask.sum()),
                    "mean_pred": round(float(p[mask].mean()), 3),
                    "hit_rate": round(float(y[mask].mean()), 3),
                }
            )
    return {
        "n": len(p),
        "brier": round(brier, 4),
        "brier_baseline_0.5": round(base, 4),
        "beats_baseline": brier < base,
        "reliability": table,
    }
