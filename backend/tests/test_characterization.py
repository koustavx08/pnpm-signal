"""Pins current behaviour of the outbound-data code before it is refactored. Network calls are replaced by fakes."""

import sys
import types

import pandas as pd
import pytest

from signal_core import newsfeed
from signal_core.market import YFinanceSource


class FakeYahoo:
    def __init__(self):
        self.calls, self.fail, self.empty = 0, False, False

    def Ticker(self, ticker):  # noqa: N802 (mirrors yfinance)
        return types.SimpleNamespace(history=self.history)

    def history(self, **_):
        self.calls += 1
        if self.fail:
            raise ConnectionError("down")
        if self.empty:
            return pd.DataFrame()
        return pd.DataFrame({"Close": [1.0, 2.0]}, index=pd.date_range("2026-01-01", periods=2, tz="Asia/Kolkata"))


@pytest.fixture
def yahoo(monkeypatch):
    fake = FakeYahoo()
    monkeypatch.setitem(sys.modules, "yfinance", fake)
    return fake


def test_history_is_cached_and_timezone_free(yahoo):
    src = YFinanceSource()
    assert src.history("X").index.tz is None
    src.history("X")
    assert yahoo.calls == 1


@pytest.mark.parametrize("breakage", ["fail", "empty"])
def test_an_expired_copy_is_served_when_yahoo_breaks(yahoo, breakage):
    src = YFinanceSource(ttl=0)
    first = src.history("X")
    setattr(yahoo, breakage, True)
    assert src.history("X").equals(first)


def test_without_a_copy_the_failure_reaches_the_caller(yahoo):
    yahoo.empty = True
    with pytest.raises(RuntimeError, match="no price history for X"):
        YFinanceSource().history("X")


RSS = b"<rss><channel><item><title>RBI keeps the repo rate unchanged today</title><link>https://rbi.org.in/a</link></item></channel></rss>"


def test_news_is_fetched_live_then_served_from_cache_offline(monkeypatch, tmp_path):
    monkeypatch.setattr(newsfeed, "CACHE", tmp_path / "news.json")
    monkeypatch.setattr(newsfeed, "_get", lambda url: RSS)
    live, mode = newsfeed.fetch_all(["TCS.NS"])
    assert mode == "live" and live

    def offline(url):
        raise ConnectionError("offline")

    monkeypatch.setattr(newsfeed, "_get", offline)
    cached, mode = newsfeed.fetch_all(["TCS.NS"])
    assert mode == "cache" and [i.uid for i in cached] == [i.uid for i in live]


def test_news_with_no_network_and_no_cache_returns_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(newsfeed, "CACHE", tmp_path / "news.json")
    monkeypatch.setattr(newsfeed, "_get", lambda url: b"not xml")
    assert newsfeed.fetch_all(["TCS.NS"]) == ([], "none")
