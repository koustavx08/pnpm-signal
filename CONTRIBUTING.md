# Contributing

## Setup

```bash
cd backend  && pip install -r requirements-dev.txt
cd frontend && npm ci
```

## Before you push

Everything CI runs, locally:

```bash
# backend
ruff check . && ruff format --check . && mypy && pytest -q --cov=signal_core --cov-fail-under=85
# frontend
npm run check          # prettier, eslint (incl. jsx-a11y), tsc + vite build, vitest (incl. axe)
```

## Layout

- `backend/signal_core/` pure logic (`scanner`, `quarantine`, `verifier`, `risk`, `forecast` models, `ledger`) plus the thin HTTP layer: `api.py` (routes and wiring), `service.py` (analysis and news use-cases), `schemas.py`, `security.py`, `shocks.py`.
- `frontend/src/styles/` one stylesheet per feature, imported in cascade order by `index.css`. New rules go in the file for their feature, not at the end of a catch-all.
- `frontend/src/components/` one component per file; shared logic in `motion.ts`, `api.ts`, `explain.ts`, `tickerLines.ts`.

## Conventions

- Keep modules small and single-purpose; put untrusted-input handling at the boundary and cover it with a test.
- New behaviour needs a test. Accessibility is tested with axe in `src/test/`, so keep it green.
- No secrets in commits; `.env` is ignored.
