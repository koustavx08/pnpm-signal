# Colour

Source of truth: `src/styles/tokens.css`. The app is dark only.

| Token | Hex | Use |
|---|---|---|
| `--ground` | #000000 | Page, inputs |
| `--panel` | #0a0a0b | Side panels |
| `--panel-2` | #121214 | Hover, selected row, banner |
| `--rule` | #2a2a2d | Hairlines |
| `--rule-strong` | #4a4a4f | Control borders |
| `--ink` | #f5f5f7 | Primary text |
| `--muted` | #a1a1a6 | Secondary text |
| `--dim` | #9d9da3 | Spec labels (nearly identical to muted) |
| `--brand` | #ff2f00 | Brand, primary action, active state, cited passage |
| `--gain` | #38d996 | Up, verified |
| `--loss` | #ff6b8b | Down, drawdown |
| `--held` | #ffc247 | Held out, warnings |
| `--focus` | #ffffff | Focus outline |

## Rules

- Orange never means loss or warning.
- Text on orange is black.
- Colour never carries meaning alone: pair it with a sign or a word.

## Terminal fit

Market terminals use amber for labels on black. Signal's orange already fills that role, so no new accent is needed. In a dense grid, limit orange to the selected row, the active tab and cited passages, so green, rose and amber stay readable.
