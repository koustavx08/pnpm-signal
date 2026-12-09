---
name: Signal
description: A research desk dressed as a precision camera. Black ground, one hot orange, hairline frames, all monospace.
colors:
  primary: "#ff2f00"
  primary-hover: "#ff5230"
  ground: "#000000"
  panel: "#0a0a0b"
  panel-raised: "#121214"
  device-body: "#050505"
  rule: "#2a2a2d"
  rule-strong: "#4a4a4f"
  ink: "#f5f5f7"
  muted: "#a1a1a6"
  dim: "#9d9da3"
  gain: "#38d996"
  loss: "#ff6b8b"
  held: "#ffc247"
  focus: "#ffffff"
typography:
  display:
    fontFamily: "'Martian Mono Variable', 'JetBrains Mono', ui-monospace, Consolas, monospace"
    fontSize: "clamp(2.75rem, 6.2vw, 6rem)"
    fontWeight: 700
    lineHeight: 0.95
    letterSpacing: "-0.04em"
  headline:
    fontFamily: "'Martian Mono Variable', 'JetBrains Mono', ui-monospace, Consolas, monospace"
    fontSize: "1.375rem"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "-0.03em"
  title:
    fontFamily: "'Martian Mono Variable', 'JetBrains Mono', ui-monospace, Consolas, monospace"
    fontSize: "1.0625rem"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "-0.01em"
  body:
    fontFamily: "'JetBrains Mono', ui-monospace, Consolas, 'Nirmala UI', monospace"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.65
  label:
    fontFamily: "'JetBrains Mono', ui-monospace, Consolas, 'Nirmala UI', monospace"
    fontSize: "0.75rem"
    fontWeight: 500
    letterSpacing: "0.04em"
rounded:
  control: "2px"
  device: "2.25rem"
  pill: "999px"
spacing:
  xs: "0.25rem"
  sm: "0.75rem"
  md: "1.25rem"
  lg: "1.5rem"
  xl: "3rem"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.ground}"
    rounded: "{rounded.pill}"
    height: "2.75rem"
    padding: "0 1.4rem"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0.55rem 0.9rem"
  input:
    backgroundColor: "{colors.ground}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0.55rem 0.65rem"
  chip:
    textColor: "{colors.muted}"
    rounded: "{rounded.pill}"
    padding: "0.1rem 0.6rem"
  ticker-strip:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.ground}"
    height: "3.4rem"
  device:
    backgroundColor: "{colors.device-body}"
    rounded: "{rounded.device}"
    width: "17.25rem"
---

# Design System: Signal

## Overview

**Creative North Star: "The Viewfinder"**

Signal is a financial research desk treated as a precision camera. The promise is "frame the evidence before you commit", so structure comes from hairline frames, focus brackets and a spec-sheet grid rather than from cards and stat tiles. The ground is pure black, the ink is off-white, and a single hot orange carries every moment of emphasis. Direction was pinned by the user to the visual language of m-mode.cam and translated from a camera-spec landing page to a research desk.

Density is moderate and technical. Everything is monospace; hierarchy comes from the wide, heavy display face against the lean data face, from uppercase tracking, and from 1px rules. A static film-grain overlay and a seeded dot-cloud canvas give the black some material without any raster files.

**Key Characteristics:**
- Black ground, one orange, three separate status hues.
- Hairline 1px frames and column dividers instead of cards.
- All-monospace type, two families.
- Pill primary action against squared 2px controls.
- Orange ticker strip crossing the hero; blinking block cursor; snapping focus brackets.
- Assets authored in code: SVG roundel mark, feTurbulence grain, seeded canvas dot cloud, CSS device. No raster files ship.

## Colors

Near-monochrome black with one saturated orange, and three status hues that never borrow from it.

### Primary
- **Hot Signal Orange** (#ff2f00): brand mark accents, the pill CTA, the active tab underline, the selected-row inset bar, the ticker strip fill, the cited-passage highlight (`mark`, citation chips), the pipeline CTA cell, the block cursor, the focus-bracket corner, text selection. Hover lifts to #ff5230. Text on orange is always black.

### Neutral
- **Void Black** (#000000): page ground, inputs, document panes.
- **Panel Black** (#0a0a0b) and **Raised Panel** (#121214): feed/evidence columns, hover and selected rows, banner.
- **Device Black** (#050505): body of the hero device.
- **Hairline** (#2a2a2d) and **Strong Hairline** (#4a4a4f): frames, dividers; strong for control borders and the device edge.
- **Off-White Ink** (#f5f5f7): primary text, focus brackets, range dots, active segment fill.
- **Muted** (#a1a1a6) and **Dim** (#9d9da3): secondary text and spec labels.
- **Focus White** (#ffffff): 2px focus outline, 2px offset.

### Status
- **Gain Green** (#38d996): gains, verified/ok.
- **Loss Rose** (#ff6b8b): losses, drawdown bars.
- **Held Amber** (#ffc247): held-out items, warnings, model-authored pipeline stages.

### Named Rules
**The One Orange Rule.** Orange means brand, primary action, active state, cited passage, ticker. It never means loss or warning; those have their own hues.
**The Black-On-Orange Rule.** Any text placed on an orange fill is #000, never white.
**The No Colour-Only Rule.** Gain and loss always pair colour with sign or direction mark (PRODUCT.md accessibility commitment).

## Typography

**Display Font:** Martian Mono Variable (fallback JetBrains Mono, ui-monospace), self-hosted via @fontsource-variable, weight axis in use.
**Body Font:** JetBrains Mono (400, 500, 700), self-hosted via @fontsource, with tabular numerals on body.

**Character:** A wide, heavy monospace for headlines and readouts over a lean monospace for reading and data. Both are monospace, so the desk reads as an instrument.

### Hierarchy
- **Display** (700, clamp(2.75rem, 6.2vw, 6rem), 0.95, -0.04em): the hero SIGNAL wordmark. The statement block uses 600 at clamp(1.5rem, 4.1vw, 4.25rem).
- **Headline** (600, 1.375rem, 1.15, -0.03em): section titles, desk title, pipeline title.
- **Title** (600, 1.0625rem, uppercase h2/pipeline h3): panel and stage headings. Forecast probabilities are 700 display at 1.0625rem in rows and 3.25rem in the device.
- **Body** (400, 0.875rem, 1.65): reading text, capped at 62-70ch for ledes, arguments and explainer.
- **Label** (500, 0.75rem, 0.04-0.08em tracking, uppercase for form labels, table heads, tabs, buttons): chrome and metadata.

Scale: 0.75 / 0.875 / 1.0625 / 1.375rem (`--step--1` to `--step-2`).

### Named Rules
**The Two Mono Rule.** Display face for headings, readouts and numbers that matter; data face for everything else. No third family, no proportional face.
**The Uppercase Chrome Rule.** Uppercase with positive tracking is for labels and controls; running text stays sentence case.

## Layout

Hairline-gridded. Containers: hero and pipeline cap at 90rem, desk at 120rem, with side padding clamp(0.75rem, 3vw, 3rem). Hero frame is a three-column grid (1.25fr / 19.5rem / 1fr) with 1px dividers; the device overlaps the frame edge. The desk is three columns: 19rem feed, fluid centre, 24rem sticky evidence pane. Pipeline is a 4-up hairline grid (min 13.5rem cells) whose last cell is an orange CTA.

Spacing rhythm is rem-based and loose around frames (1.25 to 3rem) and tight within data (0.25 to 0.75rem). Breakpoints: 1180px (evidence drops below, hero right column spans full, pipeline 2-up) and 760px (single column, range bars and deltas hidden, ticker label hidden, grids scroll).

## Elevation & Depth

Flat. Depth is tonal (ground, panel, raised panel) and structural (hairlines). The single exception is the hero device, which carries a 6px dark ring and a deep soft drop (`0 0 0 6px #0b0b0c, 0 1.5rem 3rem rgba(0,0,0,0.7)`) to lift it over the frame. A fixed film-grain overlay (feTurbulence, 6% opacity, z-index 60, non-interactive) sits over everything.

### Named Rules
**The Flat-By-Default Rule.** Surfaces are flat at rest; only the device is lifted. Hover changes border or fill, not shadow.

## Shapes

Two registers: squared and round. Controls, inputs and segmented buttons use a 2px radius; the primary action, chips and the shutter are fully round (999px / 50%); the device is a 2.25rem rounded body with a pill notch. Structure is 1px hairlines; there are no rounded cards. Focus brackets are 2px L-shaped corners (three ink, one orange) that snap in from 1.7x scale over 0.7s.

## Components

### Buttons
- **Primary:** orange pill, black bold text, 2.75rem tall in hero (padding 0 1.4rem), `button.primary` in the desk. Hover lifts 1px and lightens to #ff5230.
- **Default / ghost:** transparent, 1px strong hairline, 2px radius, uppercase 0.75rem, hover border to ink and fill to raised panel. Disabled 45% opacity.
- **Link button:** underlined ink text, 3px offset.
- **Segmented:** squared, active segment ink fill with black text.

### Inputs / Fields
Black fill, 1px strong hairline, 2px radius, placeholders in dim. Selects use a hand-drawn chevron. Focus is the global 2px white outline.

### Chips
Pill outline. `ok` in gain, `held` in held amber, `metric` muted, `cite` orange outline (filled orange with black text when active). Citation chips are the interactive route into the evidence pane.

### Navigation
Underline tabs: muted uppercase, active ink text with 2px orange underline; hover shows a strong-hairline underline. Rows in lists show selection by raised fill plus a 2px orange inset bar. Tabs scroll horizontally on mobile.

### Ticker strip
Full-width orange band, 3.4rem, black text, continuous 55s linear marquee that pauses on hover and becomes scrollable under reduced motion. Events separated by 1.75rem black rules.

### Viewfinder device (signature)
A phone-like body holding live forecast name, 3.25rem probability, direction, range track, readouts and a quote framed by focus brackets, with a circular shutter button that fills orange on hover. The cited quote gets the orange bottom-right bracket and orange cite line.

### Pipeline
Four-column hairline grid of numbered stages (orange display numeral, title, muted description, who-acts line in ink, or amber when a model acts), ending in an orange statement cell.

### Evidence pane and marks
Source text in a black bordered, scrollable box; the cited passage is a `mark` in orange with black text and a one-shot white-to-orange flash.

## Do's and Don'ts

### Do:
- **Do** keep orange for brand, primary action, active state, cited passage and the ticker only.
- **Do** build structure from 1px hairlines (#2a2a2d, #4a4a4f) and column dividers.
- **Do** set numbers and headings in Martian Mono, all else in JetBrains Mono.
- **Do** pair gain/loss colour with a sign or direction mark.
- **Do** author any new texture or imagery in code (SVG, canvas, CSS), as the shipped assets are.
- **Do** honour `prefers-reduced-motion`: all animation and transition is switched off.

### Don't:
- **Don't** use orange for loss, error or warning; use loss rose or held amber.
- **Don't** introduce cards with radius and shadow, light backgrounds, a blue accent or a stat-card hero grid.
- **Don't** add a proportional or serif face.
- **Don't** put white text on orange.

## Not canonized (build defects, not rules)

- Muted (#a1a1a6) and Dim (#9d9da3) are near-duplicates; do not add further grays.
- `!important` overrides on `.col-mid` and `.col-left` padding are build workarounds, not a pattern.
- The Martian Mono width axis is not used (`font-stretch: 100%` on the wordmark, `standard.css` imported); do not assume a wdth ramp exists.
