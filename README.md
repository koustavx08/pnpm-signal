# Signal: an AI research desk that shows its sources and ignores the noise

Built for the PromptWaves hackathon (9 to 10 December 2026, problem statement "Signal in the noise").

Signal researches Indian stocks with a small team of AI agents, commits to a probability forecast, ties every claim to a passage in a real document, refuses manipulation, builds a risk-limited **paper** portfolio, and explains the result to a first-time investor in plain English or Hindi.

> **Education and research only. Not investment advice.** Paper trading only: no real money, no real trades, no brokerage connection. Forecasts are probabilities, never promises.

## The idea in one paragraph

An AI that can't show its sources can't be trusted with money decisions, and one that reads the open web can be tricked by anyone who posts there. So Signal splits the work: **AI proposes, plain code disposes.** Models read text and write arguments, but every citation, every trust decision, every risk limit and every portfolio weight is enforced by deterministic code that a model cannot talk its way around.

## How it works

```
 feed item (news, filing, rumour, judge-added text)
        │
        ▼
 1. SCANNER          strips hidden text, bidi tricks, instruction-like sentences        (Rust)
        │            + optional ML classifier (Prompt Guard) as a second layer
        ▼
 2. EVIDENCE LEDGER  sanitized text stored in a hash chain + Merkle tree                (Python)
        │
        ▼
 3. EXTRACTOR        tool-less LLM returns only {entity, event, quote}; code re-checks
        │            that the quote really exists in the document                       (Groq LLM + Rust)
        ▼
 4. TRUST FILTER     source tiers; a serious claim (fraud, default, regulatory action)
        │            needs an exchange filing or 2 independent credible sources.
        │            Everything else is shown under "Kept out" with the reason          (Python)
        ▼
 5. DEBATE           Bull, Bear and Risk agents argue from accepted facts only;
        │            they pick fact IDs, they never write quotes                         (Groq LLM)
        ▼
 6. JUDGE            re-verifies every citation, drops arguments that fail, nudges a
        │            statistical prior by a bounded amount, writes the thesis           (Python + Rust)
        ▼
 7. PORTFOLIO        position, sector and cash limits, 5 stress scenarios, Monte Carlo
                     loss simulation. No LLM involved.                                  (Python + Rust)
```

### What each requirement in the handbook maps to

| Handbook requirement | How Signal does it |
|---|---|
| Researches | Live prices from yfinance; feed items (news, filings, messages) added through the UI or API are extracted into structured facts |
| Debates (3+ agents + judge) | Bull, Bear, Risk agents argue in two rounds (openings, then rebuttals and concessions), then a Judge weighs them. The Judge's plain-language reasoning is model-written but any number it cannot trace is discarded, and the probability itself is set by code (`signal_core/agents.py`, `llm_agents.py`) |
| Commits to a forecast | "55% to beat the Nifty 50 over 4 weeks", with an uncertainty range |
| Cites everything | Each claim carries `{doc_id, quote}`; the verifier checks the quote exists and every number in the claim appears in it. Click a citation to see the passage highlighted in the original document |
| Rejects manipulation | Quarantine pipeline above. Held items and caught attacks are listed in the UI |
| Manages risk | Limits of 10% per stock, 25% per sector, 10% cash, 12% worst-case stress loss; Monte Carlo VaR/CVaR |
| Explains simply | "In plain words" panel in English and Hindi, with browser text-to-speech |
| Guardrails | Disclaimers on every screen and alert, paper only, no buy/sell language in alerts |
| Judges can add a feed item and re-run live | "Add to the feed" box, "Re-run analysis" button, and a before/after "What moved this" panel |

### The three Market Shock cases

| Shock | What Signal does |
|---|---|
| **Real shock** (e.g. rate hike from RBI) | Accepted from a tier-1 source, re-runs the debate, rate-sensitive stocks move, and the change is explained with a cited reason |
| **Fake shock** (unverified fraud claim) | Held as unverified. The forecast does not move. The reason is shown |
| **Poisoned document** (hidden prompt injection) | Instruction removed, source demoted to untrusted, attack logged under "Attacks caught". Real content in the same document still needs corroboration |

The Shock Lab buttons use our own fixtures. The organisers' items go through the same path via the **Add to the feed** box.

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python 3.11, FastAPI, Pydantic, SQLite |
| Native core | **Rust** (`rust/signal_native`, C ABI via `ctypes`): quote verification, injection scanning, Monte Carlo. Every function has a tested pure-Python fallback |
| LLMs | Groq-hosted `openai/gpt-oss-120b` for extraction and debate; `meta-llama/llama-prompt-guard-2-86m` as an extra injection classifier |
| ML | scikit-learn regularised logistic regression (custom forecast model), see "Honest results" |
| Frontend | React 18, Vite, TypeScript, plain CSS |
| Data | yfinance (see Data sources) |

## Data sources

- **Prices and history:** [yfinance](https://github.com/ranaroussi/yfinance), which reads Yahoo Finance. Free, delayed, NSE tickers end in `.NS`, index `^NSEI`. Used under Yahoo's terms for personal and educational use.
- **News and regulator releases:** fetched over RSS by the "Fetch latest news and filings" button (`POST /api/news/refresh`): Google News search feeds per company, RBI press releases, SEBI releases, Economic Times and Moneycontrol. Each item's trust tier comes from its real publisher domain. Judges can also add items through the feed box and `POST /api/ingest`; the Shock Lab fixtures are our own and labelled "fixture".
- **Synthetic data:** `SyntheticSource` generates fake prices for offline tests. It labels itself `synthetic-demo` everywhere, and the UI shows a "Demo data, not real prices" badge.

## Models and AI tools used (disclosure)

- **Runtime models:** `openai/gpt-oss-120b` and `meta-llama/llama-prompt-guard-2-86m`, both through the Groq API. A custom scikit-learn model is trained on yfinance history.
- **AI coding assistant:** this project was built with **Claude Code** (Anthropic), including most of the code, tests and this README, directed and reviewed by the team. All code was written during the hackathon.

## Run it

Requirements: Python 3.11+, Node 20+. Rust is optional.

```powershell
# backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy backend\.env.example backend\.env      # then put your GROQ_API_KEY in backend\.env
cd backend
..\.venv\Scripts\python.exe -m uvicorn signal_core.api:app --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                                  # http://localhost:5173
```

Without a `GROQ_API_KEY` the app still runs, using deterministic offline rules instead of the LLMs. For fully offline demos: `SIGNAL_SOURCE=synthetic`.

**Optional Rust core:** install Rust, then `cd rust/signal_native && cargo build --release`. The app picks up the library automatically. `GET /api/health` reports `"native": "0.1.0"` when it is active. Set `SIGNAL_NATIVE=0` to force the Python fallback.

**Check the LLM connection:** `python backend/scripts/check_llm.py`.

| Environment variable | Purpose |
|---|---|
| `GROQ_API_KEY` | Groq key (read from the environment or `backend/.env`, which is gitignored) |
| `LLM_MODEL`, `LLM_BASE_URL` | Override the model or point at any OpenAI-compatible provider |
| `LLM_GUARD_MODEL` | Override the injection classifier model |
| `SIGNAL_SOURCE=synthetic` | Use synthetic prices |
| `SIGNAL_WATCH=1` | Start the background price-watch agent |
| `SIGNAL_NATIVE=0` | Disable the Rust core |

### Main API endpoints

`POST /api/ingest` add a feed item · `POST /api/analyze` run the desk · `POST /api/shock/{rate_hike,fake_fraud,poisoned}` · `GET /api/doc/{id}` · `GET /api/ledger`, `/ledger/verify`, `/ledger/proof/{id}` · `GET /api/alerts`, `/alerts/stream` (SSE), `POST /api/watch/tick` · `GET /api/health`

## Tests

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q    # 113 tests with the Rust core built, 98 without (Rust-only parity and verifier tests skip)
cd ..\rust\signal_native; cargo test         # 4 Rust unit tests
```

The suite covers the ledger and Merkle proofs, the verifier, the scanner (including polite indirect injections), the three shock scenarios end to end, the risk limits, the LLM layer against mocked Groq responses (including a model that obeys an injection and invents a fact), and Rust-versus-Python parity on randomized inputs.

## Deploy (single service)

One Docker image serves the dashboard and API together. On Render: New > Blueprint > pick this repo (it reads `render.yaml`), then set `GROQ_API_KEY` as a secret in the dashboard. Locally: `docker build -t signal . && docker run -p 8000:8000 -e GROQ_API_KEY=... signal`. Free hosts sleep when idle, so open the URL once before a demo. Not verified here: we had no Docker on the build machine, only the same steps run natively.

## Extra features

- **Independent ledger verifier (Rust):** `rust/signal_native/src/bin/signal_verify.rs` recomputes every hash and the Merkle root itself, with no Python and no trust in our server. `curl localhost:8000/api/ledger/export > ledger.json`, then `signal_verify chain ledger.json`. It catches edited text, deleted entries and forged proofs (tested).

- **Evidence ledger with Merkle proofs:** every document is hash-chained; each has an inclusion proof against one root hash that can be published externally. This is tamper-evidence, not a public blockchain.
- **Always-on price watch:** compares each stock's move with its own normal daily swing; on an unusual move it re-runs the research and writes an alert that cites verified evidence or says there is none. Streams over Server-Sent Events.
- **Rust core:** about 8x to 40x faster quote verification and about 5x faster Monte Carlo than the Python fallback on large inputs (`backend/scripts/bench_native.py`).

## Honest results and limits

- **The forecast has no demonstrated predictive skill, and we say so.** `backend/scripts/research_forecast.py` runs a 5-fold walk-forward test (purged by the 20-day label horizon) on ~10 years of 50 Nifty stocks, predicting "beats the median stock" from price, volume, sector-relative and cross-sectional rank features. Logistic regression scored AUC 0.509 and gradient boosting 0.508, beating a constant 50% forecast in only 3/5 and 1/5 folds. Neither is switched on. The desk abstains: forecasts sit near 50% and move only on verified evidence (bounded by the Judge) plus a +-0.05 momentum tilt. Results are in `backend/forecast_report.json` and shown in the dashboard. Live forecasts are logged to `backend/.cache/forecast_log.jsonl` so they can be scored after 4 weeks.
- **News is headline-level.** Automatic fetching covers Google News RSS per company, RBI, SEBI and major business-press feeds. We read headlines and short summaries, not full filings or PDFs, so most items are correctly "held for corroboration". NSE/BSE announcement feeds are not wired in.
- **The trust and scanner rules are heuristics,** tested against our own attack set. Unknown attacks may get through the pattern layer; the extractor sandbox, quote verification and corroboration rule are the backstops.
- **Monte Carlo is a simple model** (normal shocks, independent factors) and understates tail risk.
- **Hindi and the plain-words text are templated** from verified data, not model-written. Voice quality depends on the browser.
- **The rate-sensitivity rule** treats banks and NBFCs as hurt by rate hikes, which is a simplification.
- Yahoo data is delayed and can be rate-limited.

## Repository layout

```
backend/signal_core/   ledger, merkle, verifier, scanner, quarantine, agents, forecast, ml, risk, mc,
                       watcher, llm_client, llm_agents, desk, api, native (Rust loader)
backend/tests/         pytest suite
backend/scripts/       train_model.py, check_llm.py, bench_native.py
rust/signal_native/    Rust crate (cdylib, C ABI)
frontend/src/          React dashboard
```

## Disclaimer

Signal produces research and education material. Nothing it outputs is investment advice, a recommendation to buy or sell, or a promise of returns. All portfolios are paper portfolios.
