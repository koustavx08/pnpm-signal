"""Hardening of the HTTP layer: input caps, rate limit, headers, CORS."""

from fastapi.testclient import TestClient

from signal_core.api import create_app
from signal_core.market import SyntheticSource


def client() -> TestClient:
    return TestClient(create_app(source=SyntheticSource(), watch=False))


def test_oversized_ingest_is_rejected():
    r = client().post("/api/ingest", json={"source": "x.com", "text": "a" * 20_001})
    assert r.status_code == 422


def test_ingest_at_the_limit_is_accepted():
    r = client().post("/api/ingest", json={"source": "example.com", "text": "Nothing to see. " * 100})
    assert r.status_code == 200


def test_bad_or_too_many_tickers_are_rejected():
    c = client()
    assert c.post("/api/analyze", json={"tickers": ["../etc/passwd"]}).status_code == 422
    assert c.post("/api/analyze", json={"tickers": ["TCS.NS"] * 61}).status_code == 422


def test_rate_limit_returns_429_with_retry_after(monkeypatch):
    monkeypatch.setenv("SIGNAL_RATE_LIMIT", "3")
    c = client()
    codes = [c.post("/api/ingest", json={"source": "example.com", "text": "hello"}).status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3:] == [429, 429]
    assert c.post("/api/ingest", json={"source": "example.com", "text": "hello"}).headers["retry-after"]
    assert c.get("/api/health").status_code == 200  # reads are not limited


def test_security_headers_present():
    r = client().get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert "frame-ancestors" in r.headers["content-security-policy"]


def test_cors_closed_by_default_and_opt_in(monkeypatch):
    evil = {"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"}
    assert "access-control-allow-origin" not in client().options("/api/ingest", headers=evil).headers
    monkeypatch.setenv("SIGNAL_CORS_ORIGINS", "https://evil.example")
    assert client().options("/api/ingest", headers=evil).headers["access-control-allow-origin"] == "https://evil.example"
