"""The research desk: ties quarantine, debate, forecast and risk together.

`ingest()` adds a feed item (what judges do live). `analyze()` re-runs everything
and returns what changed versus the previous run, so the UI can show "what moved and why".
"""

from __future__ import annotations

import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import pandas as pd
from pydantic import BaseModel

from .agents import Argument, Judge, Thesis, run_debate
from .forecast import baseline_prob, metrics_for
from .ledger import Ledger
from .llm import Extractor
from .market import aligned
from .ml import MLBaseline
from .models import Fact, Tier
from .quarantine import IngestResult, Quarantine
from .risk import Candidate, Limits, PortfolioReport, build_portfolio

MIN_REPORTED_CHANGE = 0.005  # probability moves smaller than this are noise
MAX_REASONS = 3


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
    narrator: object | None = None  # optional LLM voice for the Judge's reasoning
    workers: int = 8  # stocks debated in parallel when agents are LLM-backed

    def __post_init__(self):
        self.quarantine = Quarantine(self.ledger, self.extractor, self.guard)
        self._feed_lock = threading.Lock()  # accepted and held facts are updated together
        self.accepted: list[Fact] = []
        self.held: list[dict] = []
        self._last: dict[str, Thesis] = {}
        self._cache: dict[str, tuple[str, Thesis, float]] = {}  # ticker -> (evidence key, thesis, vol); thesis.engine says who argued
        self.stats = {"debated": 0, "reused": 0}

    # --- feed -----------------------------------------------------------
    def ingest(self, *, source: str, tier: Tier, text: str, title: str = "", url: str = "") -> IngestResult:
        with self._feed_lock:
            res = self.quarantine.ingest(source=source, tier=tier, text=text, title=title, url=url)
            self.accepted.extend(res.accepted)
            for h in [*res.held, *res.dropped]:
                self.held.append(
                    {
                        "doc_id": res.doc.doc_id,
                        "source": res.doc.source,
                        "tier": int(res.doc.tier),
                        "ticker": h.fact.ticker,
                        "event": h.fact.event_type,
                        "text": h.fact.summary,
                        "reason": h.reason,
                    }
                )
            self._promote()
            return res

    def _promote(self) -> None:
        """A held fact becomes accepted once later sources corroborate it."""
        still = []
        for held in self.held:
            fact = self._corroborated(held)
            if fact:
                self.accepted.append(fact)
            else:
                still.append(held)
        self.held = still

    def _corroborated(self, held: dict) -> Fact | None:
        """The held fact if it can now be trusted, otherwise None."""
        if held["reason"].startswith("extractor"):
            return None  # it failed citation checking; more sources cannot fix that
        doc = self.ledger.get(held["doc_id"])
        fact = self.quarantine.find_fact(held["doc_id"], held["event"], held["ticker"])
        if not doc or not fact or fact in self.accepted or self.quarantine.hold_reason(fact, doc) is not None:
            return None
        return fact

    def facts_for(self, ticker: str) -> list[Fact]:
        out = []
        for f in self.accepted:
            if f.ticker == ticker:
                out.append(f)
            elif f.ticker == "MACRO":
                out.append(f.model_copy(update={"ticker": ticker}))
        return out

    # --- analysis -------------------------------------------------------
    def _prepare(self, ticker: str, series: pd.Series, index: pd.Series, source: str):
        s, i = aligned(series, index)
        ms = metrics_for(s, i, source)
        prior = baseline_prob(ms)
        if self.model is not None and self.model.trusted:
            ml = self.model.predict(s, i)
            if ml is not None:
                prior = ml
        facts = self.facts_for(ticker)
        key = hashlib.sha1(
            repr(
                (round(prior, 3), [(m.name, round(m.value, 3)) for m in ms], sorted((f.doc_id, f.event_type, f.quote) for f in facts))
            ).encode(),
            usedforsecurity=False,
        ).hexdigest()
        vol = next((m.value for m in ms if m.name == "annual_vol"), 0.3)
        return ms, prior, facts, key, vol

    def _uses_ai(self, facts, deep: bool) -> bool:
        # LLM agents only run when there is evidence to argue about and the caller asked for a deep debate
        return bool(self.agents and facts and deep)

    def _debate(self, ticker: str, facts, ms, deep: bool = True) -> list[Argument]:
        return run_debate(ticker, facts, ms, self.agents if self._uses_ai(facts, deep) else None)

    def _judge(self, ticker: str, prior: float, args: list[Argument], ai: bool = False) -> Thesis:
        th = Judge(self.ledger, narrator=self.narrator if ai else None).decide(ticker, prior, args)
        th.engine = "ai" if ai else "rules"
        return th

    def analyze_one(self, ticker: str, series: pd.Series, index: pd.Series, source: str = "yfinance") -> tuple[Thesis, float]:
        ms, prior, facts, key, vol = self._prepare(ticker, series, index, source)
        hit = self._cache.get(ticker)
        if hit and hit[0] == key:
            self.stats["reused"] += 1
            return hit[1], hit[2]
        th = self._judge(ticker, prior, self._debate(ticker, facts, ms), self._uses_ai(facts, True))
        self.stats["debated"] += 1
        self._cache[ticker] = (key, th, vol)
        return th, vol

    def analyze(self, prices: dict[str, pd.Series], index: pd.Series, source: str = "yfinance", deep: set[str] | None = None) -> Analysis:
        """`deep` = tickers that get the (slow, rate-limited) AI debate; None means all of them. Everything else is
        debated by the free deterministic agents. An AI result already cached for unchanged evidence is kept."""
        theses = self._research(prices, index, source, deep)
        candidates = [Candidate(ticker=t, probability=th.probability, vol=self._cache[t][2]) for t, th in theses.items()]
        changes = self._changes_since_last_run(theses)
        self._last = theses
        ok, msg = self.ledger.verify_chain()
        return Analysis(
            theses=theses,
            portfolio=build_portfolio(candidates, self.limits),
            held=list(self.held),
            security_log=list(self.quarantine.security_log),
            changes=changes,
            ledger_ok=ok,
            ledger_msg=msg,
            data_source=source,
            model=(self.model.report | {"trusted": self.model.trusted}) if self.model else {},
        )

    def _research(self, prices: dict[str, pd.Series], index: pd.Series, source: str, deep: set[str] | None) -> dict[str, Thesis]:
        """One thesis per stock, debating again only where the cached one is out of date."""
        prep = {t: self._prepare(t, series, index, source) for t, series in prices.items()}
        ai_for = {t: self._uses_ai(prep[t][2], deep is None or t in deep) for t in prices}

        def is_current(t: str) -> bool:
            hit = self._cache.get(t)
            return bool(hit and hit[0] == prep[t][3] and (hit[1].engine == "ai" or not ai_for[t]))

        stale = [t for t in prices if not is_current(t)]
        # debates (LLM calls) run in parallel; ledger-touching judging stays on this thread
        with ThreadPoolExecutor(max_workers=max(1, self.workers)) as ex:
            debates = dict(zip(stale, ex.map(lambda t: self._debate(t, prep[t][2], prep[t][0], ai_for[t]), stale)))
        for t, args in debates.items():
            _, prior, _, key, vol = prep[t]
            self._cache[t] = (key, self._judge(t, prior, args, ai_for[t]), vol)
        self.stats["debated"] += len(debates)
        self.stats["reused"] += len(prices) - len(debates)
        return {t: self._cache[t][1] for t in prices}

    def _changes_since_last_run(self, theses: dict[str, Thesis]) -> list[Change]:
        changes = []
        for t, th in theses.items():
            prev = self._last.get(t)
            if prev is not None and abs(th.probability - prev.probability) < MIN_REPORTED_CHANGE:
                continue
            baseline = prev.probability if prev else th.prior
            why = [a.text for a in th.accepted_arguments if a.claims][:MAX_REASONS]
            changes.append(
                Change(
                    ticker=t,
                    before=prev.probability if prev else None,
                    after=th.probability,
                    delta=round(th.probability - baseline, 3),
                    why=why,
                )
            )
        return changes
