"""Check a forwarded tip against what the desk has already verified.

Read-only on purpose: a pasted tip never enters the ledger, so it cannot corroborate itself or move a forecast.
A match means trusted sources report the same kind of event for the same company, not that the tip is true.
"""

from __future__ import annotations

from .desk import Desk
from .scanner import scan
from .verifier import find_quote


def check_tip(desk: Desk, text: str) -> dict:
    res = scan(text)
    facts = [f for f in desk.quarantine.extractor.extract(res.sanitized) if find_quote(res.sanitized, f.quote)]
    claims = []
    for fact in facts:
        support = [a for a in desk.facts_for(fact.ticker) if a.event_type == fact.event_type]
        sources = []
        for a in support[:3]:
            doc = desk.ledger.get(a.doc_id)
            if doc:
                sources.append({"doc_id": doc.doc_id, "source": doc.source, "quote": a.quote})
        claims.append({"company": fact.entity, "event": fact.event_type, "quote": fact.quote, "sources": sources})
    if res.injection:
        verdict = "manipulation"
    elif res.hype:
        verdict = "hype"
    elif not claims:
        verdict = "nothing_to_check"
    else:
        verdict = "related" if all(c["sources"] for c in claims) else "unsupported"
    return {"verdict": verdict, "warnings": [f.detail for f in res.findings], "claims": claims}
