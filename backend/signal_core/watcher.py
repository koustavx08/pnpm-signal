"""Always-on price watcher agent.

Polls quotes, and when a stock moves more than is normal for it (a volatility-scaled
threshold, not a fixed percent) it re-runs the research desk for that stock and
publishes a plain-language alert that cites verified evidence, or says plainly that
none exists. Alerts are information, never buy/sell advice.
"""

from __future__ import annotations

import asyncio
import itertools
import math
import time
from collections import deque
from datetime import UTC, datetime

import pandas as pd
from pydantic import BaseModel

from .desk import Desk
from .market import INDEX_TICKER, PriceSource, Quote
from .universe import NAME_OF

DISCLAIMER = "Information and education only, not investment advice. No trades are placed. Markets can move either way."


class Alert(BaseModel):
    id: int
    ts: str
    ticker: str
    name: str
    kind: str  # "drop" | "rise"
    move: float
    z: float
    price: float
    summary: str
    probability: float
    direction: str
    evidence: list[str]
    unverified_ignored: int
    data_source: str
    disclaimer: str = DISCLAIMER


class PriceWatcher:
    def __init__(
        self,
        source: PriceSource,
        desk: Desk,
        tickers: list[str],
        *,
        z_threshold: float = 2.0,
        min_move: float = 0.015,
        cooldown_s: float = 1800.0,
        escalate_z: float = 1.0,
        interval_s: float = 60.0,
    ):
        self.source, self.desk, self.tickers = source, desk, tickers
        self.z_threshold, self.min_move, self.cooldown_s = z_threshold, min_move, cooldown_s
        self.escalate_z, self.interval_s = escalate_z, interval_s
        self.alerts: deque[Alert] = deque(maxlen=200)
        self.subscribers: list[asyncio.Queue] = []
        self._last: dict[str, tuple[float, float]] = {}  # ticker -> (time, |z|) at last alert
        self._ids = itertools.count(1)
        self.last_error: str | None = None
        self.running = False

    def _daily_vol(self, ticker: str) -> float:
        h = self.source.history(ticker).dropna()
        r = h.pct_change().dropna().iloc[-63:]
        return float(r.std()) if len(r) > 10 else 0.02

    def tick(self, now: float | None = None) -> list[Alert]:
        """One polling pass. Synchronous so it is easy to test; `run()` wraps it."""
        now = time.time() if now is None else now
        out: list[Alert] = []
        index_hist = self.source.history(INDEX_TICKER)
        for t in self.tickers:
            unusual = self._unusual_move(t)
            if unusual is None:
                continue
            quote, z = unusual
            if self._already_reported(t, z, now):
                continue
            self._last[t] = (now, abs(z))
            alert = self._build_alert(t, quote, z, index_hist)
            self.alerts.append(alert)
            out.append(alert)
        return out

    def _unusual_move(self, ticker: str) -> tuple[Quote, float] | None:
        """The quote and its size in usual daily moves, or None when there is nothing worth reporting."""
        try:
            quote = self.source.quote(ticker)
            vol = self._daily_vol(ticker)
        except Exception as e:  # one bad ticker must not stop the watch
            self.last_error = f"{ticker}: {e}"
            return None
        if not all(math.isfinite(x) for x in (quote.move, quote.price, vol)):
            self.last_error = f"{ticker}: non-finite quote"
            return None  # a NaN would slip past every threshold comparison
        z = quote.move / vol if vol > 0 else 0.0
        if abs(z) < self.z_threshold or abs(quote.move) < self.min_move:
            return None
        return quote, z

    def _already_reported(self, ticker: str, z: float, now: float) -> bool:
        prev = self._last.get(ticker)
        return bool(prev and now - prev[0] < self.cooldown_s and abs(z) < prev[1] + self.escalate_z)

    def _build_alert(self, ticker: str, quote: Quote, z: float, index_hist: pd.Series) -> Alert:
        thesis, _ = self.desk.analyze_one(ticker, self.source.history(ticker), index_hist, self.source.name)
        evidence = [f"{a.text[:140]} [{a.claims[0].doc_id}]" for a in thesis.accepted_arguments if a.claims][:2]
        ignored = sum(1 for h in self.desk.held if h["ticker"] == ticker)
        return Alert(
            id=next(self._ids),
            ts=datetime.now(UTC).isoformat(timespec="seconds"),
            ticker=ticker,
            name=NAME_OF.get(ticker, ticker),
            kind="drop" if quote.move < 0 else "rise",
            move=round(quote.move, 4),
            z=round(z, 2),
            price=round(quote.price, 2),
            summary=self._explain(ticker, quote.move, z, evidence, ignored, thesis.probability),
            probability=thesis.probability,
            direction=thesis.direction,
            evidence=evidence,
            unverified_ignored=ignored,
            data_source=quote.source,
        )

    @staticmethod
    def _explain(ticker: str, move: float, z: float, ev: list[str], held_n: int, prob: float) -> str:
        name = NAME_OF.get(ticker, ticker)
        s = f"{name} is {'down' if move < 0 else 'up'} {abs(move):.1%} today, about {abs(z):.1f}x its usual daily move."
        s += (" Verified evidence in the feed: " + "; ".join(ev) + ".") if ev else " No verified news in our feed explains this move."
        if held_n:
            s += f" {held_n} unverified item(s) about this stock are being ignored."
        s += f" Our 4-week model puts the chance of beating the Nifty at {prob:.0%}; that is not a prediction of today's move."
        return s

    async def run(self) -> None:
        self.running = True
        try:
            while True:
                new = await asyncio.to_thread(self.tick)
                for a in new:
                    for q in list(self.subscribers):
                        q.put_nowait(a)
                await asyncio.sleep(self.interval_s)
        finally:
            self.running = False

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self.subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        if q in self.subscribers:
            self.subscribers.remove(q)
