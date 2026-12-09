import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from signal_core.api import WATCH8, create_app
from signal_core.ledger import Ledger
from signal_core.market import SyntheticSource
from signal_core.models import Tier
from signal_core.stability import CircuitBreaker


def test_simultaneous_writes_keep_one_unbroken_chain():
    ledger = Ledger()
    with ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(lambda i: ledger.add(source="s", tier=Tier.SOCIAL, text=f"item {i}"), range(400)))
    assert ledger.verify_chain() == (True, "chain intact")
    assert len(ledger.all()) == 400


def test_breaker_opens_then_lets_one_probe_through():
    now = [0.0]
    breaker = CircuitBreaker(failures=2, reset_s=30, clock=lambda: now[0])
    breaker.failed()
    assert breaker.allows()
    breaker.failed()
    assert not breaker.allows()
    now[0] = 31
    assert breaker.allows() and not breaker.allows()
    breaker.succeeded()
    assert breaker.allows() and not breaker.is_open


def test_missing_market_data_is_a_502(monkeypatch):
    monkeypatch.setenv("SIGNAL_FALLBACK", "0")

    class Down(SyntheticSource):
        def history(self, ticker):
            raise ConnectionError("down")

    r = TestClient(create_app(source=Down())).get("/api/prices/TCS.NS")
    assert r.status_code == 502 and r.json() == {"detail": "market data unavailable"}


def test_news_refresh_refuses_oversized_requests():
    r = TestClient(create_app(source=SyntheticSource())).post("/api/news/refresh?max_items=100000")
    assert r.status_code == 422


def test_watchlist_is_the_same_in_the_dashboard_and_the_server():
    ts = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "api.ts").read_text(encoding="utf-8")
    block = ts[ts.index("export const WATCHLIST") : ts.index("}", ts.index("export const WATCHLIST"))]
    assert re.findall(r"'([A-Z&-]+\.NS)'", block) == WATCH8
