# Architecture

## System Context
One web process serves the API and the built dashboard. Outbound: NVIDIA NIM (text), Yahoo Finance (prices), RSS feeds (news). Storage: SQLite.

Load estimate (assumed, not measured): 50 visitors a day x 30 requests = 1,500 requests a day, about 0.02 per second, peak near 0.1.
Storage: the ledger grows by a few kilobytes per news item; thousands of items stay in megabytes.

First bottleneck: the AI debate. The LLM allows 12 calls a minute, one forecast took about 50 seconds, and `Analyzer` runs one analysis at a time, so a second visitor waits behind the first.

## Layer Map & Dependency Rule
| Layer | Modules |
|---|---|
| Data types | `models` |
| Rules | `verifier`, `scanner`, `quarantine`, `risk`, `merkle`, `forecast`, `agents` |
| Application | `desk`, `service`, `watcher` |
| Adapters | `ledger`, `market`, `newsfeed`, `llm_client`, `llm_agents` |
| Web | `api`, `security`, `schemas` |

| Violation | Location | Fix | Status |
|---|---|---|---|
| Service raised a web-framework exception | `service.py` | `MarketDataUnavailable`, mapped in `api.py` | done |
| `forecast` imported a data type from the agents | `forecast.py` | `Metric` moved to `models` | done |
| Desk used private members of the quarantine | `desk.py` | `find_fact`, `hold_reason` | done |
| `verifier` and `quarantine` depend on the concrete SQLite `Ledger` | rules layer | Define a document-store interface | open |

## Data & Storage Decisions
- SQLite transactions are serializable, but `Ledger.add` read the last entry and wrote the next as separate steps on a shared connection. A lock now covers it.
- The ledger is **in memory by default**: evidence, accepted facts and alerts are lost on restart. Acceptable for a demo, not for real use.
- State lives in the process, so run **one** instance with one worker. More would give different answers.

## Decision Log
| Date | Decision | Reason |
|---|---|---|
| 2026-12-10 | No cache server, queue, replicas or sharding | Load is far below any threshold. Revisit above about 5 requests a second |
| 2026-12-10 | Move the AI debate to a background job when visitors queue | First real limit; not built |
| 2026-12-10 | Keep SQLite | One writer, small data |
