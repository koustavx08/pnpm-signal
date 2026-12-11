"""Application services behind the HTTP routes: market analysis, ingestion payloads and the live news feed."""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from . import newsfeed
from .desk import Desk
from .market import INDEX_TICKER, PriceSource, SyntheticSource, aligned
from .models import Tier
from .universe import find_entities


class MarketDataUnavailable(RuntimeError):
    """No real prices, and the synthetic fallback is switched off."""


def ingest_payload(res) -> dict:
    """The JSON the dashboard shows for one ingested document."""
    held, dropped = res.held, res.dropped
    outside = {f.entity for f in [*res.accepted, *[h.fact for h in held]] if f.ticker.startswith("OTHER:")}
    return {
        "doc_id": res.doc.doc_id,
        "tainted": res.doc.tainted,
        "effective_tier": int(res.doc.tier),
        "outside_watchlist": sorted(outside),
        "findings": [f.model_dump() for f in res.findings],
        "accepted": [f.model_dump() for f in res.accepted],
        "held": [{"fact": h.fact.model_dump(), "reason": h.reason} for h in held],
        "dropped": [{"fact": h.fact.model_dump(), "reason": h.reason} for h in dropped],
    }


class Analyzer:
    """Fetches prices (falling back to a labelled synthetic source), runs the desk, and logs forecasts for later scoring."""

    def __init__(self, desk: Desk, source: PriceSource, log_path: Path):
        self.desk, self.source, self.log_path = desk, source, log_path
        self.prewarmed = threading.Event()
        self.seal: Callable[[list[dict]], None] | None = None  # signs forecasts as they are made
        self._lock = threading.Lock()  # prewarm and a dashboard click must not debate the same stocks twice

    def run(self, chosen: list[str], deep: list[str] | None = None):
        used, index, prices = self._fetch(chosen)
        with self._lock:
            res = self.desk.analyze(prices, index, used.name, set(deep) if deep is not None else None)
        self.prewarmed.set()
        self._log(res, prices, index)
        if self.seal:
            self.seal(
                [
                    {
                        "ticker": t,
                        "probability": th.probability,
                        "horizon": th.horizon,
                        "price": round(float(prices[t].iloc[-1]), 2),
                        "index": round(float(index.iloc[-1]), 2),
                        "price_source": used.name,
                    }
                    for t, th in res.theses.items()
                ]
            )
        return res

    def price_series(self, ticker: str, points: int = 500) -> dict:
        """Daily closes for one stock beside the index on the same dates, for the dashboard chart."""
        used, index, prices = self._fetch([ticker])
        s, i = aligned(prices[ticker], index)
        s, i = s.iloc[-points:], i.iloc[-points:]
        return {
            "ticker": ticker,
            "source": used.name,
            "dates": [d.date().isoformat() for d in s.index],
            "close": [round(float(v), 2) for v in s],
            "index": [round(float(v), 2) for v in i],
        }

    def run_quietly(self, chosen: list[str]) -> None:
        try:
            self.run(chosen)
        except Exception:
            return  # prewarm is best effort; a real request will surface the error

    def _fetch(self, chosen: list[str]):
        try:
            return self.source, self.source.history(INDEX_TICKER), {t: self.source.history(t) for t in chosen}
        except Exception as e:
            if os.getenv("SIGNAL_FALLBACK", "1") != "1":
                raise MarketDataUnavailable("market data unavailable") from e
        used = SyntheticSource()  # labelled "synthetic-demo": the UI shows a Demo data badge, never passes as real
        return used, used.history(INDEX_TICKER), {t: used.history(t) for t in chosen}

    def _log(self, res, prices, index) -> None:
        """Append-only log so live forecasts can be scored against what actually happened."""
        try:
            self.log_path.parent.mkdir(exist_ok=True)
            now = datetime.now(UTC).isoformat()
            with self.log_path.open("a", encoding="utf-8") as fh:
                for t, th in res.theses.items():
                    row = {"at": now, "ticker": t, "p": th.probability, "price": float(prices[t].iloc[-1]), "index": float(index.iloc[-1])}
                    fh.write(json.dumps(row) + "\n")
        except OSError:
            return

    def logged_forecasts(self) -> int:
        if not self.log_path.exists():
            return 0
        with self.log_path.open(encoding="utf-8") as fh:
            return sum(1 for _ in fh)


class NewsIngestor:
    """Pulls real headlines/filings and runs each through the same quarantine as a manual item."""

    def __init__(self, desk: Desk, tickers: list[str]):
        self.desk, self.tickers = desk, tickers
        self._seen: set[str] = set()

    def refresh(self, max_items: int, per_company: int) -> dict:
        items, mode = newsfeed.fetch_all(self.tickers, per_company)
        fresh = [i for i in items if i.uid not in self._seen]
        # items that name a company we cover come first, then official and major sources
        fresh.sort(key=lambda i: (0 if find_entities(i.title) else 1, i.tier))
        totals = {"accepted": 0, "held": 0, "dropped": 0, "attacks_caught": 0}
        shown = []
        for it in fresh[:max_items]:
            self._seen.add(it.uid)
            res = self.desk.ingest(source=it.source, tier=Tier(it.tier), text=it.text, title=it.title, url=it.url)
            totals["accepted"] += len(res.accepted)
            totals["held"] += len(res.held)
            totals["dropped"] += len(res.dropped)
            totals["attacks_caught"] += int(res.doc.tainted)
            shown.append(_news_row(it, res))
        return {"mode": mode, "fetched": len(items), "new": len(fresh), "ingested": len(shown), **totals, "items": shown}


def _news_row(it, res) -> dict:
    return {
        "title": it.title,
        "source": it.source,
        "tier": it.tier,
        "facts_accepted": len(res.accepted),
        "facts_held": len(res.held),
        "tainted": res.doc.tainted,
        "facts": [{"entity": f.entity, "event": f.event_type, "quote": f.quote[:120]} for f in res.accepted],
    }
