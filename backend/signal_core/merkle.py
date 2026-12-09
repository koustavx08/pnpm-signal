"""Merkle tree over ledger entries.

Gives each document an inclusion proof against a single root hash, so a third
party can verify "this document was in the ledger when the root was published"
without trusting us or seeing the rest of the ledger.
"""

from __future__ import annotations

import hashlib

EMPTY_ROOT = "0" * 64


def _h(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def leaf(entry_hash: str) -> str:
    return _h("leaf:" + entry_hash)


def node(left: str, right: str) -> str:
    return _h("node:" + left + right)


def _levels(entry_hashes: list[str]) -> list[list[str]]:
    level = [leaf(e) for e in entry_hashes]
    levels = [level]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            a = level[i]
            b = level[i + 1] if i + 1 < len(level) else a  # duplicate last on odd levels
            nxt.append(node(a, b))
        level = nxt
        levels.append(level)
    return levels


def root(entry_hashes: list[str]) -> str:
    if not entry_hashes:
        return EMPTY_ROOT
    return _levels(entry_hashes)[-1][0]


def proof(entry_hashes: list[str], index: int) -> list[dict]:
    """Sibling path from leaf `index` to the root. Each step: {hash, side}."""
    levels = _levels(entry_hashes)
    path = []
    for level in levels[:-1]:
        sib = index ^ 1
        sib_hash = level[sib] if sib < len(level) else level[index]
        path.append({"hash": sib_hash, "side": "right" if index % 2 == 0 else "left"})
        index //= 2
    return path


def verify(entry_hash: str, path: list[dict], expected_root: str) -> bool:
    cur = leaf(entry_hash)
    for step in path:
        cur = node(cur, step["hash"]) if step["side"] == "right" else node(step["hash"], cur)
    return cur == expected_root
