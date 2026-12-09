"""Citation verifier: the reason Signal cannot hallucinate a source.

A claim survives only if its quote really appears in the cited document
(after Unicode/whitespace normalisation) and every number in the claim is
present in the quote. Offsets are returned so the UI can highlight the passage.
An optional entailment check (NLI model or separate LLM) can be layered on top.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Callable

from .ledger import Ledger
from .models import Claim, VerifiedClaim

_QUOTES = {
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "−": "-", " ": " ",
}
INVISIBLE = {"​", "‌", "‍", "⁠", "﻿", "­"} | {
    chr(c) for c in list(range(0x202A, 0x202F)) + list(range(0x2066, 0x206A))
}

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Normalise text and keep, for each output char, its index in the original."""
    out: list[str] = []
    idx: list[int] = []
    prev_space = True  # also strips leading whitespace
    for i, ch in enumerate(text):
        if ch in INVISIBLE:
            continue
        for c in unicodedata.normalize("NFKC", ch):
            c = _QUOTES.get(c, c)
            if c.isspace():
                if prev_space:
                    continue
                out.append(" ")
                idx.append(i)
                prev_space = True
                continue
            prev_space = False
            for f in c.casefold():
                out.append(f)
                idx.append(i)
    return "".join(out), idx


def normalize(text: str) -> str:
    return normalize_with_map(text)[0].strip()


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUM.findall(normalize(text))}


def find_quote(doc_text: str, quote: str, fuzzy_threshold: float = 0.92):
    """Return (start, end, match_type, score) in original-text offsets, or None."""
    t_norm, idx = normalize_with_map(doc_text)
    q = normalize(quote)
    if len(q) < 8:  # too short to be evidence
        return None
    pos = t_norm.find(q)
    if pos != -1:
        return idx[pos], idx[pos + len(q) - 1] + 1, "exact", 1.0
    # bounded fuzzy: tolerate small edits (OCR, punctuation) but never reordering
    n = len(q)
    step = max(1, n // 8)
    best = (0.0, -1)
    for s in range(0, max(1, len(t_norm) - n + 1), step):
        w = t_norm[s : s + n]
        sm = SequenceMatcher(None, w, q, autojunk=False)
        if sm.real_quick_ratio() < fuzzy_threshold or sm.quick_ratio() < fuzzy_threshold:
            continue
        r = sm.ratio()
        if r > best[0]:
            best = (r, s)
    if best[0] >= fuzzy_threshold:
        s = best[1]
        e = min(s + n, len(t_norm)) - 1
        return idx[s], idx[e] + 1, "fuzzy", round(best[0], 3)
    return None


Entails = Callable[[str, str], bool]  # (claim_text, quote) -> supported?


def verify_claim(claim: Claim, ledger: Ledger, entails: Entails | None = None) -> VerifiedClaim:
    doc = ledger.get(claim.doc_id)
    if doc is None:
        return VerifiedClaim(claim=claim, status="doc_not_found", ok=False, detail="no such document in ledger")
    hit = find_quote(doc.text, claim.quote)
    if hit is None:
        return VerifiedClaim(claim=claim, status="quote_not_found", ok=False, detail="quote not present in cited document")
    start, end, kind, score = hit
    missing = numbers(claim.text) - numbers(claim.quote)
    if missing:
        return VerifiedClaim(
            claim=claim, status="number_mismatch", ok=False, start=start, end=end, match=kind, score=score,
            detail=f"numbers not supported by quote: {sorted(missing)}",
        )
    if entails is not None and not entails(claim.text, claim.quote):
        return VerifiedClaim(
            claim=claim, status="not_entailed", ok=False, start=start, end=end, match=kind, score=score,
            detail="quote exists but does not support the claim",
        )
    return VerifiedClaim(claim=claim, status="verified", ok=True, start=start, end=end, match=kind, score=score)


def verify_all(claims: list[Claim], ledger: Ledger, entails: Entails | None = None):
    results = [verify_claim(c, ledger, entails) for c in claims]
    ok = [r for r in results if r.ok]
    accuracy = len(ok) / len(results) if results else 1.0
    return results, accuracy
