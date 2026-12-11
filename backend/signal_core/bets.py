"""Signed paper bets.

The browser signs the exact bytes of an order with the user's own ML-DSA-65 key. The server verifies
those bytes before reading them, applies the checks below, stores the bet and signs a receipt.
Practice money only. A signature proves possession of a key, not who the person is.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import sqlite3
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import pqc
from .risk import Limits
from .universe import NAME_OF, SECTOR

CAPITAL_INR = 1_000_000.0
MAX_AGE_S = 300
PRICE_TOLERANCE = 0.01
BET_CONTEXT = b"signal-bet-v1"
RECEIPT_CONTEXT = b"signal-receipt-v1"
FORECAST_CONTEXT = b"signal-forecast-v1"
RESEAL_AFTER_S = 86_400

# returns (last price in rupees, name of the data source)
PriceLookup = Callable[[str], tuple[float, str]]


class BetRejected(ValueError):
    """The order was not accepted; the message says why."""


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    v: Literal[1]
    ticker: str = Field(max_length=20)
    side: Literal["buy", "sell"]
    amount_inr: int = Field(ge=1_000, le=int(CAPITAL_INR))
    price_inr: float = Field(gt=0)
    issued_at: int  # unix seconds
    nonce: str = Field(pattern=r"^[0-9a-f]{32}$")
    server_key_id: str = Field(pattern=r"^[0-9a-f]{64}$")


def key_id(public_key: bytes) -> str:
    return hashlib.sha256(public_key).hexdigest()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(text: str, what: str) -> bytes:
    try:
        return base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as e:
        raise BetRejected(f"{what} is not valid base64") from e


def load_server_key(path: Path | None) -> tuple[bytes, bytes]:
    """From SIGNAL_SIGNING_KEY, else from `path` (created on first use). No path: a throwaway key."""
    stored = os.getenv("SIGNAL_SIGNING_KEY") or (path.read_text().strip() if path and path.exists() else "")
    if stored:
        raw = base64.b64decode(stored, validate=True)
        if len(raw) != pqc.PUBLIC_KEY_BYTES + pqc.SECRET_KEY_BYTES:
            raise ValueError("the server signing key has the wrong length")
        return raw[: pqc.PUBLIC_KEY_BYTES], raw[pqc.PUBLIC_KEY_BYTES :]
    public, secret = pqc.keypair()
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_b64(public + secret))
        path.chmod(0o600)
    return public, secret


class BetDesk:
    def __init__(self, price_of: PriceLookup, db_path: str = ":memory:", key_path: Path | None = None, limits: Limits | None = None):
        self.price_of = price_of
        self.limits = limits or Limits()
        self.available = pqc.available()
        self.public_key, self._secret_key = load_server_key(key_path) if self.available else (b"", b"")
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self._lock = threading.Lock()  # limit checks read then write
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS bets (
                bet_id INTEGER PRIMARY KEY AUTOINCREMENT, key_id TEXT, nonce TEXT,
                public_key TEXT, payload TEXT, signature TEXT, receipt TEXT, receipt_signature TEXT,
                UNIQUE (key_id, nonce))"""
        )
        self.db.execute("CREATE TABLE IF NOT EXISTS seals (ticker TEXT, at INTEGER, probability REAL, statement TEXT, signature TEXT)")
        self.db.commit()

    def info(self) -> dict:
        return {
            "available": self.available,
            "algorithm": pqc.ALGORITHM,
            "server_public_key": _b64(self.public_key),
            "server_key_id": key_id(self.public_key) if self.public_key else "",
            "capital_inr": CAPITAL_INR,
            "limits": {"per_stock": self.limits.max_position, "per_sector": self.limits.max_sector, "min_cash": self.limits.min_cash},
        }

    def place(self, payload: str, public_key_b64: str, signature_b64: str) -> dict:
        if not self.available:
            raise pqc.SigningUnavailable("signing library not built on this server")
        public_key = _unb64(public_key_b64, "public key")
        signature = _unb64(signature_b64, "signature")
        message = payload.encode("utf-8")
        if not pqc.verify(public_key, message, signature, BET_CONTEXT):
            raise BetRejected("signature does not match this order")
        order = self._parse(payload)
        owner = key_id(public_key)
        price, source = self._check_market(order)
        with self._lock:
            self._check_replay(owner, order.nonce)
            self._check_limits(owner, order)
            return self._store(owner, order.nonce, public_key_b64, payload, signature_b64, price, source)

    def _parse(self, payload: str) -> Order:
        try:
            order = Order.model_validate_json(payload)
        except ValidationError as e:
            raise BetRejected("order is malformed") from e
        if order.server_key_id != key_id(self.public_key):
            raise BetRejected("order was signed for a different server; reload and sign again")
        if abs(time.time() - order.issued_at) > MAX_AGE_S:
            raise BetRejected("order is older than 5 minutes; sign it again")
        return order

    def _check_market(self, order: Order) -> tuple[float, str]:
        if order.ticker not in NAME_OF:
            raise BetRejected("unknown stock")
        price, source = self.price_of(order.ticker)
        if abs(order.price_inr - price) > price * PRICE_TOLERANCE:
            raise BetRejected(f"price moved: you signed {order.price_inr:.2f}, it is now {price:.2f}")
        return price, source

    def _check_replay(self, owner: str, nonce: str) -> None:
        if self.db.execute("SELECT 1 FROM bets WHERE key_id=? AND nonce=?", (owner, nonce)).fetchone():
            raise BetRejected("this signed order was already used")

    def portfolio(self, owner: str) -> dict:
        """Holdings rebuilt from the stored bets. `cost` is the money still invested in each stock."""
        cash = CAPITAL_INR
        units: dict[str, float] = {}
        cost: dict[str, float] = {}
        for (payload,) in self.db.execute("SELECT payload FROM bets WHERE key_id=? ORDER BY bet_id", (owner,)).fetchall():
            o = json.loads(payload)
            t, amount, n = o["ticker"], o["amount_inr"], o["amount_inr"] / o["price_inr"]
            if o["side"] == "buy":
                cash -= amount
                units[t] = units.get(t, 0.0) + n
                cost[t] = cost.get(t, 0.0) + amount
            else:
                cash += amount
                cost[t] *= max(0.0, 1 - n / units[t])
                units[t] = max(0.0, units[t] - n)
        return {"cash_inr": cash, "units": units, "cost_inr": cost}

    def _check_limits(self, owner: str, order: Order) -> None:
        book = self.portfolio(owner)
        if order.side == "sell":
            held = book["units"].get(order.ticker, 0.0)
            if order.amount_inr / order.price_inr > held + 1e-9:
                raise BetRejected(f"you hold only {held * order.price_inr:,.0f} rupees of this stock")
            return
        cost, amount = book["cost_inr"], order.amount_inr
        sector = SECTOR[order.ticker]
        if cost.get(order.ticker, 0.0) + amount > CAPITAL_INR * self.limits.max_position:
            raise BetRejected(f"over the {self.limits.max_position:.0%} limit for one stock")
        if sum(v for t, v in cost.items() if SECTOR[t] == sector) + amount > CAPITAL_INR * self.limits.max_sector:
            raise BetRejected(f"over the {self.limits.max_sector:.0%} limit for one sector")
        if book["cash_inr"] - amount < CAPITAL_INR * self.limits.min_cash:
            raise BetRejected(f"would leave less than {self.limits.min_cash:.0%} in cash")

    def _store(self, owner: str, nonce: str, public_key: str, payload: str, signature: str, price: float, source: str) -> dict:
        row = self.db.execute(
            "INSERT INTO bets (key_id,nonce,public_key,payload,signature) VALUES (?,?,?,?,?)",
            (owner, nonce, public_key, payload, signature),
        )
        receipt = json.dumps(
            {
                "v": 1,
                "bet_id": row.lastrowid,
                "key_id": owner,
                "order_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
                "accepted_at": int(time.time()),
                "server_price_inr": price,
                "price_source": source,
                "server_key_id": key_id(self.public_key),
            },
            separators=(",", ":"),
        )
        receipt_signature = _b64(pqc.sign(self._secret_key, receipt.encode("utf-8"), RECEIPT_CONTEXT))
        self.db.execute("UPDATE bets SET receipt=?, receipt_signature=? WHERE bet_id=?", (receipt, receipt_signature, row.lastrowid))
        self.db.commit()
        return {"payload": payload, "signature": signature, "receipt": receipt, "receipt_signature": receipt_signature}

    def history(self, owner: str, limit: int = 50) -> dict:
        with self._lock:
            rows = self.db.execute(
                "SELECT payload,signature,receipt,receipt_signature FROM bets WHERE key_id=? ORDER BY bet_id DESC LIMIT ?",
                (owner, limit),
            ).fetchall()
            book = self.portfolio(owner)
        keys = ("payload", "signature", "receipt", "receipt_signature")
        return {"bets": [dict(zip(keys, r, strict=True)) for r in rows], **book}

    def seal(self, forecasts: list[dict]) -> None:
        """Sign each forecast as it is made, so a saved copy shows later whether it was changed.

        One seal per stock per day unless the probability moves. The time inside is this server's own clock.
        """
        if not self.available:
            return
        now = int(time.time())
        with self._lock:
            for f in forecasts:
                last = self.db.execute(
                    "SELECT at,probability FROM seals WHERE ticker=? ORDER BY rowid DESC LIMIT 1", (f["ticker"],)
                ).fetchone()
                if last and last[1] == f["probability"] and now - last[0] < RESEAL_AFTER_S:
                    continue
                statement = json.dumps({"v": 1, **f, "made_at": now, "server_key_id": key_id(self.public_key)}, separators=(",", ":"))
                signature = _b64(pqc.sign(self._secret_key, statement.encode("utf-8"), FORECAST_CONTEXT))
                self.db.execute("INSERT INTO seals VALUES (?,?,?,?,?)", (f["ticker"], now, f["probability"], statement, signature))
            self.db.commit()

    def seals(self, ticker: str, limit: int = 20) -> dict:
        with self._lock:
            rows = self.db.execute(
                "SELECT statement,signature FROM seals WHERE ticker=? ORDER BY rowid DESC LIMIT ?", (ticker, limit)
            ).fetchall()
        return {"seals": [{"statement": s, "signature": g} for s, g in rows]}
