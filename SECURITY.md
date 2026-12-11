# Security

Signal is a research tool: it places only practice bets and holds no user money, but it ingests untrusted text, so the hardening below is deliberate.

## Report a vulnerability

Open a private security advisory on GitHub (Security tab, "Report a vulnerability"), or contact the maintainers directly. Please do not file public issues for exploitable bugs. Expect an acknowledgement within a few days.

## What is defended

| Surface | Control |
|---|---|
| Prompt injection in ingested text | Scanner strips hidden HTML/comments, zero-width and look-alike characters, and flags instructions aimed at AI readers; flagged documents lose trust tier |
| Fabricated or mis-sourced claims | Every fact must quote its source verbatim; unverifiable facts are dropped |
| Tampering with stored evidence | Hash-chained, Merkle-anchored SQLite ledger with independent verifier (`signal_verify`) |
| Untrusted web content | Only exchange/regulator and major news sources can move a forecast alone; rumours are held, not trusted |
| HTTP | CSP, `nosniff`, `X-Frame-Options`, referrer and permissions policies; same-origin CORS unless `SIGNAL_CORS_ORIGINS` is set |
| Abuse and cost | Input size caps, ticker allow-list pattern, per-client rate limit (`SIGNAL_RATE_LIMIT`), LLM request limiter (`LLM_RPM`) |
| Forged, altered or replayed bets | ML-DSA-65 signature verified before the order is read; five-minute window and single-use nonce; limits enforced server-side. No audit or FIPS validation; a signature proves a key, not a person |
| Secrets | Read from the environment or an untracked `.env`; never logged or returned by the API |
| Supply chain | `pip-audit`, `npm audit`, CodeQL and Dependabot in CI; container runs as a non-root user |

## Known limits

The API has no authentication (it is a single-user desk). Put it behind your own auth and TLS before exposing it publicly.
