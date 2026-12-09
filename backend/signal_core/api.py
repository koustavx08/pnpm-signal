"""FastAPI layer. Run: uvicorn signal_core.api:app --reload  (SIGNAL_SOURCE=synthetic for offline)."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import native, newsfeed
from .desk import Analysis, Desk
from .llm_agents import LLMExtractor, LLMNarrator, llm_agents
from .llm_client import ChatClient, PromptGuard, load_dotenv
from .market import PriceSource, SyntheticSource, YFinanceSource
from .models import Document, Tier
from .schemas import AnalyzeBody, IngestBody
from .security import RateLimit, SecurityHeaders
from .service import Analyzer, NewsIngestor, ingest_payload
from .shocks import SHOCKS
from .universe import UNIVERSE
from .watcher import Alert, PriceWatcher

BACKEND = Path(__file__).resolve().parents[1]
WATCH8 = [
    "HDFCBANK.NS",
    "ICICIBANK.NS",
    "RELIANCE.NS",
    "INFY.NS",
    "TCS.NS",
    "BAJFINANCE.NS",
    "DLF.NS",
    "ADANIENT.NS",
]  # the dashboard's list


def _tier(v: str | int, source: str = "") -> Tier:
    if str(v).upper() == "AUTO":
        return newsfeed.tier_for(newsfeed.domain(source))
    try:
        return Tier(int(v)) if str(v).isdigit() else Tier[str(v).upper()]
    except (KeyError, ValueError) as e:
        raise HTTPException(422, f"unknown tier {v!r}; use EXCHANGE, MAJOR_NEWS, AGGREGATOR, SOCIAL or UNKNOWN") from e


def _build_desk(llm: ChatClient | None) -> Desk:
    if llm is None:
        return Desk()
    fast = (
        llm.with_model(os.environ["LLM_FAST_MODEL"]) if os.getenv("LLM_FAST_MODEL") else llm
    )  # extraction is high-volume: use a quick model
    guard = PromptGuard(llm) if os.getenv("LLM_GUARD_MODEL") else None
    return Desk(extractor=LLMExtractor(fast), agents=llm_agents(llm), guard=guard, narrator=LLMNarrator(llm))


def _add_security(app: FastAPI) -> None:
    # same-origin by default (the dashboard is served by this process, and Vite proxies /api in dev); opt in to other origins explicitly
    origins = [o.strip() for o in os.getenv("SIGNAL_CORS_ORIGINS", "").split(",") if o.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["content-type"])
    app.add_middleware(SecurityHeaders)


def _serve_dashboard(app: FastAPI) -> None:
    """Single-service deploy: serve the built dashboard from the same process (no CORS, one URL)."""
    dist = Path(os.getenv("SIGNAL_STATIC", BACKEND.parent / "frontend" / "dist"))
    if not (dist / "index.html").exists():
        return
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        f = (dist / path).resolve()
        if path and f.is_file() and dist.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(dist / "index.html")


def create_app(
    source: PriceSource | None = None,
    desk: Desk | None = None,
    watch: bool = False,
    watch_interval: float = 60.0,
    llm: ChatClient | None = None,
) -> FastAPI:
    src = source or (SyntheticSource() if os.getenv("SIGNAL_SOURCE") == "synthetic" else YFinanceSource())
    desk = desk or _build_desk(llm)
    tickers = list(UNIVERSE.values())[:15]  # background watch list; any ticker can be analysed on demand
    watcher = PriceWatcher(src, desk, tickers, interval_s=watch_interval)
    analyzer = Analyzer(desk, src, BACKEND / ".cache" / "forecast_log.jsonl")
    news = NewsIngestor(desk, tickers)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        task = asyncio.create_task(watcher.run()) if watch else None
        if os.getenv("SIGNAL_PREWARM", "1" if llm else "0") == "1":  # debate the watchlist once so the first dashboard load is cached
            asyncio.get_running_loop().run_in_executor(None, analyzer.run_quietly, WATCH8)
        yield
        if task:
            task.cancel()

    app = FastAPI(title="Signal research desk", lifespan=lifespan)
    _add_security(app)
    limited = [Depends(RateLimit(int(os.getenv("SIGNAL_RATE_LIMIT", "60"))))]
    app.state.desk, app.state.watcher, app.state.source = desk, watcher, src

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "data_source": src.name,
            "watching": watcher.running,
            "docs": len(desk.ledger.all()),
            "llm": f"{llm.model} via {llm.base_url}" if llm else "offline rules (no API key set)",
            "native": native.version(),
            "debate": desk.stats,
            "llm_usage": llm.usage if llm else None,
            "llm_last_model": llm.last_model if llm else None,
            "llm_fallbacks": getattr(desk.extractor, "fallbacks", 0),
            "prewarmed": analyzer.prewarmed.is_set(),
        }

    _research_routes(app, desk, analyzer, news, tickers, limited)
    _ledger_routes(app, desk)
    _alert_routes(app, watcher, limited)
    _serve_dashboard(app)
    return app


def _research_routes(app: FastAPI, desk: Desk, analyzer: Analyzer, news: NewsIngestor, tickers: list[str], limited: list[Any]) -> None:
    """Feed ingestion, shocks, news refresh and the analysis run."""
    report_path = BACKEND / "forecast_report.json"

    @app.get("/api/universe")
    def universe() -> dict[str, str]:
        return UNIVERSE

    @app.get("/api/prices/{ticker}")
    def price_history(ticker: str) -> dict[str, Any]:
        if ticker not in set(UNIVERSE.values()):
            raise HTTPException(404, "unknown ticker")
        return analyzer.price_series(ticker)

    @app.post("/api/ingest", dependencies=limited)
    def ingest(body: IngestBody) -> dict[str, Any]:
        res = desk.ingest(source=body.source, tier=_tier(body.tier, body.source), text=body.text, title=body.title, url=body.url)
        return ingest_payload(res)

    @app.post("/api/shock/{kind}", dependencies=limited)
    def shock(kind: str) -> dict[str, Any]:
        if kind not in SHOCKS:
            raise HTTPException(404, f"unknown shock; choose from {sorted(SHOCKS)}")
        return ingest(IngestBody(**{**SHOCKS[kind], "tier": int(SHOCKS[kind]["tier"])}))

    @app.post("/api/news/refresh", dependencies=limited)
    def news_refresh(max_items: int = 16, per_company: int = 3) -> dict[str, Any]:
        return news.refresh(max_items, per_company)

    @app.get("/api/forecast/scorecard")
    def scorecard() -> dict[str, Any]:
        """Walk-forward backtest of the forecast models plus a count of live forecasts logged for later scoring."""
        rep = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
        return {"backtest": rep, "live_forecasts_logged": analyzer.logged_forecasts()}

    @app.post("/api/analyze", dependencies=limited)
    def analyze(body: AnalyzeBody | None = None) -> Analysis:
        return analyzer.run(body.tickers if body and body.tickers else tickers, body.deep if body else None)


def _ledger_routes(app: FastAPI, desk: Desk) -> None:
    """Read-only access to the evidence ledger, its Merkle proofs and the export for `signal_verify`."""

    @app.get("/api/doc/{doc_id}")
    def doc(doc_id: str) -> Document:
        d = desk.ledger.get(doc_id)
        if not d:
            raise HTTPException(404, "no such document")
        return d

    @app.get("/api/ledger")
    def ledger() -> list[dict[str, Any]]:
        return [
            {
                "doc_id": d.doc_id,
                "source": d.source,
                "tier": int(d.tier),
                "title": d.title,
                "tainted": d.tainted,
                "entry_hash": d.entry_hash,
                "preview": d.text[:160],
            }
            for d in desk.ledger.all()
        ]

    @app.get("/api/ledger/export")
    def ledger_export() -> dict[str, Any]:
        """Full ledger plus its anchor, for independent verification: `signal_verify chain ledger.json`."""
        return {"docs": [d.model_dump(mode="json") for d in desk.ledger.all()], "anchor": desk.ledger.anchor()}

    @app.get("/api/ledger/verify")
    def verify() -> dict[str, Any]:
        ok, msg = desk.ledger.verify_chain()
        return {"ok": ok, "message": msg, "anchor": desk.ledger.anchor()}

    @app.get("/api/ledger/proof/{doc_id}")
    def proof(doc_id: str) -> dict[str, Any]:
        p = desk.ledger.proof(doc_id)
        if not p:
            raise HTTPException(404, "no such document")
        return {**p, "valid": desk.ledger.verify_proof(p)}


def _alert_routes(app: FastAPI, watcher: PriceWatcher, limited: list[Any]) -> None:
    """Price-watch alerts, a manual tick and the Server-Sent Events stream."""

    @app.get("/api/alerts")
    def alerts() -> list[Alert]:
        return list(watcher.alerts)

    @app.post("/api/watch/tick", dependencies=limited)
    def tick() -> list[Alert]:
        return watcher.tick()

    @app.get("/api/alerts/stream")
    async def stream() -> StreamingResponse:
        q = watcher.subscribe()

        async def events() -> AsyncIterator[str]:
            try:
                yield "retry: 3000\n\n"
                while True:
                    try:
                        a = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"event: alert\ndata: {json.dumps(a.model_dump())}\n\n"
                    except TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                watcher.unsubscribe(q)

        return StreamingResponse(events(), media_type="text/event-stream")


def _default_app() -> FastAPI:
    load_dotenv(BACKEND / ".env", BACKEND.parent / ".env")
    return create_app(watch=os.getenv("SIGNAL_WATCH", "0") == "1", llm=ChatClient.from_env())


app = _default_app()
