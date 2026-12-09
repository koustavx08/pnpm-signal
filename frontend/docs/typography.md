# Typography

Source of truth: `src/styles/tokens.css` and `src/styles/base.css`.

## Families

| Token | Family | Use |
|---|---|---|
| `--display` | Martian Mono Variable | Headings, wordmark, large probabilities |
| `--mono` | JetBrains Mono 400/500/700 | Body, data, controls |

Both are self-hosted through `@fontsource`. Hindi falls back to Nirmala UI. `font-variant-numeric: tabular-nums` is set on `body`, so number columns align.

## Scale

| Token | Size | Use |
|---|---|---|
| `--step--1` | 0.75rem | Labels, tabs, table heads, metadata |
| `--step-0` | 0.875rem | Body, line height 1.65 |
| `--step-1` | 1.0625rem | Panel titles |
| `--step-2` | 1.375rem | Page title |

## Rules for the desk

- Nothing below 0.75rem.
- Running text stays sentence case; uppercase is only for short labels.
- Prose is capped near 70 characters per line.
- Numbers are right-aligned in tables, with a sign on every change.

## Proposed for the terminal layout (not applied)

- A dense data row: 0.8125rem, line height 1.35.
- Martian Mono is wide, so keep it to the selected stock's name and probability. Use JetBrains Mono for panel headers.
- Long argument text keeps the current 1.65 line height.
