# Technical Debt

## Debt Ledger
| Item | Location | Type | Risk | Effort | Priority | Status |
|---|---|---|---|---|---|---|
| One analysis at a time; a forecast takes about 50 s | `service.py` | capacity | high | medium | high | open |
| Ledger and facts are lost on restart | `desk.py`, `ledger.py` | durability | medium | small | medium | open |
| No request metrics or alerting | `api.py` | operability | medium | medium | medium | open |
| `App.tsx` holds routing, data loading and the desk layout | frontend | structure | low | medium | medium | open |
| Rules depend on the concrete `Ledger` | `verifier.py`, `quarantine.py` | architecture | low | medium | low | open |
| Watch list written in two places | `api.py`, `api.ts` | duplication | low | small | low | guarded by a test |
| `desk.css` styles several unrelated views | frontend | structure | low | small | low | open |
| Price cache lasts until page reload | `usePrices.ts` | freshness | low | small | low | open |

## Smell Inventory
| Smell | Location | Refactoring | Status |
|---|---|---|---|
| Long method | `Desk.analyze` | Extract Method | done |
| Long method | `PriceWatcher.tick` | Extract Method | done |
| Long method | `create_app` | Extract route groups | done |
| Inappropriate intimacy | `Desk` and `Quarantine` | Hide behind methods | done |
| Duplicated code | debate rounds, feed requests, price loading | Extract function or hook | done |
| Stale TODO | `quarantine.py` | Deleted; the work already existed | done |
| Many arguments | `mc.py`, `llm_client.py` | Parameter object | ticketed, low |

## Sprout / Wrap Register
None.

## Debt Budget & Broken-Windows Policy
Fix anything that can show a wrong or unverified claim, or crash a request, at once. Everything else gets a row above. No untracked TODOs.

## Adopted Conventions
- Business code raises its own errors; only `api.py` turns them into HTTP responses.
- Every outbound call has a timeout.
- Structure changes and behaviour changes go in separate commits.
- `ruff`, `mypy`, `pytest` and `npm run check` must pass.
