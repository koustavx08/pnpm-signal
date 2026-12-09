# Testing

## Test Strategy
Backend: `pytest` from `backend/` (unit and API tests, network replaced by fakes), plus `ruff` and `mypy`.
Frontend: `npm run check` from `frontend/` (format, lint, type-check and build, Vitest with Testing Library and axe).
Green means all of these pass. CI runs them on every push to `main`.

## Safety Net Map
| Module | Pinned behaviors | Test files | Gaps |
|---|---|---|---|
| `signal_core` core logic (verifier, scanner, quarantine, risk, ledger, desk) | Citation checks, attack handling, limits, hash chain | `backend/tests/` | none significant |
| `market.py` | Cache, stale copy when Yahoo fails, error with no copy | `test_characterization.py`, `test_prices.py` | live intraday `quote` |
| `newsfeed.py` | Live fetch, cache fallback, nothing available | `test_characterization.py`, `test_newsfeed.py` | real network |
| `api.py` | Routes, security headers, rate limit | `backend/tests/` | alert stream |
| Desk UI | Views render, forecast wording, chart ranges, sidebar, feed errors | `frontend/src/**/*.test.*` | footer motion, hover readout |

## Characterization Backlog
- [ ] `/api/alerts/stream` (low risk, low priority)
- [ ] `YFinanceSource.quote` (medium risk, medium priority)

## CI Gates
ruff, mypy, pytest with coverage, `npm run check`, frontend coverage, `npm audit`.
