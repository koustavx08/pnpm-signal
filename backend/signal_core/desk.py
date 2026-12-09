"""The research desk: ties quarantine, debate, forecast and risk together.

`ingest()` adds a feed item (what judges do live). `analyze()` re-runs everything
and returns what changed versus the previous run, so the UI can show "what moved and why".
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
from pydantic import BaseModel

from .agents import Judge, Thesis, run_debate
from .forecast import baseline_prob, metrics_for
from .ledger import Ledger
from .llm import Extractor
from .market import aligned
from .ml import MLBaseline
from .models import Fact, Tier
from .quarantine import IngestResult, Quarantine
from .risk import Candidate, Limits, PortfolioReport, build_portfolio


class Change(BaseModel):
    ticker: str
    before: float | None
    after: float
    delta: float
    why: list[str]


class Analysis(BaseModel):
    theses: dict[str, Thesis]
    portfolio: PortfolioReport
    held: list[dict]
    security_log: list[dict]
    changes: list[Change]
    ledger_ok: bool
    ledger_msg: str
    data_source: str = ""
    model: dict = {}
    disclaimer: str = "Education and research only, not investment advice. Paper trading only. Forecasts are probabilities, not guarantees."


@dataclass
class Desk:
    ledger: Ledger = field(default_factory=Ledger)
    extractor: Extractor | None = None
    limits: Limits = field(default_factory=Limits)
    model: MLBaseline | None = None
    agents: list | None = None  # debate agents; None = deterministic offline agents
    guard: object | None = None  # optional ML injection classifier (PromptGuard)

    def __post_init__(self):
        self.quarantine = Quarantine(self.ledger, self.extractor, self.guard)
        self.accepted: list[Fact] = []
        self.held: list[dict] = []
        self._last: dict[str, Thesis] = {}

    # --- feed -----------------------------------------------------------
    def ingest(self, *, source: str, tier: Tier, text: str, title: str = "", url: str = "") -> IngestResult:
        res = self.quarantine.ingest(source=source, tier=tier, text=text, title=title, url=url)
        self.accepted.extend(res.accepted)
        for h in [*res.held, *res.dropped]:
            self.held.append({"doc_id": res.doc.doc_id, "source": res.doc.source, "tier": int(res.doc.tier),
                              "ticker": h.fact.ticker, "event": h.fact.event_type, "text": h.fact.summary, "reason": h.reason})
        self._promote()
        return res

    def _promote(self) -> None:
        """A held fact becomes accepted once later sources corroborate it."""
        still = []
        for h in self.held:
            doc = self.ledger.get(h["doc_id"])
            fact = next((f for f in self.quarantine_facts()
                         if f.doc_id == h["doc_id"] and f.event_type == h["event"] and f.ticker == h["ticker"]), None)
            if doc and fact and fact not in self.accepted and not h["reason"].startswith("extractor") \
                    and self.quarantine._judge(fact, doc) is None:
                self.accepted.append(fact)
            else:
                still.append(h)
        self.held = still

    def quarantine_facts(self) -> list[Fact]:
        return [f for f, _ in self.quarantine._facts]

    def facts_for(self, ticker: str) -> list[Fact]:
        out = []
        for f in self.accepted:
            if f.ticker == ticker:
                out.append(f)
            elif f.ticker == "MACRO":
                out.append(f.model_copy(update={"ticker": ticker}))
        return out

    # --- analysis -------------------------------------------------------
    def analyze_one(self, ticker: str, series: pd.Series, index: pd.Series, source: str = "yfinance") -> tuple[Thesis, float]:
        s, i = aligned(series, index)
        ms = metrics_for(s, i, source)
        prior = baseline_prob(ms)
        if self.model is not None and self.model.trusted:
            ml = self.model.predict(s, i)
            if ml is not None:
                prior = ml
        th = Judge(self.ledger).decide(ticker, prior, run_debate(ticker, self.facts_for(ticker), ms, self.agents))
        vol = next((m.value for m in ms if m.name == "annual_vol"), 0.3)
        return th, vol

    def analyze(self, prices: dict[str, pd.Series], index: pd.Series, source: str = "yfinance") -> Analysis:
        theses: dict[str, Thesis] = {}
        cands: list[Candidate] = []
        for t, series in prices.items():
            th, vol = self.analyze_one(t, series, index, source)
            theses[t] = th
            cands.append(Candidate(ticker=t, probability=th.probability, vol=vol))
        portfolio = build_portfolio(cands, self.limits)

        changes = []
        for t, th in theses.items():
            prev = self._last.get(t)
            if prev is None or abs(th.probability - prev.probability) >= 0.005:
                why = [a.text for a in th.accepted_arguments if a.claims]
                changes.append(Change(ticker=t, before=prev.probability if prev else None, after=th.probability,
                                      delta=round(th.probability - (prev.probability if prev else th.prior), 3), why=why[:3]))
        self._last = theses
        ok, msg = self.ledger.verify_chain()
        return Analysis(theses=theses, portfolio=portfolio, held=list(self.held),
                        security_log=list(self.quarantine.security_log), changes=changes,
                        ledger_ok=ok, ledger_msg=msg, data_source=source,
                        model=(self.model.report | {"trusted": self.model.trusted}) if self.model else {})
