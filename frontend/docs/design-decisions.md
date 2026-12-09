# Design decisions

## Made

| Decision | Reason |
|---|---|
| Dark, one orange, all monospace | Set by the team's redesign; suits a terminal |
| Evidence stays beside research | A claim must be checkable in two clicks |
| Kept-out items have their own view | Refusing manipulation is something to show |
| Forecasts drawn with a range | A bare percentage overstates certainty |
| No buy or sell controls | Education only, paper only |
| No invented market data | Prices and charts appear only from a real endpoint |

## Open: desk layout

| Option | Shape | Strength | Cost |
|---|---|---|---|
| A. Terminal grid | Command bar, then four tiled panels all visible | Most like Bloomberg; shocks visibly ripple | Dense for first-time investors; most work |
| B. Watchlist and detail | Stock list left, research centre, evidence right, feed in a drawer | Familiar from stock sites; clearest to read | Less of a terminal feel |
| C. Screener table | Full-width sortable table, row opens a detail panel | Best for comparing stocks | Research is one step further away |

Recommendation: B with A's density and command bar.

**Rejected:** the terminal direction (A, and terminal density on B).

## Open: chart-led desk

| Option | Shape | Needs |
|---|---|---|
| D. Price chart first | Watchlist, large price chart against the Nifty with evidence markers, debate below | New price-history endpoint |
| E. Forecast charts | Probability bars with ranges, "how we got here" waterfall, portfolio and stress charts | Existing data only |
| F. Evidence graph | Nodes from sources to claims to verdict; kept-out items visibly cut off | Existing data only |

Superseded: see below.

## Chosen: chart-led desk (D and E)

Built: watchlist with last close, day change and 3-month sparkline; price chart against the Nifty with 1M to 2Y ranges and hover readout; period returns and 52-week range; forecast waterfall. Data comes from `GET /api/prices/{ticker}` (daily closes, labelled when synthetic).

Common on Indian stock sites and now present: price chart with ranges, watchlist, key price statistics. Not present: fundamentals, financial statements, screeners, peer comparison.

Dated evidence markers on the chart are not built, because the ledger stores no publication date.

## Footer

A full orange block with black text, large wordmark and roundel, shared by the overview and the desk. It is a deliberate, user-requested exception to the quiet use of orange elsewhere.
