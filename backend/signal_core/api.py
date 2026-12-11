"""FastAPI layer. Run: uvicorn signal_core.api:app --reload  (SIGNAL_SOURCE=synthetic for offline)."""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import native, newsfeed, pqc
from .bets import BetDesk, BetRejected
from .desk import Desk
from .llm_agents import LLMExtractor, LLMNarrator, llm_agents
from .llm_client import ChatClient, PromptGuard, load_dotenv
from .market import PriceSource, SyntheticSource, YFinanceSource
from .models import Tier
from .schemas import AnalyzeBody, BetBody, IngestBody, TipBody
from .security import RateLimit, SecurityHeaders
from .service import Analyzer, MarketDataUnavailable, NewsIngestor, ingest_payload
from .shocks import SHOCKS
from .tips import check_tip
from .universe import UNIVERSE
from .watcher import PriceWatcher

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
    def spa(path: str):
        f = (dist / path).resolve()
        if path and f.is_file() and dist.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(dist / "index.html")


def _paused_dependencies(source: PriceSource, llm: ChatClient | None) -> list[str]:
    """Outbound services currently skipped by their circuit breaker."""
    paused = [source.name] if (b := getattr(source, "breaker", None)) and b.is_open else []
    return paused + [model for model, breaker in (llm.breakers if llm else {}).items() if breaker.is_open]


def _add_system_routes(app: FastAPI, desk: Desk, watcher: PriceWatcher, analyzer: Analyzer, llm: ChatClient | None) -> None:
    @app.get("/api/health")
    def health():
        return {
            "ok": True,
            "data_source": analyzer.source.name,
            "watching": watcher.running,
            "docs": len(desk.ledger.all()),
            "llm": f"{llm.model} via {llm.base_url}" if llm else "offline rules (no API key set)",
            "native": native.version(),
            "debate": desk.stats,
            "llm_usage": llm.usage if llm else None,
            "llm_last_model": llm.last_model if llm else None,
            "llm_fallbacks": getattr(desk.extractor, "fallbacks", 0),
            "prewarmed": analyzer.prewarmed.is_set(),
            "paused": _paused_dependencies(analyzer.source, llm),
        }

    @app.get("/api/universe")
    def universe():
        return UNIVERSE

    @app.get("/api/prices/{ticker}")
    def price_history(ticker: str):
        if ticker not in set(UNIVERSE.values()):
            raise HTTPException(404, "unknown ticker")
        return analyzer.price_series(ticker)


def _add_feed_routes(app: FastAPI, desk: Desk, news: NewsIngestor, limited: list) -> None:
    @app.post("/api/ingest", dependencies=limited)
    def ingest(body: IngestBody):
        res = desk.ingest(source=body.source, tier=_tier(body.tier, body.source), text=body.text, title=body.title, url=body.url)
        return ingest_payload(res)

    @app.post("/api/shock/{kind}", dependencies=limited)
    def shock(kind: str):
        if kind not in SHOCKS:
            raise HTTPException(404, f"unknown shock; choose from {sorted(SHOCKS)}")
        return ingest(IngestBody(**{**SHOCKS[kind], "tier": int(SHOCKS[kind]["tier"])}))

    @app.post("/api/check-tip", dependencies=limited)
    def tip(body: TipBody):
        return check_tip(desk, body.text)

    @app.post("/api/news/refresh", dependencies=limited)
    def news_refresh(max_items: int = Query(16, ge=1, le=40), per_company: int = Query(3, ge=1, le=5)):
        return news.refresh(max_items, per_company)


def _add_forecast_routes(app: FastAPI, analyzer: Analyzer, tickers: list[str], limited: list) -> None:
    report_path = BACKEND / "forecast_report.json"

    @app.get("/api/forecast/scorecard")
    def scorecard():
        """Walk-forward backtest of the forecast models plus a count of live forecasts logged for later scoring."""
        rep = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
        return {"backtest": rep, "live_forecasts_logged": analyzer.logged_forecasts()}

    @app.post("/api/analyze", dependencies=limited)
    def analyze(body: AnalyzeBody | None = None):
        return analyzer.run(body.tickers if body and body.tickers else tickers, body.deep if body else None)


def _add_ledger_routes(app: FastAPI, desk: Desk) -> None:
    @app.get("/api/doc/{doc_id}")
    def doc(doc_id: str):
        d = desk.ledger.get(doc_id)
        if not d:
            raise HTTPException(404, "no such document")
        return d

    @app.get("/api/ledger")
    def ledger():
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
    def ledger_export():
        """Full ledger plus its anchor, for independent verification: `signal_verify chain ledger.json`."""
        return {"docs": [d.model_dump(mode="json") for d in desk.ledger.all()], "anchor": desk.ledger.anchor()}

    @app.get("/api/ledger/verify")
    def verify():
        ok, msg = desk.ledger.verify_chain()
        return {"ok": ok, "message": msg, "anchor": desk.ledger.anchor()}

    @app.get("/api/ledger/proof/{doc_id}")
    def proof(doc_id: str):
        p = desk.ledger.proof(doc_id)
        if not p:
            raise HTTPException(404, "no such document")
        return {**p, "valid": desk.ledger.verify_proof(p)}


def _build_bets(analyzer: Analyzer) -> BetDesk:
    def last_price(ticker: str) -> tuple[float, str]:
        series = analyzer.price_series(ticker, points=1)
        return series["close"][-1], series["source"]

    db = os.getenv("SIGNAL_BETS_DB", str(BACKEND / ".cache" / "bets.db"))
    return BetDesk(last_price, db, None if db == ":memory:" else BACKEND / ".cache" / "signing.key")


def _add_bet_routes(app: FastAPI, bets: BetDesk, limited: list) -> None:
    @app.exception_handler(BetRejected)
    def _rejected(_request, exc: BetRejected):
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.exception_handler(pqc.SigningUnavailable)
    def _unsigned(_request, exc: pqc.SigningUnavailable):
        return JSONResponse({"detail": str(exc)}, status_code=503)

    @app.get("/api/signing")
    def signing():
        return bets.info()

    @app.post("/api/bets", dependencies=limited)
    def place_bet(body: BetBody):
        return bets.place(body.payload, body.public_key, body.signature)

    @app.get("/api/seals/{ticker}")
    def forecast_seals(ticker: str):
        return bets.seals(ticker)

    @app.get("/api/bets/{owner}")
    def bet_history(owner: str):
        return bets.history(owner)


def _add_watch_routes(app: FastAPI, watcher: PriceWatcher, limited: list) -> None:
    @app.get("/api/alerts")
    def alerts():
        return list(watcher.alerts)

    @app.post("/api/watch/tick", dependencies=limited)
    def tick():
        return watcher.tick()

    @app.get("/api/alerts/stream")
    async def stream():
        q = watcher.subscribe()

        async def events():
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
    async def lifespan(_app: FastAPI):
        task = asyncio.create_task(watcher.run()) if watch else None
        if os.getenv("SIGNAL_PREWARM", "1" if llm else "0") == "1":  # debate the watchlist once so the first dashboard load is cached
            asyncio.get_running_loop().run_in_executor(None, analyzer.run_quietly, WATCH8)
        yield
        if task:
            task.cancel()

    app = FastAPI(
        title="Signal research desk", lifespan=lifespan, docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json"
    )  # /docs is the dashboard's own architecture paper
    _add_security(app)

    @app.exception_handler(MarketDataUnavailable)
    def _no_market_data(_request, exc: MarketDataUnavailable):
        return JSONResponse({"detail": str(exc)}, status_code=502)

    limited = [Depends(RateLimit(int(os.getenv("SIGNAL_RATE_LIMIT", "60"))))]
    app.state.desk, app.state.watcher, app.state.source = desk, watcher, src
    _add_system_routes(app, desk, watcher, analyzer, llm)
    _add_feed_routes(app, desk, news, limited)
    _add_forecast_routes(app, analyzer, tickers, limited)
    _add_ledger_routes(app, desk)
    _add_watch_routes(app, watcher, limited)
    bets = _build_bets(analyzer)
    analyzer.seal = bets.seal
    _add_bet_routes(app, bets, limited)
    _serve_dashboard(app)  # last: its catch-all route must not shadow the API
    return app


def _default_app() -> FastAPI:
    load_dotenv(BACKEND / ".env", BACKEND.parent / ".env")
    return create_app(watch=os.getenv("SIGNAL_WATCH", "0") == "1", llm=ChatClient.from_env())


app = _default_app()
