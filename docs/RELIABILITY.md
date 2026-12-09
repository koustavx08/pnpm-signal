# Reliability

## Integration-Point Audit
| Dependency | Timeout | Circuit breaker | Bulkhead | Retry policy | Status |
|---|---|---|---|---|---|
| NVIDIA NIM | 10 s connect, 90 s read | per model: 3 failures, 60 s pause | own HTTP client, rate limiter | 3 retries, exponential | no jitter |
| Yahoo history | 10 s | 5 failures, 60 s pause, serves last copy | none | none | done |
| Yahoo intraday quote | 10 s | none | none | none | open |
| RSS feeds | 12 s | none; falls back to saved copy | 6-thread pool | none | acceptable |

## Query & Resource Findings
- News refresh accepted any size; now limited to 40 items, 5 per company.
- `/api/ledger`, `/api/ledger/export` and `verify_chain` read the whole ledger every time. Fine for hundreds of items; paginate beyond that.
- `/api/prices/{ticker}` is not rate limited; it is bounded by the 50-stock list and a one-hour cache.
- The RSS size limit is checked after the whole response is downloaded.

## Health Checks & Metrics
`/api/health` reports data source, document count, LLM usage and `paused` (services skipped by a breaker).
Missing: request rate, error and latency metrics, request IDs, alerting, load test.

## Deploy vs Release
Render builds the Docker image and checks `/api/health`. Roll back by redeploying the previous commit. No feature flags.

## Score (release-it, 8 checks)
Passes health checks and partly passes timeouts and breakers. No load test, tracing or failure drills. About 3 of 8.
