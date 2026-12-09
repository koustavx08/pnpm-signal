import { useEffect, useState } from 'react'
import { WATCHLIST, api, signed } from '../api'
import { RANGES, change, points, windowed, type RangeKey } from '../chart'
import type { PriceSeries } from '../types'

const W = 800
const H = 260
const rupees = (v: number) => `₹${v.toLocaleString('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 })}`

export default function PriceChart({ ticker }: { ticker: string }) {
  const [loaded, setLoaded] = useState<{ id: string; data?: PriceSeries; err?: string } | null>(null)
  const [range, setRange] = useState<RangeKey>('6M')
  const [hover, setHover] = useState<number | null>(null)

  useEffect(() => {
    api
      .prices(ticker)
      .then((data) => setLoaded({ id: ticker, data }))
      .catch((e: Error) => setLoaded({ id: ticker, err: e.message }))
  }, [ticker])

  const current = loaded?.id === ticker ? loaded : null
  const data = current?.data
  if (current?.err) return <p className="error">Price history is unavailable: {current.err}</p>
  if (!data?.close?.length) return <p className="muted chartbox">Loading price history…</p>

  const view = windowed(data, range)
  const all = [...view.close, ...view.index]
  const min = Math.min(...all)
  const max = Math.max(...all)
  const n = view.close.length
  const i = hover === null ? n - 1 : Math.min(hover, n - 1)
  const own = view.close[n - 1] / view.close[0] - 1
  const bench = view.index[n - 1] / view.index[0] - 1
  const day = change(data.close, 1)
  const year = data.close.slice(-252)
  const stats: [string, string][] = [
    ['1 month', fmt(change(data.close, 21))],
    ['6 months', fmt(change(data.close, 126))],
    ['1 year', fmt(change(data.close, 252))],
    ['52-week high', rupees(Math.max(...year))],
    ['52-week low', rupees(Math.min(...year))],
    [`Vs Nifty, ${range}`, signed(own - bench)],
  ]

  return (
    <section className="chartbox" aria-label={`${WATCHLIST[ticker] ?? ticker} price`}>
      <div className="quote">
        <h2>{WATCHLIST[ticker] ?? ticker}</h2>
        <strong>{rupees(data.close[data.close.length - 1])}</strong>
        {day !== null && <span className={day < 0 ? 'down' : 'up'}>{signed(day, 2)}</span>}
        <small className="muted">
          last daily close, {data.dates[data.dates.length - 1]}
          {data.source === 'synthetic-demo' ? ', demo data' : ''}
        </small>
        <div className="seg" role="group" aria-label="Chart range">
          {(Object.keys(RANGES) as RangeKey[]).map((k) => (
            <button key={k} className={k === range ? 'on' : ''} aria-pressed={k === range} onClick={() => setRange(k)}>
              {k}
            </button>
          ))}
        </div>
      </div>
      <p className="legend">
        <span className="key stock">
          {view.dates[i]}: {rupees(view.close[i])}
        </span>
        <span className="key bench">Nifty 50, rescaled to the same start</span>
      </p>
      <svg
        className="pricechart"
        viewBox={`0 -6 ${W} ${H + 12}`}
        preserveAspectRatio="none"
        role="img"
        aria-label={`Over ${range} the stock moved ${signed(own)} and the Nifty 50 moved ${signed(bench)}`}
        onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect()
          setHover(Math.round(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (n - 1)))
        }}
      >
        {[0, 0.5, 1].map((f) => (
          <line key={f} className="gridline" x1="0" x2={W} y1={H * f} y2={H * f} />
        ))}
        <polyline className="line bench" points={points(view.index, min, max, W, H)} />
        <polyline className="line stock" points={points(view.close, min, max, W, H)} />
        {hover !== null && <line className="cross" x1={(i / (n - 1)) * W} x2={(i / (n - 1)) * W} y1="0" y2={H} />}
      </svg>
      <dl className="stats">
        {stats.map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

const fmt = (x: number | null) => (x === null ? 'n/a' : signed(x))
