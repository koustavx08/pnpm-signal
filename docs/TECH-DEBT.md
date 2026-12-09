# Technical debt

Open items found during the code-quality pass. Nothing here blocks the demo.

| Item | Location | Priority |
|---|---|---|
| `App.tsx` holds routing, data loading and the desk layout; split the desk into its own component | `frontend/src/App.tsx` | Medium |
| The watched stock list is defined in both the frontend and the backend | `frontend/src/api.ts`, `backend/signal_core/api.py` | Medium |
| A forecast request can take about 50 seconds with the AI debate | `backend/signal_core/service.py` | High |
| The price cache lasts until the page is reloaded | `frontend/src/usePrices.ts` | Low |
| `desk.css` still holds styles for several unrelated views | `frontend/src/styles/desk.css` | Low |
