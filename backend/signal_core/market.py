"""Market-data sources behind one interface.

`YFinanceSource` is real (Yahoo Finance via yfinance, delayed, free). `SyntheticSource`
is deterministic fake data for offline tests and demos; it always labels itself
"synthetic-demo" so no result can be mistaken for real market data.
"""

from __future__ import annotations

import time
import zlib
from typing import Protocol

import numpy as np
import pandas as pd
from pydantic import BaseModel

from .stability import CircuitBreaker

INDEX_TICKER = "^NSEI"
REQUEST_TIMEOUT_S = 10


class Quote(BaseModel):
    ticker: str
    price: float
    prev_close: float
    ts: str
    source: str

    @property
    def move(self) -> float:
        return self.price / self.prev_close - 1.0


class PriceSource(Protocol):
    name: str

    def history(self, ticker: str) -> pd.Series: ...
    def quote(self, ticker: str) -> Quote: ...


def aligned(a: pd.Series, b: pd.Series) -> tuple[pd.Series, pd.Series]:
    a, b = a.dropna(), b.dropna()
    return a.align(b, join="inner")


class YFinanceSource:
    name = "yfinance"

    def __init__(self, period: str = "2y", ttl: float = 3600.0):
        self.period, self.ttl = period, ttl
        self._cache: dict[str, tuple[float, pd.Series]] = {}
        self.breaker = CircuitBreaker(failures=5, reset_s=60)

    def history(self, ticker: str) -> pd.Series:
        import yfinance as yf

        hit = self._cache.get(ticker)
        if hit and time.time() - hit[0] < self.ttl:
            return hit[1]
        if not self.breaker.allows():
            if hit:
                return hit[1]
            raise RuntimeError(f"price service paused after repeated failures; no copy of {ticker}")
        try:
            df = yf.Ticker(ticker).history(period=self.period, auto_adjust=True, timeout=REQUEST_TIMEOUT_S)
        except Exception:
            self.breaker.failed()
            if hit:  # Yahoo is rate-limiting or down: serve the last good copy rather than fail
                return hit[1]
            raise
        if df.empty:
            self.breaker.failed()
            if hit:
                return hit[1]
            raise RuntimeError(f"no price history for {ticker}")
        self.breaker.succeeded()
        s = df["Close"].copy()
        s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
        self._cache[ticker] = (time.time(), s)
        return s

    def quote(self, ticker: str) -> Quote:
        import yfinance as yf

        intra = yf.Ticker(ticker).history(period="2d", interval="5m", timeout=REQUEST_TIMEOUT_S)["Close"].dropna()
        if intra.empty:
            raise RuntimeError(f"no intraday data for {ticker}")
        daily = self.history(ticker)
        today = intra.index[-1].date()
        prev = daily[daily.index.date < today]
        prev_close = float(prev.iloc[-1] if len(prev) else daily.iloc[-2])
        return Quote(ticker=ticker, price=float(intra.iloc[-1]), prev_close=prev_close, ts=str(intra.index[-1]), source=self.name)


class SyntheticSource:
    """Deterministic fake prices. Never use for claims about real markets."""

    name = "synthetic-demo"

    def __init__(self, n: int = 400):
        self.n = n
        self.shock: dict[str, float] = {}  # ticker -> intraday move to simulate

    def history(self, ticker: str) -> pd.Series:
        rng = np.random.default_rng(zlib.crc32(ticker.encode()))
        drift = 0.0004 if ticker == INDEX_TICKER else rng.normal(0.0004, 0.0008)
        r = rng.normal(drift, 0.008 if ticker == INDEX_TICKER else 0.014, self.n)
        return pd.Series(100 * np.cumprod(1 + r), index=pd.bdate_range(end="2026-12-08", periods=self.n))

    def quote(self, ticker: str) -> Quote:
        h = self.history(ticker)
        prev = float(h.iloc[-1])
        return Quote(
            ticker=ticker, price=prev * (1 + self.shock.get(ticker, 0.0)), prev_close=prev, ts="2026-12-09T10:00:00+05:30", source=self.name
        )
