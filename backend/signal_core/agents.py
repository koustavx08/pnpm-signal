"""Debate agents and the Judge.

Agents argue from ACCEPTED facts only (they never see raw text). Every text-derived
claim carries {doc_id, quote}; the Judge runs the verifier and discards any argument
whose claims fail. Numeric evidence (momentum, volatility) is a `Metric` sourced to
the market-data provider, not a document claim.

These are deterministic offline implementations. `LLMAgent` variants plug in behind
the same `argue()` interface once an API key is available.
"""

from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel

from .ledger import Ledger
from .llm import NEGATIVE
from .models import Claim, Fact, VerifiedClaim
from .universe import SECTOR
from .verifier import verify_claim

Stance = Literal["bull", "bear", "risk"]

IMPACT = {"fraud": 1.0, "default": 1.0, "regulatory_action": 0.6, "rate_hike": 0.4, "rate_cut": 0.4, "earnings": 0.5}
RATE_SENSITIVE = {"Realty", "Auto", "Financials"}
_POS = ("rose", "rise", "up ", "growth", "beat", "record", "jump", "surge", "gain", "higher", "profit of", "wins", "won")
_NEG = ("fell", "fall", "decline", "drop", "miss", "loss", "slump", "lower", "weak", "down ", "cut guidance")


class Metric(BaseModel):
    name: str
    value: float
    source: str  # e.g. "yfinance"


class Argument(BaseModel):
    agent: str
    stance: Stance
    text: str
    claims: list[Claim] = []
    metrics: list[Metric] = []
    weight: float  # signed contribution to the thesis (bull +, bear/risk -)
    round: int = 1  # 1 = opening statements, 2 = rebuttals and concessions
    kind: Literal["opening", "rebuttal", "concession"] = "opening"
    replies_to: str = ""  # which agent this answers


def fact_sentiment(fact: Fact) -> float:
    """Signed sentiment in [-1, 1] for a fact. Deterministic."""
    et, low = fact.event_type, fact.quote.lower()
    if et in NEGATIVE:
        return -1.0
    if et in {"rate_hike", "rate_cut"}:
        sector = SECTOR.get(fact.ticker, "")
        sign = -1.0 if et == "rate_hike" else 1.0
        return sign if sector in RATE_SENSITIVE else sign * 0.3
    pos = sum(k in low for k in _POS)
    neg = sum(k in low for k in _NEG)
    if pos == neg:
        return 0.0
    return 1.0 if pos > neg else -1.0


class Agent(Protocol):
    name: str

    def argue(self, ticker: str, facts: list[Fact], metrics: list[Metric]) -> list[Argument]: ...


def _arg_from_fact(agent: str, stance: Stance, f: Fact, sentiment: float) -> Argument:
    w = IMPACT.get(f.event_type, 0.3) * abs(sentiment)
    return Argument(
        agent=agent,
        stance=stance,
        text=f"{f.entity}: {f.event_type.replace('_', ' ')}. {f.summary}",
        claims=[Claim(text=f.summary, doc_id=f.doc_id, quote=f.quote)],
        weight=w if stance == "bull" else -w,
    )


class BullAgent:
    name = "bull"

    def argue(self, ticker: str, facts: list[Fact], metrics: list[Metric]) -> list[Argument]:
        out = [_arg_from_fact(self.name, "bull", f, s) for f in facts if (s := fact_sentiment(f)) > 0]
        mom = next((m for m in metrics if m.name == "excess_momentum_63d"), None)
        if mom and mom.value > 0:
            out.append(
                Argument(
                    agent=self.name,
                    stance="bull",
                    metrics=[mom],
                    weight=0.15,
                    text=f"Price momentum is {mom.value:+.1%} vs the Nifty over ~3 months.",
                )
            )
        return out

    def rebut(self, ticker: str, facts: list[Fact], metrics: list[Metric], opening: list[Argument]) -> list[Argument]:
        bear = _opp(opening, "bear")
        mine = [a for a in opening if a.stance == "bull" and a.claims]
        if bear and not mine:
            return [_concede(self.name, "bull", "bear", "Bull concedes: no verified positive evidence answers the bear's cited facts.")]
        if len(_docs(bear)) == 1 and bear:
            return [
                Argument(
                    agent=self.name,
                    stance="bull",
                    text="The bear case rests on a single document; it has not been confirmed by a second source.",
                    weight=0.03,
                    round=2,
                    kind="rebuttal",
                    replies_to="bear",
                )
            ]
        return []


class BearAgent:
    name = "bear"

    def argue(self, ticker: str, facts: list[Fact], metrics: list[Metric]) -> list[Argument]:
        out = [_arg_from_fact(self.name, "bear", f, s) for f in facts if (s := fact_sentiment(f)) < 0]
        mom = next((m for m in metrics if m.name == "excess_momentum_63d"), None)
        if mom and mom.value < 0:
            out.append(
                Argument(
                    agent=self.name,
                    stance="bear",
                    metrics=[mom],
                    weight=-0.15,
                    text=f"Price momentum is {mom.value:+.1%} vs the Nifty over ~3 months.",
                )
            )
        return out

    def rebut(self, ticker: str, facts: list[Fact], metrics: list[Metric], opening: list[Argument]) -> list[Argument]:
        bull = _opp(opening, "bull")
        mine = [a for a in opening if a.stance == "bear" and a.claims]
        if bull and not mine:
            return [_concede(self.name, "bear", "bull", "Bear concedes: no verified negative evidence answers the bull's cited facts.")]
        if len(_docs(bull)) == 1 and bull:
            return [
                Argument(
                    agent=self.name,
                    stance="bear",
                    text="The bull case rests on a single document; it has not been confirmed by a second source.",
                    weight=-0.03,
                    round=2,
                    kind="rebuttal",
                    replies_to="bull",
                )
            ]
        return []


def _docs(args: list[Argument]) -> set[str]:
    return {c.doc_id for a in args for c in a.claims}


def _opp(opening: list[Argument], stance: str) -> list[Argument]:
    return [a for a in opening if a.stance == stance and a.claims]


def _concede(agent: str, stance: Stance, to: str, why: str) -> Argument:
    return Argument(agent=agent, stance=stance, text=why, weight=0.0, round=2, kind="concession", replies_to=to)


class RiskAgent:
    """Skeptic: argues from volatility and uncertainty, never from hype."""

    name = "risk"

    def argue(self, ticker: str, facts: list[Fact], metrics: list[Metric]) -> list[Argument]:
        vol = next((m for m in metrics if m.name == "annual_vol"), None)
        out: list[Argument] = []
        if vol and vol.value > 0.35:
            out.append(
                Argument(
                    agent=self.name,
                    stance="risk",
                    metrics=[vol],
                    weight=-0.10,
                    text=f"Annualised volatility is high at {vol.value:.0%}; outcomes are widely dispersed.",
                )
            )
        if not facts:
            out.append(
                Argument(
                    agent=self.name,
                    stance="risk",
                    weight=-0.05,
                    text="No verified evidence supports a directional view; the forecast stays near the base rate.",
                )
            )
        return out

    def rebut(self, ticker: str, facts: list[Fact], metrics: list[Metric], opening: list[Argument]) -> list[Argument]:
        if _opp(opening, "bull") and _opp(opening, "bear"):
            return [
                Argument(
                    agent=self.name,
                    stance="risk",
                    text="Verified evidence points both ways, so the range is wider and the forecast stays close to the base rate.",
                    weight=-0.02,
                    round=2,
                    kind="rebuttal",
                    replies_to="judge",
                )
            ]
        return []


DEFAULT_AGENTS: list[Agent] = [BullAgent(), BearAgent(), RiskAgent()]


class Thesis(BaseModel):
    ticker: str
    horizon: str = "4 weeks, vs Nifty 50"
    prior: float
    adjustment: float
    probability: float
    interval: tuple[float, float]
    direction: Literal["outperform", "underperform", "neutral"]
    thesis: str
    accepted_arguments: list[Argument]
    dropped_arguments: list[dict]  # arguments removed because a citation failed
    verified: list[VerifiedClaim]
    citation_accuracy: float
    reasoning: str = ""  # the Judge's plain-language reasoning (model-written when available; numbers are code-checked)
    rounds: int = 1
    engine: Literal["ai", "rules"] = "rules"  # who argued: LLM agents or the deterministic offline agents


@dataclass
class Judge:
    ledger: Ledger
    max_adjust: float = 0.10
    gain: float = 0.08
    entails: object = None  # optional (claim, quote) -> bool
    narrator: Any = None  # optional: .write(ticker, p, direction, kept) -> str | None

    def decide(self, ticker: str, prior: float, arguments: list[Argument]) -> Thesis:
        kept: list[Argument] = []
        dropped: list[dict] = []
        verified: list[VerifiedClaim] = []
        all_checked = 0
        for a in arguments:
            results = [verify_claim(c, self.ledger, self.entails) for c in a.claims]  # type: ignore[arg-type]
            all_checked += len(results)
            verified.extend(results)
            bad = [r for r in results if not r.ok]
            if bad:
                dropped.append({"agent": a.agent, "text": a.text, "reasons": [r.status for r in bad]})
            else:
                kept.append(a)
        net = sum(a.weight for a in kept)
        adj = max(-self.max_adjust, min(self.max_adjust, self.gain * math.tanh(net)))
        p = max(0.05, min(0.95, prior + adj))
        n_ev = sum(len(a.claims) for a in kept)
        w = 0.15 / math.sqrt(1 + n_ev)
        direction: Literal["outperform", "underperform", "neutral"] = (
            "outperform" if p > 0.55 else "underperform" if p < 0.45 else "neutral"
        )
        ok_count = sum(r.ok for r in verified)
        acc = ok_count / len(verified) if verified else 1.0
        return Thesis(
            ticker=ticker,
            prior=round(prior, 3),
            adjustment=round(adj, 3),
            probability=round(p, 3),
            interval=(round(max(0.0, p - w), 3), round(min(1.0, p + w), 3)),
            direction=direction,
            thesis=self._write(ticker, p, direction, kept),
            accepted_arguments=kept,
            dropped_arguments=dropped,
            verified=verified,
            citation_accuracy=round(acc, 3),
            reasoning=self._reason(ticker, p, direction, kept),
            rounds=max((a.round for a in kept), default=1),
        )

    def _reason(self, ticker: str, p: float, direction: str, kept: list[Argument]) -> str:
        if self.narrator is not None:
            try:
                txt = self.narrator.write(ticker, round(p, 3), direction, kept)
            except Exception:
                txt = None
            if txt:
                return txt
        return ""

    @staticmethod
    def _write(ticker: str, p: float, direction: str, kept: list[Argument]) -> str:
        head = f"{ticker}: {p:.0%} probability to {'beat' if p >= 0.5 else 'lag'} the Nifty 50 over 4 weeks ({direction})."
        lines = []
        for a in kept:
            cite = "".join(f" [{c.doc_id}]" for c in a.claims)
            lines.append(f"- ({a.stance}) {a.text}{cite}")
        return head + ("\n" + "\n".join(lines) if lines else "\n- No verified evidence beyond the statistical baseline.")


def run_debate(ticker: str, facts: list[Fact], metrics: list[Metric], agents: list[Agent] | None = None) -> list[Argument]:
    """Round 1: opening statements. Round 2: each agent reads the others' openings and rebuts or concedes."""
    ags = agents or DEFAULT_AGENTS
    # each round's agents are independent, so run them concurrently (LLM calls take 20s+ each)
    with ThreadPoolExecutor(max_workers=max(1, len(ags))) as ex:
        out: list[Argument] = [a for r in ex.map(lambda ag: ag.argue(ticker, facts, metrics), ags) for a in r]
        opening = list(out)
        rebutting = [ag for ag in ags if hasattr(ag, "rebut")]
        out += [a for r in ex.map(lambda ag: ag.rebut(ticker, facts, metrics, opening), rebutting) for a in r]
    return out
