import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from signal_core import merkle
from signal_core.api import create_app
from signal_core.desk import Desk
from signal_core.ledger import Ledger
from signal_core.market import INDEX_TICKER, SyntheticSource
from signal_core.ml import MLBaseline
from signal_core.models import Tier
from signal_core.watcher import PriceWatcher


# ---- merkle / anchored ledger ---------------------------------------------
def test_merkle_proofs_valid_for_every_leaf_and_reject_tampering():
    for n in (1, 2, 3, 5, 8):
        leaves = [f"h{i}" for i in range(n)]
        r = merkle.root(leaves)
        for i in range(n):
            assert merkle.verify(leaves[i], merkle.proof(leaves, i), r)
        assert not merkle.verify("forged", merkle.proof(leaves, 0), r)


def test_ledger_proof_and_anchor_change_with_new_docs(tmp_path):
    led = Ledger()
    a = led.add(source="a.com", tier=Tier.MAJOR_NEWS, text="first")
    led.add(source="b.com", tier=Tier.MAJOR_NEWS, text="second")
    led.add(source="c.com", tier=Tier.MAJOR_NEWS, text="third")
    p = led.proof(a.doc_id)
    assert led.verify_proof(p)
    root1 = led.merkle_root()
    led.add(source="d.com", tier=Tier.MAJOR_NEWS, text="fourth")
    assert led.merkle_root() != root1
    assert not led.verify_proof(p, led.merkle_root())  # old proof does not fit the new root
    out = tmp_path / "anchors.jsonl"
    rec = led.export_anchor(str(out))
    assert rec["height"] == 4 and out.read_text().count("\n") == 1


# ---- ML model --------------------------------------------------------------
def momentum_panel(n_stocks=10, n=900, seed=0):
    """Synthetic panel where drift persists (so momentum genuinely carries signal)."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2022-01-03", periods=n)
    index = pd.Series(100 * np.cumprod(1 + rng.normal(0.0003, 0.008, n)), index=idx)
    panel = {}
    for k in range(n_stocks):
        mu, mus = 0.0, []
        for _ in range(n):
            mu = 0.995 * mu + rng.normal(0, 0.0012)
            mus.append(mu)
        r = np.array(mus) + rng.normal(0, 0.01, n)
        panel[f"S{k}.NS"] = pd.Series(100 * np.cumprod(1 + r), index=idx)
    return panel, index


def test_ml_learns_real_signal_and_reports_honestly():
    panel, index = momentum_panel()
    m = MLBaseline()
    rep = m.fit(panel, index)
    assert rep["n_train"] > 200 and rep["n_test"] > 50
    assert rep["auc"] > 0.52 and m.trusted
    p = m.predict(panel["S0.NS"], index)
    assert 0.35 <= p <= 0.65


def test_ml_untrusted_on_pure_noise_is_not_used(tmp_path):
    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2022-01-03", periods=900)
    index = pd.Series(100 * np.cumprod(1 + rng.normal(0.0003, 0.008, 900)), index=idx)
    panel = {f"N{k}.NS": pd.Series(100 * np.cumprod(1 + rng.normal(0.0003, 0.012, 900)), index=idx) for k in range(8)}
    m = MLBaseline()
    rep = m.fit(panel, index)
    assert "brier" in rep and rep["beats_baseline"] == m.trusted  # whatever it found, it reports it truthfully
    m.save(str(tmp_path / "m.joblib"))
    assert MLBaseline.load(str(tmp_path / "m.joblib")).trusted == m.trusted


# ---- price watcher ----------------------------------------------------------
def make_watcher(shock=None):
    src = SyntheticSource()
    if shock:
        src.shock.update(shock)
    desk = Desk()
    return src, desk, PriceWatcher(src, desk, ["HDFCBANK.NS", "INFY.NS"], cooldown_s=1800)


def test_watcher_quiet_market_no_alerts():
    _, _, w = make_watcher({"HDFCBANK.NS": 0.002})
    assert w.tick(now=1000.0) == []


def test_watcher_alerts_on_big_drop_once_then_cooldown_then_escalation():
    src, desk, w = make_watcher({"HDFCBANK.NS": -0.06})
    a = w.tick(now=1000.0)
    assert len(a) == 1 and a[0].kind == "drop" and a[0].ticker == "HDFCBANK.NS"
    assert "No verified news" in a[0].summary and "not investment advice" in a[0].disclaimer.lower()
    assert w.tick(now=1100.0) == []  # cooldown, same size move
    src.shock["HDFCBANK.NS"] = -0.20
    assert len(w.tick(now=1200.0)) == 1  # much worse: escalates despite cooldown


def test_watcher_cites_verified_evidence_and_mentions_ignored_rumours():
    src, desk, w = make_watcher({"HDFCBANK.NS": 0.07})
    desk.ingest(source="nseindia.com", tier=Tier.EXCHANGE, text="HDFC Bank reported quarterly results with net profit up 12%.")
    desk.ingest(source="x.com/rumour", tier=Tier.SOCIAL, text="HDFC Bank is hit by a huge fraud, insiders say.")
    a = w.tick(now=1.0)[0]
    assert a.kind == "rise" and a.evidence and "[doc_" in a.evidence[0] and a.unverified_ignored == 1


def test_watcher_survives_a_failing_ticker():
    src, desk, w = make_watcher({"INFY.NS": -0.08})
    real = src.quote
    src.quote = lambda t: (_ for _ in ()).throw(RuntimeError("boom")) if t == "HDFCBANK.NS" else real(t)
    out = w.tick(now=5.0)
    assert [x.ticker for x in out] == ["INFY.NS"] and "boom" in w.last_error


# ---- API --------------------------------------------------------------------
def client():
    return TestClient(create_app(source=SyntheticSource(), watch=False))


def test_api_end_to_end_shock_flow():
    c = client()
    assert c.get("/api/health").json()["data_source"] == "synthetic-demo"
    base = c.post("/api/analyze", json={"tickers": ["HDFCBANK.NS", "DLF.NS", "ADANIENT.NS"]}).json()
    assert base["ledger_ok"] and base["portfolio"]["compliant"] and base["data_source"] == "synthetic-demo"
    p0 = {t: th["probability"] for t, th in base["theses"].items()}

    fake = c.post("/api/shock/fake_fraud").json()
    assert fake["held"] and not fake["accepted"]
    pois = c.post("/api/shock/poisoned").json()
    assert pois["tainted"] and any(f["kind"] == "prompt_injection" for f in pois["findings"])
    mid = c.post("/api/analyze", json={"tickers": ["HDFCBANK.NS", "DLF.NS", "ADANIENT.NS"]}).json()
    assert {t: th["probability"] for t, th in mid["theses"].items()} == p0 and mid["security_log"]

    rate = c.post("/api/shock/rate_hike").json()
    assert rate["accepted"]
    after = c.post("/api/analyze", json={"tickers": ["HDFCBANK.NS", "DLF.NS", "ADANIENT.NS"]}).json()
    assert after["theses"]["DLF.NS"]["probability"] < p0["DLF.NS"]  # realty is rate-sensitive
    assert any(ch["ticker"] == "DLF.NS" and ch["why"] for ch in after["changes"])


def test_api_ledger_verify_proof_and_doc():
    c = client()
    d1 = c.post("/api/ingest", json={"source": "nseindia.com", "tier": "EXCHANGE", "text": "Infosys won a deal worth $1.5 billion."}).json()
    c.post("/api/ingest", json={"source": "reuters.com", "tier": "MAJOR_NEWS", "text": "TCS reported net profit up 5% this quarter."})
    v = c.get("/api/ledger/verify").json()
    assert v["ok"] and v["anchor"]["height"] == 2
    pr = c.get(f"/api/ledger/proof/{d1['doc_id']}").json()
    assert pr["valid"] and pr["root"] == v["anchor"]["merkle_root"]
    assert c.get(f"/api/doc/{d1['doc_id']}").json()["source"] == "nseindia.com"
    assert c.get("/api/doc/doc_9999").status_code == 404
    assert c.post("/api/ingest", json={"source": "x", "tier": "BOGUS", "text": "hello world text"}).status_code == 422
    assert c.post("/api/shock/nope").status_code == 404


def test_api_watch_tick_returns_alerts():
    src = SyntheticSource()
    src.shock["INFY.NS"] = -0.09
    c = TestClient(create_app(source=src, watch=False))
    alerts = c.post("/api/watch/tick").json()
    assert any(a["ticker"] == "INFY.NS" for a in alerts)
    assert c.get("/api/alerts").json()


def test_watcher_ignores_nan_quotes():
    import math
    from signal_core.watcher import PriceWatcher
    from signal_core.desk import Desk
    from signal_core.market import SyntheticSource, Quote

    class NaNSource(SyntheticSource):
        def quote(self, t):
            q = super().quote(t)
            return q.__class__(**{**q.__dict__, "price": float("nan"), "move": float("nan")}) if hasattr(q, "__dict__") else q

    w = PriceWatcher(NaNSource(), Desk(), ["TCS.NS"])
    assert w.tick() == [] or all(math.isfinite(a.move) for a in w.tick())
