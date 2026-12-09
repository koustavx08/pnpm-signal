# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
First-time retail investors in India who currently decide from tips, social media and headlines, and the hackathon judges (PromptWaves, 9-10 December 2026) who evaluate the desk live. Judges open it, add or trigger a Market Shock item, and watch whether it updates, verifies first, or ignores an injection. They score citation accuracy, manipulation resistance, reasoning, risk management and explainability.

## Product Purpose
Signal is an AI research desk for Indian stocks. A small team of agents (Bull, Bear, Risk, then a Judge) researches, debates, commits to a probability forecast, cites every claim to a passage in a real document, rejects manipulation, builds a risk-limited paper portfolio, and explains the result in plain English or Hindi. Success: a first-time investor can see what the evidence is, what was kept out and why, and how uncertain the call is, and a judge can verify any claim in two clicks.

## Positioning
AI proposes, plain code disposes. Models read text and write arguments; every citation, trust decision, risk limit and portfolio weight is enforced by deterministic code. Evidence sits in a hash-chained, Merkle-anchored ledger that a standalone Rust verifier can check without trusting the server. It reports honestly that its forecasts have no demonstrated predictive skill and abstains near 50% unless verified evidence moves it.

## Operating Context
Live NSE data via yfinance (delayed), news and regulator headlines over RSS, judge-added items through the "Add to the feed" box or POST /api/ingest. LLM calls go to NVIDIA NIM (MiniMax main model, Nemotron and Kimi fallbacks) and are rate-limited to about 14 requests a minute, so the AI debate runs for the open stock (about a minute) while others use free rule-based agents. FastAPI backend with Rust core, React 18 + Vite + TypeScript frontend served by the same process. Paper trading only.

## Capabilities and Constraints
Existing tabs and features that must stay: Research (forecast, debate, citations, plain-words explainer in English and Hindi with text-to-speech, scorecard), Portfolio (limits, stress scenarios, Monte Carlo, drawdown), Kept out (held items and caught attacks), Ledger (hash chain, Merkle proofs), Price watch (alerts over SSE), the feed panel (Shock Lab: rate hike, fake fraud, poisoned document; Add to the feed; Fetch latest news; Re-run analysis), Evidence panel (cited passage highlighted in the source document). Required guardrails: education not advice, paper only, risk disclosures on every screen, no buy/sell language, no promised returns. Hindi text is templated from verified data, not model-written.

## Brand Commitments
Name: Signal. Tagline in use: "A research desk that shows its sources and ignores the noise." The user asked for the m-mode.cam look as the visual reference (recorded in the surface brief, not here).

## Evidence on Hand
Real: walk-forward forecast research on 50 Nifty stocks over 10 years (`backend/forecast_report.json`, AUC about 0.51, no reliable skill), a 20-case red-team corpus passing offline and live, 126 passing backend tests, a working Docker image. Absent, never to be fabricated: customer testimonials, user counts, accuracy claims beyond the scorecard, investment performance.

## Product Principles
1. Every claim is checkable: a citation is a link to the exact passage, never decoration.
2. Say what was kept out and why; refusal is a feature to show, not hide.
3. Uncertainty is shown, not smoothed: probabilities with ranges, and an honest "no edge" where that is true.
4. Code decides the numbers; the AI explains them.
5. Plain language first, for someone investing for the first time.

## Accessibility & Inclusion
Plain-language explainer in English and Hindi with browser text-to-speech. Keyboard-navigable tabs and cited passages, visible focus, announced status changes (aria-live), no colour-only meaning for gains and losses.
