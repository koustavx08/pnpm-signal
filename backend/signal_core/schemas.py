"""Request bodies for the HTTP API, with size caps (input feeds an LLM and an append-only ledger)."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class IngestBody(BaseModel):
    # size caps: ingest feeds an LLM and an append-only ledger, so unbounded input is a cost and memory hole
    source: str = Field(max_length=200)
    text: str = Field(max_length=20_000)
    tier: str | int = "AUTO"  # AUTO: infer from the source domain (rbi.org.in -> exchange/regulator, x.com -> social, unknown -> weakest)
    title: str = Field("", max_length=300)
    url: str = Field("", max_length=500)


Ticker = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9&.\-]{1,20}$")]


class AnalyzeBody(BaseModel):
    tickers: list[Ticker] | None = Field(None, max_length=60)  # each ticker is a market-data fetch
    deep: list[Ticker] | None = Field(
        None, max_length=60
    )  # tickers that get the AI debate (rate-limited LLM); omitted = all; others use the free rule-based debate


class BetBody(BaseModel):
    # the signed bytes plus the key and signature, base64; caps sit just above the ML-DSA-65 sizes
    payload: str = Field(max_length=1_000)
    public_key: str = Field(max_length=2_700)
    signature: str = Field(max_length=4_500)


class TipBody(BaseModel):
    text: str = Field(min_length=1, max_length=2_000)
