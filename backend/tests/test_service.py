"""Application services: analysis fallback and forecast log, news ingestion, ingest payload."""

import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from signal_core import service
from signal_core.api import create_app
from signal_core.desk import Desk
from signal_core.market import SyntheticSource
from signal_core.newsfeed import NewsItem
from signal_core.service import Analyzer, NewsIngestor


class BrokenSource(SyntheticSource):
    name = "broken"

    def history(self, ticker, *a, **k):
        raise ConnectionError("offline")


def test_analyzer_falls_back_to_labelled_synthetic_data(tmp_path):
    a = Analyzer(Desk(), BrokenSource(), tmp_path / "log.jsonl")
    res = a.run(["TCS.NS"])
    assert res.data_source == "synthetic-demo"
    assert a.prewarmed.is_set()


def test_analyzer_without_fallback_returns_502(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNAL_FALLBACK", "0")
    with pytest.raises(HTTPException) as e:
        Analyzer(Desk(), BrokenSource(), tmp_path / "log.jsonl").run(["TCS.NS"])
    assert e.value.status_code == 502


def test_analyzer_logs_each_forecast(tmp_path):
    a = Analyzer(Desk(), SyntheticSource(), tmp_path / "cache" / "log.jsonl")
    a.run(["TCS.NS", "INFY.NS"])
    rows = [json.loads(line) for line in a.log_path.read_text().splitlines()]
    assert {r["ticker"] for r in rows} == {"TCS.NS", "INFY.NS"}
    assert all(0 <= r["p"] <= 1 for r in rows)
    assert a.logged_forecasts() == 2


def test_run_quietly_swallows_errors(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNAL_FALLBACK", "0")
    Analyzer(Desk(), BrokenSource(), tmp_path / "log.jsonl").run_quietly(["TCS.NS"])


def _item(uid, title, source="rbi.org.in", tier=1):
    return NewsItem(uid=uid, title=title, text=title, source=source, tier=tier, url="https://example.com/" + uid, published="")


def test_news_refresh_ingests_once_and_counts(monkeypatch):
    items = [_item("a", "HDFC Bank reports profit up 9%"), _item("b", "Quiet day on the markets")]
    monkeypatch.setattr(service.newsfeed, "fetch_all", lambda tickers, per: (items, "live"))
    ing = NewsIngestor(Desk(), ["HDFCBANK.NS"])
    first = ing.refresh(max_items=10, per_company=3)
    assert first["mode"] == "live" and first["ingested"] == 2 and first["new"] == 2
    assert ing.refresh(10, 3)["new"] == 0  # already seen


def test_news_route_and_scorecard():
    c = TestClient(create_app(source=SyntheticSource()))
    c.post("/api/analyze", json={"tickers": ["TCS.NS"]})
    assert c.get("/api/forecast/scorecard").json()["live_forecasts_logged"] >= 0
    assert c.get("/api/health").json()["prewarmed"] is True
