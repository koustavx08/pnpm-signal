"""Hash-chained evidence ledger.

Every document that any agent may cite lives here, with a content hash and a
chain hash linking it to the previous entry. Tampering is detectable.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import UTC, datetime

from . import merkle
from .models import Document, Tier

GENESIS = "0" * 64


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


class Ledger:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.RLock()  # one connection is shared by request threads; add() reads then writes
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS docs (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id TEXT UNIQUE, source TEXT, url TEXT, tier INTEGER,
                title TEXT, text TEXT, raw_hash TEXT, content_hash TEXT,
                prev_hash TEXT, entry_hash TEXT, tainted INTEGER)"""
        )
        self.db.commit()

    @staticmethod
    def _entry_hash(prev: str, doc_id: str, source: str, content_hash: str, raw_hash: str) -> str:
        return sha256("|".join([prev, doc_id, source, content_hash, raw_hash]))

    def _last_hash(self) -> str:
        row = self.db.execute("SELECT entry_hash FROM docs ORDER BY seq DESC LIMIT 1").fetchone()
        return row[0] if row else GENESIS

    def add(
        self,
        *,
        source: str,
        tier: Tier,
        text: str,
        raw_text: str | None = None,
        title: str = "",
        url: str = "",
        tainted: bool = False,
    ) -> Document:
        with self._lock:
            n = self.db.execute("SELECT COUNT(*) FROM docs").fetchone()[0] + 1
            doc_id = f"doc_{n:04d}"
            prev = self._last_hash()
            content_hash = sha256(text)
            raw_hash = sha256(raw_text if raw_text is not None else text)
            entry = self._entry_hash(prev, doc_id, source, content_hash, raw_hash)
            self.db.execute(
                "INSERT INTO docs (doc_id,source,url,tier,title,text,raw_hash,content_hash,prev_hash,entry_hash,tainted)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (doc_id, source, url, int(tier), title, text, raw_hash, content_hash, prev, entry, int(tainted)),
            )
            self.db.commit()
            return self.get(doc_id)  # type: ignore[return-value]

    @staticmethod
    def _row(r) -> Document:
        return Document(
            doc_id=r[1],
            source=r[2],
            url=r[3],
            tier=Tier(r[4]),
            title=r[5],
            text=r[6],
            raw_hash=r[7],
            content_hash=r[8],
            prev_hash=r[9],
            entry_hash=r[10],
            tainted=bool(r[11]),
        )

    def get(self, doc_id: str) -> Document | None:
        with self._lock:
            r = self.db.execute("SELECT * FROM docs WHERE doc_id=?", (doc_id,)).fetchone()
        return self._row(r) if r else None

    def all(self) -> list[Document]:
        with self._lock:
            rows = self.db.execute("SELECT * FROM docs ORDER BY seq").fetchall()
        return [self._row(r) for r in rows]

    # --- blockchain-style anchoring -----------------------------------
    def merkle_root(self) -> str:
        return merkle.root([d.entry_hash for d in self.all()])

    def proof(self, doc_id: str) -> dict | None:
        docs = self.all()
        for i, d in enumerate(docs):
            if d.doc_id == doc_id:
                return {
                    "doc_id": doc_id,
                    "entry_hash": d.entry_hash,
                    "index": i,
                    "path": merkle.proof([x.entry_hash for x in docs], i),
                    "root": merkle.root([x.entry_hash for x in docs]),
                }
        return None

    @staticmethod
    def verify_proof(proof: dict, expected_root: str | None = None) -> bool:
        return merkle.verify(proof["entry_hash"], proof["path"], expected_root or proof["root"])

    def anchor(self) -> dict:
        """Head record to publish externally (git tag, gist, or a chain transaction)."""
        docs = self.all()
        return {
            "height": len(docs),
            "head_hash": docs[-1].entry_hash if docs else GENESIS,
            "merkle_root": self.merkle_root(),
            "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        }

    def export_anchor(self, path: str) -> dict:
        a = self.anchor()
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(a) + "\n")
        return a

    def verify_chain(self) -> tuple[bool, str]:
        """Recompute every hash. Returns (ok, message)."""
        prev = GENESIS
        for d in self.all():
            if sha256(d.text) != d.content_hash:
                return False, f"{d.doc_id}: text does not match content_hash (tampered)"
            if d.prev_hash != prev:
                return False, f"{d.doc_id}: broken chain link"
            if self._entry_hash(prev, d.doc_id, d.source, d.content_hash, d.raw_hash) != d.entry_hash:
                return False, f"{d.doc_id}: entry hash mismatch"
            prev = d.entry_hash
        return True, "chain intact"
