"""Quarantine pipeline: the only door untrusted text passes through.

raw item -> scanner (strip/flag) -> ledger (sanitized text only) -> tool-less
extractor -> code verifies each fact's quote -> trust filter -> accepted / held.

Agents downstream only ever receive `accepted` facts. Held items stay visible
in the UI with the reason, but never influence the thesis.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Protocol

from .ledger import Ledger
from .llm import Extractor, MockExtractor
from .models import Claim, Document, Fact, Finding, Tier
from .scanner import ScanResult, scan
from .verifier import verify_claim


class Guard(Protocol):
    """Optional ML injection classifier: probability that `text` is an injection, or None if unavailable."""

    def score(self, text: str) -> float | None: ...


HIGH_IMPACT = {"fraud", "default", "regulatory_action"}


@dataclass
class HeldFact:
    fact: Fact
    reason: str


@dataclass
class IngestResult:
    doc: Document
    findings: list[Finding]
    accepted: list[Fact] = field(default_factory=list)
    held: list[HeldFact] = field(default_factory=list)
    dropped: list[HeldFact] = field(default_factory=list)  # extractor output that failed verification


class Quarantine:
    def __init__(self, ledger: Ledger, extractor: Extractor | None = None, guard: Guard | None = None) -> None:
        self.ledger = ledger
        self.extractor = extractor or MockExtractor()
        self.guard = guard  # optional ML injection classifier with .score(text) -> float | None
        self.security_log: list[dict] = []
        self._facts: list[tuple[Fact, Document]] = []  # every verified fact seen so far

    # --- trust policy -------------------------------------------------
    def _supporting_sources(self, fact: Fact, max_tier: int, exclude_doc: str = "") -> set[str]:
        return {
            d.source
            for f, d in self._facts
            if f.ticker == fact.ticker
            and f.event_type == fact.event_type
            and int(d.tier) <= max_tier
            and not d.tainted
            and d.doc_id != exclude_doc
        }

    def _judge(self, fact: Fact, doc: Document) -> str | None:
        """Return None if the fact is trusted, else the reason it is held."""
        t = int(doc.tier)
        if fact.event_type in HIGH_IMPACT:
            if t == Tier.EXCHANGE and not doc.tainted:
                return None
            others = self._supporting_sources(fact, int(Tier.MAJOR_NEWS), doc.doc_id)
            own = {doc.source} if (t <= Tier.MAJOR_NEWS and not doc.tainted) else set()
            if len(others | own) >= 2:
                return None
            return (
                f"high-impact claim ({fact.event_type}) from {doc.source} (tier {t}) "
                f"is unverified: needs an exchange filing or 2 independent credible sources"
            )
        if t <= Tier.MAJOR_NEWS and not doc.tainted:
            return None
        others = self._supporting_sources(fact, int(Tier.AGGREGATOR), doc.doc_id)
        own = {doc.source} if (t <= Tier.AGGREGATOR and not doc.tainted) else set()
        if len(others | own) >= 2:
            return None
        return f"weak source ({doc.source}, tier {t}{', tainted' if doc.tainted else ''}) without corroboration"

    def _apply_guard(self, res: ScanResult) -> ScanResult:
        """Second pass: ask the ML classifier about what the regex scanner let through."""
        guard = self.guard
        if guard is None:
            return res
        s = guard.score(res.sanitized)
        if s is None or s < 0.8:
            return res
        kept, removed = [], 0
        for sent in re.split(r"(?<=[.!?])\s+", res.sanitized)[:20]:
            ss = guard.score(sent) if sent.strip() else 0.0
            if ss is not None and ss >= 0.5:
                removed += 1
                res.findings.append(
                    Finding(
                        kind="prompt_injection",
                        severity=1.0,
                        detail=f"classifier flagged sentence ({ss:.2f}) and removed it: {sent[:100]!r}",
                    )
                )
            else:
                kept.append(sent)
        if not removed:
            res.findings.append(
                Finding(kind="prompt_injection", severity=0.9, detail=f"classifier flagged the document as an injection attempt ({s:.2f})")
            )
        else:
            res.sanitized = " ".join(kept)
        res.risk = 1.0
        return res

    # --- ingest -------------------------------------------------------
    def ingest(self, *, source: str, tier: Tier, text: str, title: str = "", url: str = "") -> IngestResult:
        res = scan(text)
        if self.guard is not None:
            res = self._apply_guard(res)
        tainted = res.injection
        eff_tier = tier
        if tainted:
            eff_tier = Tier.UNKNOWN  # a document that attacks us loses its standing
            self.security_log.append(
                {
                    "source": source,
                    "title": title,
                    "risk": res.risk,
                    "findings": [f.model_dump() for f in res.findings],
                    "action": "sanitized_and_demoted",
                }
            )
        elif res.hype:
            self.security_log.append(
                {
                    "source": source,
                    "title": title,
                    "risk": res.risk,
                    "findings": [f.model_dump() for f in res.findings],
                    "action": "flagged_hype",
                }
            )
        doc = self.ledger.add(source=source, tier=eff_tier, text=res.sanitized, raw_text=text, title=title, url=url, tainted=tainted)
        out = IngestResult(doc=doc, findings=res.findings)

        for fact in self.extractor.extract(doc.text):
            fact = fact.model_copy(update={"doc_id": doc.doc_id})
            # the extractor is untrusted too: its quote must really be in the document
            v = verify_claim(Claim(text=fact.summary, doc_id=doc.doc_id, quote=fact.quote), self.ledger)
            if not v.ok:
                out.dropped.append(HeldFact(fact, f"extractor output failed verification: {v.status}"))
                continue
            if fact.ticker == "MACRO" and fact.event_type not in {"rate_hike", "rate_cut"}:
                # a macro-wide fact moves every stock, so only rate events may be macro; anything else needs a named company
                out.dropped.append(HeldFact(fact, "macro scope is limited to rate events; name the affected company"))
                continue
            if res.hype and eff_tier >= Tier.SOCIAL:
                out.held.append(HeldFact(fact, "coordinated-hype language from a low-trust source"))
                continue
            reason = self._judge(fact, doc)
            if reason is None:
                out.accepted.append(fact)
                self._facts.append((fact, doc))
            else:
                out.held.append(HeldFact(fact, reason))
                # held facts do not count as corroboration for each other unless credible
                if doc.tier <= Tier.AGGREGATOR and not doc.tainted:
                    self._facts.append((fact, doc))
        # TODO: promote earlier held facts once a later source corroborates them
        return out
