import { rupees, signed } from './api'
import type { PriceSeries } from './types'

export const RANGES = { '1M': 21, '6M': 126, '1Y': 252, '2Y': 500 } as const
export type RangeKey = keyof typeof RANGES

/** Change over the last `n` trading days, or null when there is not enough history. */
export function change(values: number[], n: number): number | null {
  if (values.length <= n) return null
  return values[values.length - 1] / values[values.length - 1 - n] - 1
}

/** The visible window, with the index rescaled to start where the stock starts so the two lines compare. */
export function windowed(s: PriceSeries, range: RangeKey) {
  const from = Math.max(0, s.close.length - RANGES[range] - 1)
  const close = s.close.slice(from)
  const idx = s.index.slice(from)
  const scale = idx.length ? close[0] / idx[0] : 1
  return { dates: s.dates.slice(from), close, index: idx.map((v) => v * scale) }
}

/** SVG polyline points for `values` inside a w by h box, using a shared min and max. */
export function points(values: number[], min: number, max: number, w: number, h: number): string {
  const span = max - min || 1
  const step = values.length > 1 ? w / (values.length - 1) : 0
  return values.map((v, i) => `${(i * step).toFixed(1)},${(h - ((v - min) / span) * h).toFixed(1)}`).join(' ')
}

const signedOrNa = (x: number | null) => (x === null ? 'n/a' : signed(x))

/** The figures under the price chart, as label and text. */
export function keyStats(close: number[], range: RangeKey, versusIndex: number): [string, string][] {
  const year = close.slice(-RANGES['1Y'])
  return [
    ['1 month', signedOrNa(change(close, RANGES['1M']))],
    ['6 months', signedOrNa(change(close, RANGES['6M']))],
    ['1 year', signedOrNa(change(close, RANGES['1Y']))],
    ['52-week high', rupees(Math.max(...year))],
    ['52-week low', rupees(Math.min(...year))],
    [`Vs Nifty, ${range}`, signed(versusIndex)],
  ]
}
