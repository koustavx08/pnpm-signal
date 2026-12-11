"""Signed bets: the signature must be real, and every rejection rule must hold."""

import base64
import hashlib
import json
import secrets
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from signal_core import pqc
from signal_core.api import create_app
from signal_core.bets import BET_CONTEXT, CAPITAL_INR, RECEIPT_CONTEXT, BetDesk, BetRejected, key_id, load_server_key
from signal_core.market import SyntheticSource

# CI builds the library first; a missing build must fail there rather than skip silently
pytestmark = pytest.mark.skipif(not pqc.available(), reason="run: python native/dilithium/build.py")

PRICE = 1000.0


def b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


@pytest.fixture
def desk():
    return BetDesk(lambda _t: (PRICE, "test"))


@pytest.fixture(scope="module")
def user():
    return pqc.keypair()


def signed(desk, user, **changes):
    order = {
        "v": 1,
        "ticker": "HDFCBANK.NS",
        "side": "buy",
        "amount_inr": 50_000,
        "price_inr": PRICE,
        "issued_at": int(time.time()),
        "nonce": secrets.token_hex(16),
        "server_key_id": key_id(desk.public_key),
        **changes,
    }
    payload = json.dumps(order, separators=(",", ":"))
    return payload, b64(user[0]), b64(pqc.sign(user[1], payload.encode(), BET_CONTEXT))


def test_sizes_are_ml_dsa_65(user):
    sig = pqc.sign(user[1], b"m", b"c")
    assert (len(user[0]), len(user[1]), len(sig)) == (1952, 4032, 3309)


def test_signature_rejects_any_change(user):
    sig = pqc.sign(user[1], b"buy 1", BET_CONTEXT)
    assert pqc.verify(user[0], b"buy 1", sig, BET_CONTEXT)
    assert not pqc.verify(user[0], b"buy 2", sig, BET_CONTEXT)
    assert not pqc.verify(user[0], b"buy 1", sig, RECEIPT_CONTEXT)
    assert not pqc.verify(user[0], b"buy 1", sig[:-1] + bytes([sig[-1] ^ 1]), BET_CONTEXT)
    assert not pqc.verify(pqc.keypair()[0], b"buy 1", sig, BET_CONTEXT)


def test_accepted_bet_gets_a_receipt_signed_by_the_server(desk, user):
    payload, pk, sig = signed(desk, user)
    out = desk.place(payload, pk, sig)
    receipt = out["receipt"].encode()
    assert pqc.verify(desk.public_key, receipt, base64.b64decode(out["receipt_signature"]), RECEIPT_CONTEXT)
    assert json.loads(receipt)["order_sha256"] == hashlib.sha256(payload.encode()).hexdigest()
    history = desk.history(key_id(user[0]))
    assert history["cash_inr"] == CAPITAL_INR - 50_000
    assert len(history["bets"]) == 1


def test_edited_order_is_refused(desk, user):
    payload, pk, sig = signed(desk, user)
    with pytest.raises(BetRejected, match="signature"):
        desk.place(payload.replace("50000", "90000"), pk, sig)


def test_replay_is_refused(desk, user):
    bet = signed(desk, user)
    desk.place(*bet)
    with pytest.raises(BetRejected, match="already used"):
        desk.place(*bet)


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"issued_at": int(time.time()) - 600}, "older than"),
        ({"price_inr": PRICE * 1.05}, "price moved"),
        ({"ticker": "NOPE.NS"}, "unknown stock"),
        ({"amount_inr": 150_000}, "one stock"),
        ({"side": "sell"}, "you hold only"),
        ({"server_key_id": "0" * 64}, "different server"),
        ({"extra": 1}, "malformed"),
        ({"amount_inr": "50000"}, "malformed"),
    ],
)
def test_rules(desk, user, changes, reason):
    with pytest.raises(BetRejected, match=reason):
        desk.place(*signed(desk, user, **changes))


def test_sector_limit_and_selling(desk, user):
    for ticker in ("HDFCBANK.NS", "ICICIBANK.NS"):
        desk.place(*signed(desk, user, ticker=ticker, amount_inr=100_000))
    with pytest.raises(BetRejected, match="one sector"):
        desk.place(*signed(desk, user, ticker="SBIN.NS", amount_inr=100_000))
    desk.place(*signed(desk, user, side="sell", amount_inr=100_000))
    assert desk.history(key_id(user[0]))["units"]["HDFCBANK.NS"] == 0


def test_cash_floor(user):
    from signal_core.risk import Limits

    desk = BetDesk(lambda _t: (PRICE, "test"), limits=Limits(max_position=1, max_sector=1))
    with pytest.raises(BetRejected, match="in cash"):
        desk.place(*signed(desk, user, amount_inr=950_000))


def test_server_key_survives_a_restart(tmp_path, monkeypatch):
    monkeypatch.delenv("SIGNAL_SIGNING_KEY", raising=False)
    path = tmp_path / "signing.key"
    assert load_server_key(path) == load_server_key(path)


def test_api_round_trip_and_rejection(user):
    app = TestClient(create_app(source=SyntheticSource()))
    info = app.get("/api/signing").json()
    assert info["available"] and info["algorithm"] == "ML-DSA-65"
    price = app.get("/api/prices/TCS.NS").json()["close"][-1]

    class Server:
        public_key = base64.b64decode(info["server_public_key"])

    payload, pk, sig = signed(Server, user, ticker="TCS.NS", price_inr=price)
    ok = app.post("/api/bets", json={"payload": payload, "public_key": pk, "signature": sig})
    assert ok.status_code == 200
    again = app.post("/api/bets", json={"payload": payload, "public_key": pk, "signature": sig})
    assert again.status_code == 422 and "already used" in again.json()["detail"]
    assert len(app.get(f"/api/bets/{key_id(user[0])}").json()["bets"]) == 1


def test_csp_allows_wasm_but_not_eval():
    csp = TestClient(create_app(source=SyntheticSource())).get("/api/health").headers["content-security-policy"]
    assert "'wasm-unsafe-eval'" in csp and "'unsafe-eval'" not in csp.replace("'wasm-unsafe-eval'", "")


def test_verifies_a_signature_made_by_the_browser_module():
    v = json.loads((Path(__file__).parent / "browser_signature.json").read_text())
    assert pqc.verify(base64.b64decode(v["public_key"]), v["message"].encode(), base64.b64decode(v["signature"]), BET_CONTEXT)
