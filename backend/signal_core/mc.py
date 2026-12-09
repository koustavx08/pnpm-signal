"""Monte Carlo portfolio loss simulation (Rust core, numpy fallback).

Model over a `horizon_days` window: each holding's return = beta * market + sector shock + idiosyncratic
shock, all normal and independent. Reports Value-at-Risk and expected shortfall (CVaR) as positive
loss fractions of the portfolio, plus the probability of breaching the drawdown limit.
Simple on purpose: it complements the named stress scenarios, it does not replace them.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from numpy.typing import ArrayLike

from . import native


def _numpy_sim(
    w: ArrayLike,
    beta: ArrayLike,
    idio: ArrayLike,
    sec: ArrayLike,
    n_sec: int,
    market_vol: float,
    sector_vol: float,
    horizon: int,
    paths: int,
    seed: int,
    limit: float,
) -> dict:
    rng = np.random.default_rng(seed)
    hs = np.sqrt(horizon / 252.0)
    mv, sv = market_vol * hs, sector_vol * hs
    iv = np.asarray(idio) * hs
    w, beta, sec = np.asarray(w), np.asarray(beta), np.asarray(sec)
    out = []
    done = 0
    while done < paths:
        c = min(100_000, paths - done)
        m = rng.normal(0, mv, (c, 1))
        s = rng.normal(0, sv, (c, max(1, n_sec)))
        e = rng.normal(0, 1, (c, len(w))) * iv
        out.append((w * (beta * m + s[:, sec] + e)).sum(axis=1))
        done += c
    r = np.concatenate(out)
    mean, std = float(r.mean()), float(r.std())
    breach = float((r < -limit).mean())
    r = np.sort(r)
    q = lambda p: r[min(int(len(r) * p), len(r) - 1)]  # noqa: E731
    tail = lambda p: float(r[: max(1, int(len(r) * p))].mean())  # noqa: E731
    return {
        "paths": len(r),
        "mean": mean,
        "std": std,
        "var95": float(-q(0.05)),
        "var99": float(-q(0.01)),
        "cvar95": -tail(0.05),
        "cvar99": -tail(0.01),
        "worst": float(-r[0]),
        "p_breach": breach,
        "limit": limit,
    }


def drawdown_sim(
    w: ArrayLike,
    beta: ArrayLike,
    idio: ArrayLike,
    sec: ArrayLike,
    n_sec: int,
    market_vol: float,
    sector_vol: float,
    horizon: int,
    limit: float,
    paths: int = 20_000,
    seed: int = 7,
) -> dict:
    """Max drawdown over the window on simulated DAILY paths (peak-to-trough, not just the end-of-window loss)."""
    rng = np.random.default_rng(seed)
    w, beta, sec, iv = np.asarray(w), np.asarray(beta), np.asarray(sec), np.asarray(idio)
    d = 1 / np.sqrt(252.0)
    m = rng.normal(0, market_vol * d, (paths, horizon, 1))
    s = rng.normal(0, sector_vol * d, (paths, horizon, max(1, n_sec)))
    e = rng.normal(0, 1, (paths, horizon, len(w))) * iv * d
    daily = (w * (beta * m + s[:, :, sec] + e)).sum(axis=2)
    value = np.concatenate([np.zeros((paths, 1)), np.cumsum(daily, axis=1)], axis=1)
    mdd = (np.maximum.accumulate(value, axis=1) - value).max(axis=1)
    return {"mdd_median": float(np.median(mdd)), "mdd95": float(np.quantile(mdd, 0.95)), "p_mdd_breach": float((mdd > limit).mean())}


def simulate(
    weights: dict[str, float],
    betas: dict[str, float],
    vols: dict[str, float],
    sector_of: Callable[[str], str],
    *,
    paths: int = 100_000,
    seed: int = 42,
    limit: float = 0.12,
    horizon_days: int = 20,
    market_vol: float = 0.16,
    sector_vol: float = 0.10,
    force_python: bool = False,
) -> dict:
    tickers = [t for t, x in weights.items() if x > 0]
    if not tickers:
        return {}
    sectors = sorted({sector_of(t) for t in tickers})
    sec = [sectors.index(sector_of(t)) for t in tickers]
    w = [weights[t] for t in tickers]
    b = [betas.get(t, 1.0) for t in tickers]
    # idiosyncratic vol = what is left of total vol after the market factor (never below 30% of total)
    idio = [max((vols.get(t, 0.3) ** 2 - (bt * market_vol) ** 2), (0.3 * vols.get(t, 0.3)) ** 2) ** 0.5 for t, bt in zip(tickers, b)]
    params = {
        "weights": w,
        "betas": b,
        "idio_vol": idio,
        "sector": sec,
        "n_sectors": len(sectors),
        "market_vol": market_vol,
        "sector_vol": sector_vol,
        "horizon_days": horizon_days,
        "paths": paths,
        "seed": seed,
        "limit": limit,
    }
    if native.available() and not force_python:
        res = native.monte_carlo(params)
        res["engine"] = "rust"
    else:
        res = _numpy_sim(w, b, idio, sec, len(sectors), market_vol, sector_vol, horizon_days, paths, seed, limit)
        res["engine"] = "numpy"
    res.update(drawdown_sim(w, b, idio, sec, len(sectors), market_vol, sector_vol, horizon_days, limit))
    return {k: (round(v, 5) if isinstance(v, float) else v) for k, v in res.items()}
