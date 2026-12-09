# Plan: WebAssembly "verify it yourself" in the browser

Status: proposed, nothing built yet.

## Goal

Let a visitor check the evidence ledger and the citation and injection checks **in their own browser**, using the same Rust code the server runs, so trust in the audit no longer depends on our server. This fits the project's principle: models propose, deterministic code decides, and anyone can re-check.

## Scope

**In scope (compile to wasm):**

| Capability | Source today | Use in the browser |
|---|---|---|
| Ledger hash-chain and Merkle verification | `src/bin/signal_verify.rs` (`verify_chain`, `verify_proof`, `merkle_root`) | "Verify in your browser" on the Ledger tab |
| Quote finder (exact, then bounded fuzzy) | `lib.rs` `find_quote` | Walk step 3, and a "check a quote" box |
| Injection scanner | `lib.rs` `scan` (patterns supplied by Python) | Walk step 1, and a "scan this text" box |
| Monte Carlo VaR / CVaR | `lib.rs` `monte_carlo` | Optional, phase 3 |

**Out of scope (stay on the server):** LLM calls (the API key cannot ship to a browser), `yfinance` and RSS fetching (cross-origin blocked), the SQLite ledger store, scikit-learn forecasts, and the debate agents. Running Python under Pyodide is rejected: large download, slow, and the logic is better ported to Rust than shipped as an interpreter.

## Design

1. **Shared core, two front doors.** Move the pure logic out of the C-ABI wrappers into plain Rust functions (most already are: `find_quote`, `scan`, `monte_carlo`, `normalize_with_map`). The C ABI (`extern "C"`, used by Python through `ctypes`) and a new wasm module both call them. No behaviour is duplicated.
2. **Move ledger verification into the library.** `verify_chain`, `verify_proof` and `merkle_root` currently live in the `signal_verify` binary. Move them to `lib.rs` (new module `ledger.rs`) so the CLI, the wasm build and optionally the Python backend share one implementation. Keep the CLI as a thin wrapper.
3. **wasm exports with `wasm-bindgen`**, behind a cargo feature `wasm` so the native build is unchanged:
   - `verify_chain(export_json: string) -> { ok, message, height, head, merkle_root }`
   - `verify_proof(proof_json: string, root?: string) -> bool`
   - `find_quote(doc: string, quote: string, threshold: number) -> object`
   - `scan(raw: string, patterns_json: string) -> object`
   - JSON strings in and out, matching the current ABI, so the test vectors carry over.
4. **Threads.** `monte_carlo` uses `rayon`. Under wasm, compile it single-threaded (`#[cfg(target_arch = "wasm32")]` uses a plain iterator); results must match the native run, which is already deterministic. Do not use `wasm-bindgen-rayon` (it needs cross-origin isolation headers that conflict with the current CSP and embeds).
5. **Patterns.** The scanner takes its regex list from Python. Add `GET /api/scan/patterns` (read-only, static JSON) so the browser scans with exactly the server's rules; cache it.
6. **Frontend loading.** Build with `wasm-pack build --target web --release`, output into `frontend/src/wasm/` (git-ignored, built in CI). Load lazily with a dynamic `import()` the first time a user clicks a verify button, so the landing page weight is unchanged. Expect roughly 300 to 600 KB wasm after `wasm-opt -O3`; check and record the real size.
7. **Security and CSP.** The CSP `script-src 'self'` blocks wasm compilation in some browsers. Add `'wasm-unsafe-eval'` to `script-src` only (not `'unsafe-eval'`) and add a test that the header still has no `unsafe-eval`. Wasm runs sandboxed with no network or file access.
8. **Trust model.** The wasm file is served by the same origin, so it proves "this code agrees with the data", not independence from our server. For real independence, document that the same crate builds the `signal_verify` binary and a standalone `verify.html` bundle that can be saved and run offline against a downloaded `/api/ledger/export`. Publish the wasm hash in the README.

## Phases

**Phase 1: ledger verification (the useful, low-risk piece).** About half a day.
- Add `ledger.rs` to the library; make `signal_verify` call it; keep its tests.
- Add the `wasm` feature and `verify_chain` / `verify_proof` exports.
- Add a "Verify in your browser" button to `LedgerView`: fetch `/api/ledger/export`, run `verify_chain` in wasm, show the result next to the server's own answer.
- Tamper test: edit one character in the downloaded export, confirm the browser reports the broken document id.

**Phase 2: quote check and scanner.** About half a day.
- Export `find_quote` and `scan`; add the patterns endpoint.
- Replace the canned examples in the walk (steps 1 and 3) with live calls, and add a small "paste text, see what gets stripped or flagged" panel.

**Phase 3: optional.** Monte Carlo in the browser for a portfolio what-if, and the offline `verify.html` bundle.

## Testing

- **Rust:** `cargo test` for the moved ledger code; `wasm-pack test --headless --chrome` for the exports.
- **Parity:** extend `backend/tests/test_native.py` so one fixed set of inputs gives identical output from Python, the native library and (via a Node script in CI) the wasm build.
- **Frontend:** Vitest test that the verify button shows a failure for a tampered export (wasm mocked with the real fixture), plus the existing axe checks on the Ledger tab.
- **CI:** add a `rust` job (`cargo test`, `cargo clippy -- -D warnings`, `cargo fmt --check`, wasm build) and build the wasm before `npm run build`. This also removes the current gap where the 12 Rust-dependent tests are skipped in CI.

## Risks

| Risk | Mitigation |
|---|---|
| Hash differences between Rust and Python (text normalisation, JSON key order) | Parity tests on shared fixtures before wiring any UI |
| CSP change weakens the policy | `'wasm-unsafe-eval'` only, with a header test |
| Bundle size | Lazy load; measure after `wasm-opt`; drop `regex` Unicode tables if too large |
| Users read the browser check as independent audit | Say plainly in the UI which party served the code, and offer the offline bundle |
| Docker build gets heavier | Build wasm in a separate CI stage, copy only the `.wasm` and JS glue into the image |

## Done when

- A visitor can verify the ledger in the browser, and a tampered export is caught with the document id.
- The server, the native library and the wasm build give identical results on the shared fixtures.
- CI builds and tests all three, and the Rust-dependent tests run instead of skipping.
- README documents the feature, the CSP change and the trust model.
