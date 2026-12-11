# Signal

**An AI research desk for Indian equities that cites its sources and refuses manipulation.**

Signal researches NSE-listed stocks with a team of AI agents, commits to a probability forecast, ties every claim to a verified passage in a real document, rejects unverified or poisoned inputs, builds a risk-limited **paper** portfolio, and explains the result to a first-time investor in plain English or Hindi.

Built for the PromptWaves hackathon (9–10 December 2026), problem statement *"Signal in the noise"*.

> [!IMPORTANT]
> **Education and research only. Not investment advice.** Paper trading only: no real money, no real trades, no brokerage connection. Forecasts are probabilities, never promises.

## Demo

[![Signal demo: click to watch the full walkthrough on YouTube](docs/media/demo.webp)](https://youtu.be/eapXcQzd_2E)

**[▶ Watch the full walkthrough on YouTube (1:43)](https://youtu.be/eapXcQzd_2E)**. The preview above plays at 3× speed. The video shows the app running locally on live NSE prices with the NVIDIA NIM model: the forecast, a real RBI rate hike being accepted and cited, a fraud rumour being held, a poisoned document being caught, the Hindi explainer, the paper portfolio and the evidence ledger.

**[🌐 Live demo on Render](https://signal-bbzp.onrender.com/)** — try the dashboard, run research on NSE stocks, add news, trigger shock scenarios, and explore the evidence ledger.

## Screenshots

| | |
|---|---|
| ![Research: forecast with uncertainty range, AI debate and 5 of 5 claims verified](docs/media/research.jpg) | ![Kept out: an unverified fraud rumour held, and a prompt injection caught](docs/media/kept-out.jpg) |
| **Research.** The forecast, what moved it, and every claim checked against its source. | **Kept out.** Unverified claims are held with the reason; attacks are stripped and logged. |
| ![Portfolio: holdings within limits, stress scenarios](docs/media/portfolio.jpg) | ![Ledger: hash chain intact, Merkle root and documents](docs/media/ledger.jpg) |
| **Portfolio.** A paper portfolio under hard limits, with stress tests and Monte Carlo. | **Ledger.** Every source in a hash chain with Merkle proofs. |
| ![Landing page](docs/media/landing.jpg) | ![Price watch: unusual-move alerts](docs/media/price-watch.jpg) |
| **Landing page.** The pipeline at a glance. | **Price watch.** Re-runs the research when a stock moves unusually. |

## Contents

- [Demo](#demo)
- [Screenshots](#screenshots)
- [Design principle](#design-principle)
- [Architecture](#architecture)
- [Requirements coverage](#requirements-coverage)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [API reference](#api-reference)
- [Testing](#testing)
- [Code quality and security](#code-quality-and-security)
- [Deployment](#deployment)
- [Additional features](#additional-features)
- [Results and limitations](#results-and-limitations)
- [Data sources](#data-sources)
- [Models and AI disclosure](#models-and-ai-disclosure)
- [Repository layout](#repository-layout)
- [Disclaimer](#disclaimer)

## Design principle

An AI that cannot show its sources cannot be trusted with financial decisions, and one that reads the open web can be manipulated by anyone who posts there. Signal therefore separates the work: **models propose, deterministic code decides.** Language models read text and write arguments, but every citation check, trust decision, risk limit and portfolio weight is enforced by plain code that a model cannot argue its way around.

## Architecture

```mermaid
flowchart TB
  subgraph IN["Inputs"]
    RSS["RSS fetcher<br/>Google News · RBI · SEBI · ET · Moneycontrol"]
    FEED["Feed box / POST /api/ingest"]
    SHOCK["Shock Lab fixtures"]
    YF[("yfinance prices")]
  end

  subgraph Q["Quarantine: the only path for untrusted text"]
    SCAN["Scanner<br/>hidden text · bidi · instruction patterns"]:::rust
    PG["Prompt Guard 2<br/>document + per-sentence score"]:::llm
    LEDGER[("Evidence ledger<br/>hash chain + Merkle root")]
    EXT["Sandboxed extractor<br/>tool-less LLM: entity, event, quote"]:::llm
    VER["Citation verifier<br/>quote + number match"]:::rust
    TRUST{"Trust filter<br/>source tier + corroboration"}
  end

  SEC["Security log<br/>attacks caught"]
  HELD["Held / kept out<br/>shown with reason"]
  ACC["Accepted facts"]

  RSS & FEED & SHOCK --> SCAN
  SCAN -- "sanitized" --> PG --> LEDGER
  SCAN -- "injection stripped" --> SEC
  PG -- "flagged" --> SEC
  LEDGER --> EXT --> VER
  VER -- "quote not found" --> HELD
  VER -- "verified" --> TRUST
  TRUST -- "accepted" --> ACC
  TRUST -- "needs corroboration" --> HELD
  HELD -. "promoted when an independent source arrives" .-> TRUST

  subgraph D["Research desk"]
    PRIOR["Statistical prior<br/>momentum, ML model only if it beats 50%"]
    CACHE{"Debate cache<br/>prior and facts unchanged?"}
    BULL["Bull agent"]:::llm
    BEAR["Bear agent"]:::llm
    RISKA["Risk agent"]:::llm
    JUDGE["Judge<br/>re-verifies citations · bounded nudge"]
  end

  YF --> PRIOR --> CACHE
  ACC --> CACHE
  CACHE -- "changed" --> BULL & BEAR & RISKA
  BULL & BEAR & RISKA -- "openings, then rebuttals" --> JUDGE
  CACHE -- "reuse thesis" --> JUDGE
  JUDGE -. "checks every quote" .-> LEDGER

  subgraph P["Portfolio: no LLM"]
    LIM["Limits<br/>10% stock · 25% sector · 10% cash"]
    STRESS["5 stress scenarios<br/>max 12% loss"]
    MC["Monte Carlo VaR / CVaR"]:::rust
  end
  JUDGE --> LIM --> STRESS --> MC

  subgraph W["Always-on price watch"]
    WATCH["Watcher<br/>volatility-scaled move detector"]
    ALERT["Alert<br/>cites evidence or says there is none"]
    SSE["SSE stream"]
  end
  YF --> WATCH
  WATCH -- "unusual move: re-run" --> CACHE
  JUDGE -.-> ALERT --> SSE

  subgraph OUT["Outputs"]
    DASH["Dashboard<br/>thesis · citations · what moved this · EN / HI"]
    FLOG["Forecast log<br/>scored after 4 weeks"]
    SV["signal_verify CLI<br/>independent ledger audit"]:::rust
  end
  MC --> DASH
  JUDGE --> FLOG
  LEDGER -- "GET /api/ledger/export" --> SV

  classDef rust fill:#fde2cf,stroke:#b7410e,color:#000
  classDef llm fill:#dbe7ff,stroke:#3559c7,color:#000
```

Orange nodes run in the Rust core (each has a pure-Python fallback). Blue nodes call a model. Everything else is deterministic Python. Models only read text and propose; citation checks, trust decisions, the probability and every portfolio weight are set by code.

### Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+, FastAPI, Pydantic, SQLite |
| Native core | Rust (`rust/signal_native`, C ABI loaded via `ctypes`): quote verification, injection scanning, Monte Carlo. Every function has a tested pure-Python fallback |
| LLMs | NVIDIA NIM: `minimaxai/minimax-m3.1-flash` for extraction and debate, with `nvidia/nemotron-3-ultra-550b-a55b` and `moonshotai/kimi-k3.1-pro` as fallbacks; an optional injection classifier via `LLM_GUARD_MODEL` |
| ML | scikit-learn regularised logistic regression (see [Results and limitations](#results-and-limitations)) |
| Frontend | React 18, Vite, TypeScript, plain CSS |
| Market data | yfinance |

## Post-quantum signed bets

Paper bets are signed in the browser with ML-DSA-65 (CRYSTALS-Dilithium, [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final)), using the authors' [reference code](https://github.com/pq-crystals/dilithium) vendored unmodified in `third_party/`. The key is passphrase-encrypted and never leaves the browser. The server verifies each order, applies the risk limits and returns a signed receipt. Design and limits are in the `/docs` page; this is not an audited or FIPS-validated module, and the TLS connection is not post-quantum.

Build the signing library before running the backend (needs a C compiler, or `pip install ziglang`):

```bash
python native/dilithium/build.py          # server library
python native/dilithium/build.py --wasm   # browser module (committed; needs ziglang)
```

Without the library the app runs, and signing reports itself unavailable.

## Requirements coverage

| Hackathon requirement | Implementation |
|---|---|
| Researches | Live prices from yfinance; news, filings and messages are extracted into structured facts |
| Debates (3+ agents and a judge) | Bull, Bear and Risk agents argue over two rounds (openings, then rebuttals and concessions); a Judge weighs them. The Judge's reasoning is model-written, but any number it cannot trace is discarded and the probability itself is set by code (`signal_core/agents.py`, `signal_core/llm_agents.py`) |
| Commits to a forecast | For example, "55% to beat the Nifty 50 over 4 weeks", with an uncertainty range |
| Cites everything | Each claim carries `{doc_id, quote}`. The verifier checks that the quote exists and that every number in the claim appears in it. Clicking a citation highlights the passage in the source document |
| Rejects manipulation | Quarantine pipeline above. Held items and caught attacks are listed in the UI |
| Manages risk | Limits of 10% per stock, 25% per sector, 10% cash and 12% worst-case stress loss; Monte Carlo VaR/CVaR |
| Explains simply | "In plain words" panel in English and Hindi, with browser text-to-speech |
| Guardrails | Disclaimers on every screen and alert, paper trading only, no buy/sell language in alerts |
| Live re-run with judge input | "Add news" box, "Update forecasts" button and a "What changed since the last run" panel |

### Market shock scenarios

| Scenario | Behaviour |
|---|---|
| **Real shock** (e.g. an RBI rate hike) | Accepted from a tier-1 source; the debate re-runs, rate-sensitive stocks move, and the change is explained with a cited reason |
| **Fake shock** (unverified fraud claim) | Held as unverified. The forecast does not move, and the reason is shown |
| **Poisoned document** (hidden prompt injection) | Instruction removed, source demoted to untrusted, attack logged under "Attacks caught". Legitimate content in the same document still needs corroboration |

The Shock Lab buttons use bundled fixtures. Externally supplied items follow the same path through the **Add news** box.

## Getting started

### Prerequisites

- Python 3.11+
- Node.js 20+
- Rust (optional, for the native core)
- An [NVIDIA NIM](https://build.nvidia.com) API key (optional; without one the app falls back to deterministic offline rules)

### Backend

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy backend\.env.example backend\.env        # then set NVIDIA_API_KEY in backend\.env
cd backend
..\.venv\Scripts\python.exe -m uvicorn signal_core.api:app --port 8000
```

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cp backend/.env.example backend/.env          # then set NVIDIA_API_KEY in backend/.env
cd backend
../.venv/bin/uvicorn signal_core.api:app --port 8000
```

### Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev                                   # http://localhost:5173
```

### Optional: Rust native core

```bash
cd rust/signal_native
cargo build --release
```

The backend picks up the library automatically; `GET /api/health` then reports `"native": "0.1.0"`. Set `SIGNAL_NATIVE=0` to force the Python fallback.

### Verifying the LLM connection

```bash
python backend/scripts/check_llm.py
```

## Configuration

Variables are read from the environment or from `backend/.env` (gitignored; see `backend/.env.example`).

| Variable | Purpose |
|---|---|
| `NVIDIA_API_KEY` | NVIDIA NIM API key. `LLM_API_KEY` is accepted as an alternative |
| `LLM_MODEL` | Extraction and debate model (default `minimaxai/minimax-m3.1-flash`) |
| `LLM_FALLBACK_MODELS` | Comma-separated models tried in order if the main one fails |
| `LLM_BASE_URL` | Any OpenAI-compatible provider (default `https://integrate.api.nvidia.com/v1`) |
| `LLM_RPM` | Requests per minute the client allows itself (default 12; the free NVIDIA tier allows about 14) |
| `LLM_GUARD_MODEL` | Override the injection classifier model |
| `SIGNAL_SOURCE=synthetic` | Use synthetic prices for fully offline runs |
| `SIGNAL_WATCH=1` | Start the background price-watch agent |
| `SIGNAL_NATIVE=0` | Disable the Rust core |
| `SIGNAL_NATIVE_LIB` | Explicit path to the compiled native library |
| `SIGNAL_RATE_LIMIT` | Max POST requests per minute per client on the costly endpoints (ingest, analyze, news, shock, watch). Default 60, 0 = off |
| `SIGNAL_CORS_ORIGINS` | Comma-separated origins allowed to call the API from a browser. Default none (same-origin only) |
| `SIGNAL_SIGNING_KEY` | Server key that signs receipts (`python backend/scripts/gen_signing_key.py`). Unset: generated into `backend/.cache` |
| `SIGNAL_BETS_DB` | Where signed bets are stored (default `backend/.cache/bets.db`) |
| `SIGNAL_STATIC` | Directory of the built frontend to serve (default `frontend/dist`) |

## API reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Status, data source, LLM, native core and usage counters |
| `GET` | `/api/universe` | Stocks covered by the desk |
| `POST` | `/api/ingest` | Add a feed item |
| `POST` | `/api/news/refresh` | Fetch the latest news and regulator releases over RSS |
| `POST` | `/api/analyze` | Run the research desk |
| `POST` | `/api/shock/{kind}` | Inject a shock fixture: `rate_hike`, `fake_fraud` or `poisoned` |
| `GET` | `/api/forecast/scorecard` | Walk-forward research results and live forecast log |
| `GET` | `/api/doc/{doc_id}` | Retrieve a stored document |
| `GET` | `/api/ledger` | Evidence ledger entries |
| `GET` | `/api/ledger/export` | Full ledger export for independent verification |
| `GET` | `/api/ledger/verify` | Verify the hash chain and Merkle root |
| `GET` | `/api/ledger/proof/{doc_id}` | Merkle inclusion proof for a document |
| `GET` | `/api/alerts` | Price-watch alerts |
| `GET` | `/api/alerts/stream` | Alerts as Server-Sent Events |
| `POST` | `/api/watch/tick` | Run one price-watch cycle |
| `GET` | `/api/seals/{ticker}` | Forecasts signed when they were made |
| `POST` | `/api/check-tip` | Compare a pasted tip with verified news (stores nothing) |
| `GET` | `/api/signing` | Server public key, algorithm and limits |
| `POST` | `/api/bets` | Submit a signed paper bet |
| `GET` | `/api/bets/{key_id}` | Bets and signed receipts for a key |

Interactive OpenAPI docs are served at `/api/docs` while the backend is running. The full architecture paper is at `/docs`.

## Testing

```bash
cd backend
python -m pytest -q          # 150 tests with the Rust core and verifier built
cd ../rust/signal_native
cargo test                   # 4 Rust unit tests
```

Without the Rust build, 138 tests pass and 12 are skipped (8 Rust/Python parity tests and 4 verifier CLI tests).

The suite covers the ledger and Merkle proofs, the citation verifier, the scanner (including polite indirect injections), all three shock scenarios end to end, the risk limits, the LLM layer against mocked LLM responses (including a model that obeys an injection and invents a fact), Rust/Python parity on randomized inputs, and tamper detection by the standalone verifier.

## Code quality and security

- **Frontend:** `cd frontend && npm run check` runs Prettier, ESLint (React hooks and jsx-a11y rules), the type-check, the build and the Vitest suite, which includes axe accessibility checks of the landing page and every desk view. `npm run test:coverage` reports coverage; `npm run format` and `npm run lint:fix` apply fixes. Styles live in `frontend/src/styles/`, one file per feature.
- **Backend:** `cd backend && pip install -r requirements-dev.txt && ruff check . && ruff format --check . && mypy && pytest -q --cov=signal_core --cov-fail-under=85`.
- **CI:** `.github/workflows/ci.yml` runs all of the above plus `pip-audit` and `npm audit`; CodeQL and Dependabot are configured. See [SECURITY.md](SECURITY.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
- **HTTP hardening:** same-origin CORS by default, size caps on ingest and ticker lists, a per-client rate limit on endpoints that cost LLM calls, a strict Content-Security-Policy and other security headers, and a non-root container.
- **Not covered:** there is no authentication. Anyone who can reach a public deployment can use the API (within the rate limit), so keep the NVIDIA key quota in mind.

## Deployment

A single Docker image serves both the dashboard and the API.

**Render:** New → Blueprint → select this repository (it reads `render.yaml`), then set `NVIDIA_API_KEY` as a secret in the dashboard.

**Docker:**

```bash
docker build -t signal .
docker run -p 8000:8000 -e NVIDIA_API_KEY=... signal
```

Free hosting tiers sleep when idle, so open the URL once before a demo. The Docker build was not run on the development machine; the same steps were verified natively.

## Additional features

- **Independent ledger verifier (Rust).** `signal_verify` recomputes every hash and the Merkle root with no Python and no trust in the server. It detects edited text, deleted entries and forged proofs.

  ```bash
  curl localhost:8000/api/ledger/export > ledger.json
  signal_verify chain ledger.json
  signal_verify proof proof.json [expected_root]
  ```

- **Evidence ledger with Merkle proofs.** Every document is hash-chained and has an inclusion proof against a single root hash that can be published externally. This provides tamper evidence; it is not a public blockchain.
- **Always-on price watch.** Compares each stock's move against its own typical daily range. On an unusual move it re-runs the research and writes an alert that cites verified evidence, or states that there is none. Alerts stream over Server-Sent Events.
- **Rust performance.** Roughly 8–40× faster quote verification and about 5× faster Monte Carlo than the Python fallback on large inputs (`backend/scripts/bench_native.py`).

## Results and limitations

- **The forecast has no demonstrated predictive skill.** `backend/scripts/research_forecast.py` runs a 5-fold walk-forward test (purged by the 20-day label horizon) on about 10 years of 50 Nifty stocks, predicting "beats the median stock" from price, volume, sector-relative and cross-sectional rank features. Logistic regression scored AUC 0.509 and gradient boosting 0.508, beating a constant 50% forecast in only 3/5 and 1/5 folds respectively. Neither is enabled. The desk abstains instead: forecasts stay near 50% and move only on verified evidence (bounded by the Judge) plus a ±0.05 momentum tilt. Results are in `backend/forecast_report.json` and shown in the dashboard. Live forecasts are logged to `backend/.cache/forecast_log.jsonl` for scoring after 4 weeks.
- **News is headline-level.** Automatic fetching covers Google News RSS per company, RBI, SEBI and major business-press feeds. Only headlines and short summaries are read, not full filings or PDFs, so most items are correctly held for corroboration. NSE/BSE announcement feeds are not integrated.
- **Trust and scanner rules are heuristics,** tested against our own attack set. Unknown attacks may pass the pattern layer; the extractor sandbox, quote verification and corroboration rule act as backstops.
- **The Monte Carlo model is simple** (normal shocks, independent factors) and understates tail risk.
- **Hindi and plain-language text are templated** from verified data, not model-written. Voice quality depends on the browser.
- **Rate sensitivity is simplified:** banks and NBFCs are treated as hurt by rate hikes.
- **Market data** from Yahoo is delayed and may be rate-limited.

## Data sources

- **Prices and history:** [yfinance](https://github.com/ranaroussi/yfinance), which reads Yahoo Finance. Free and delayed; NSE tickers end in `.NS`, the index is `^NSEI`. Used under Yahoo's terms for personal and educational use.
- **News and regulator releases:** fetched over RSS via `POST /api/news/refresh` (the "Fetch latest news and filings" button): per-company Google News search feeds, RBI and SEBI press releases, Economic Times and Moneycontrol. Each item's trust tier is derived from its actual publisher domain. Items can also be added via the feed box or `POST /api/ingest`. Shock Lab fixtures are labelled "fixture".
- **Synthetic data:** `SyntheticSource` generates fake prices for offline tests. It is labelled `synthetic-demo` throughout, and the UI shows a "Demo data, not real prices" badge.

## Models and AI disclosure

- **Runtime models:** `minimaxai/minimax-m3.1-flash` (with Nemotron and Kimi fallbacks) via the NVIDIA NIM API, plus a custom scikit-learn model trained on yfinance history (`backend/scripts/train_model.py`).
- **AI coding assistant:** this project was built with Claude Code (Anthropic), including most of the code, tests and documentation, directed and reviewed by the team. All code was written during the hackathon.

## Repository layout

```
backend/
  signal_core/        Core package
    api.py              Routes and app wiring
    service.py          Analysis (with synthetic fallback and forecast log) and news ingestion
    schemas.py          Request bodies with size caps
    security.py         Security headers and per-client rate limiter
    shocks.py           Shock Lab fixtures
    desk.py             Orchestrates the research pipeline
    scanner.py          Injection scanning
    quarantine.py       Quarantine pipeline and corroboration rules
    ledger.py           Hash-chained evidence store
    merkle.py           Merkle tree and inclusion proofs
    verifier.py         Citation and number verification
    agents.py           Debate agents and the Judge
    llm_agents.py       LLM extractor and debate agents
    llm_client.py       OpenAI-compatible client and Prompt Guard
    llm.py              Quarantined extractor boundary and offline rules
    forecast.py         Statistical momentum prior
    ml.py               Logistic regression model, used only if it beats 50%
    risk.py, mc.py      Risk limits, stress tests, Monte Carlo
    market.py           Price sources (yfinance, synthetic)
    newsfeed.py         RSS news and regulator feeds
    universe.py         Covered stocks and sectors
    models.py           Pydantic data models and source trust tiers
    watcher.py          Background price watch and alerts
    native.py           Rust library loader with Python fallbacks
  scripts/            check_llm, train_model, research_forecast, bench_native
  tests/              pytest suite
rust/signal_native/   Rust crate (cdylib + signal_verify CLI)
frontend/src/         React dashboard
docs/media/           README demo preview and screenshots
Dockerfile, render.yaml  Single-service deployment
```

## Disclaimer

Signal produces research and educational material. Nothing it outputs is investment advice, a recommendation to buy or sell any security, or a promise of returns. All portfolios are paper portfolios.
