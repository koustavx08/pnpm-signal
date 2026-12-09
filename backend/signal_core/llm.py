"""LLM boundary.

`Extractor` is the QUARANTINED model: it reads untrusted text and returns only
structured `Fact`s. It has no tools and its output is re-verified by code.
`MockExtractor` is a deterministic offline stand-in so the whole pipeline (and
the test-suite) runs without an API key. `ClaudeExtractor` is added when a key exists.
"""

from __future__ import annotations

import re
from typing import Protocol

from .models import Fact
from .universe import find_entities

EVENT_KEYWORDS: list[tuple[str, list[str]]] = [
    ("fraud", ["fraud", "scam", "embezzl", "money laundering", "siphon", "forged"]),
    ("default", ["default", "insolvency", "nclt", "bankruptcy"]),
    ("regulatory_action", ["sebi", "show-cause", "show cause", "penalty", "debarred", "raid"]),
    ("earnings", ["quarterly results", "net profit", "q1", "q2", "q3", "q4", "earnings", "revenue"]),
]
NEGATIVE = {"fraud", "default", "regulatory_action"}
_RATE = re.compile(r"\b(?:repo|policy|interest|lending|benchmark)\s+rates?\b|\brates?\s+(?:hike|cut)\b", re.I)
_UP = re.compile(r"\b(?:hik\w*|rais\w*|increas\w*|lift\w*|rate hike|raise\w*|up by)\b", re.I)
_DOWN = re.compile(r"\b(?:cut\w*|lower\w*|reduc\w*|slash\w*|trim\w*|eas\w*|rate cut)\b", re.I)


def _rate_event(s: str) -> str | None:
    """Rate move direction from the verb: 'cuts the repo rate by 25 bps' is a cut, not a hike."""
    if not _RATE.search(s):
        return None
    up, down = bool(_UP.search(s)), bool(_DOWN.search(s))
    return "rate_hike" if up and not down else "rate_cut" if down and not up else None


_SENT = re.compile(r"(?<=[.!?])\s+|\n+")


class Extractor(Protocol):
    def extract(self, text: str) -> list[Fact]: ...


class MockExtractor:
    """Keyword/sentence extractor. Deterministic and offline."""

    def extract(self, text: str) -> list[Fact]:
        facts: list[Fact] = []
        doc_ents = find_entities(text)
        for sent in _SENT.split(text):
            s = sent.strip()
            if len(s) < 15:
                continue
            low = s.lower()
            etype = next((e for e, kws in EVENT_KEYWORDS if any(k in low for k in kws)), None) or _rate_event(s)
            if etype is None:
                continue
            ents = find_entities(s)
            if not ents and etype in {"rate_hike", "rate_cut"}:
                ents = [("Macro", "MACRO")]
            if not ents and len(doc_ents) == 1:
                ents = doc_ents  # sentence without a name ("The company said...") in a single-company document
            for name, ticker in ents:
                facts.append(Fact(entity=name, ticker=ticker, event_type=etype, summary=s[:200], quote=s))
        return facts
