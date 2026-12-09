from __future__ import annotations

from enum import IntEnum
from typing import Literal

from pydantic import BaseModel, Field


class Tier(IntEnum):
    """Source trust tier. Lower is more trustworthy."""

    EXCHANGE = 1  # NSE/BSE filings, RBI, SEBI, company IR
    MAJOR_NEWS = 2  # established financial press
    AGGREGATOR = 3  # aggregators, blogs with editorial process
    SOCIAL = 4  # social media, forums, messaging groups
    UNKNOWN = 5


class Document(BaseModel):
    doc_id: str
    source: str  # publisher / domain, used for independence checks
    url: str = ""
    tier: Tier
    title: str = ""
    text: str  # sanitized text: exactly what downstream agents may see
    raw_hash: str  # hash of the original, pre-sanitization text
    content_hash: str  # hash of `text`
    prev_hash: str
    entry_hash: str
    tainted: bool = False  # True if the scanner found injection attempts


class Claim(BaseModel):
    """An agent assertion. Unsourced claims do not exist in Signal."""

    text: str
    doc_id: str
    quote: str


VerifyStatus = Literal["verified", "doc_not_found", "quote_not_found", "number_mismatch", "not_entailed"]


class VerifiedClaim(BaseModel):
    claim: Claim
    status: VerifyStatus
    ok: bool
    start: int | None = None  # offsets into the document text, for click-to-highlight
    end: int | None = None
    match: Literal["exact", "fuzzy", "none"] = "none"
    score: float = 0.0
    detail: str = ""


class Fact(BaseModel):
    """Structured output of the quarantined extractor."""

    entity: str
    ticker: str
    event_type: str
    summary: str
    quote: str
    doc_id: str = ""


class Finding(BaseModel):
    kind: str  # e.g. prompt_injection, hidden_text, hype, bidi
    detail: str
    severity: float = Field(ge=0, le=1)


class Metric(BaseModel):
    name: str
    value: float
    source: str  # e.g. "yfinance"
