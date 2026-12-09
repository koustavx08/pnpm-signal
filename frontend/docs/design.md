# Signal frontend design

Companion docs: [typography.md](typography.md), [colour.md](colour.md), [design-decisions.md](design-decisions.md). Brand language is in [../../DESIGN.md](../../DESIGN.md); product rules in [../../PRODUCT.md](../../PRODUCT.md).

## What exists

React 18, Vite, TypeScript, plain CSS. Two routes, switched in `src/App.tsx` with `history.pushState`:

| Route | Content |
|---|---|
| `/` | Marketing walk-through: `Hero`, `Parts`, `Walk`, `Pipeline`, `Cta` |
| `/app` | The desk |

Styles are split per feature under `src/styles/` and imported by `styles/index.css`. Tokens are in `styles/tokens.css`; the desk layout is in `styles/desk.css`.

## The desk today

```
appbar
title + status chips
disclaimer banner
+-----------+---------------------------------+-------------+
| Feed      | Tabs: Research | Portfolio |... | Evidence    |
| 19rem     | stock rows                      | 24rem       |
| shocks    | selected stock detail (long)    | sticky      |
+-----------+---------------------------------+-------------+
```

## Where it falls short of a market terminal

1. The stock list and the stock detail share one scrolling column, so picking a stock pushes the research below the fold.
2. No price information is visible: no last price, day move or chart.
3. The feed (an input tool) holds the most prominent column.
4. About three rows of chrome sit above the first number.
5. Type and padding are sized for reading, not for scanning.

## What must survive any redesign

Research, Portfolio, Kept out, Ledger, Price watch, the feed with its three shocks and news fetch, re-run, the Evidence pane with highlighted passage, the English/Hindi explainer with speech, the forecast scorecard, the AI/rules engine label, the data-source and ledger status, and the disclaimer on every screen. No buy or sell controls or wording.

## Data the layout can use

Available now: probability, interval, direction, change since last run, arguments, citations, portfolio, held items, security log, alerts, ledger.

Price history comes from `GET /api/prices/{ticker}` as daily closes. Do not mock market data.

## Status

Layout: chart-led desk, built. See design-decisions.md. The "What exists" and "falls short" sections above describe the desk before this change.
