import { useState } from 'react'
import { companyName, rupees, signed } from '../api'
import { RANGES, change, keyStats, points, windowed, type RangeKey } from '../chart'
import { usePrices } from '../usePrices'

const W = 800
const H = 260

export default function PriceChart({ ticker }: { ticker: string }) {
  const { data, error } = usePrices(ticker)
  const [range, setRange] = useState<RangeKey>('6M')
  const [hover, setHover] = useState<number | null>(null)

  if (error) return <p className="error">Price history is unavailable: {error}</p>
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
  const stats = keyStats(data.close, range, own - bench)

  return (
    <section className="chartbox" aria-label={`${companyName(ticker)} price`}>
      <div className="quote">
        <h2>{companyName(ticker)}</h2>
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
        {/* the key restarts the drawing when the stock or range changes */}
        <g key={`${ticker}-${range}`} className="draw">
          <polyline className="line bench" points={points(view.index, min, max, W, H)} />
          <polyline className="line stock" points={points(view.close, min, max, W, H)} />
        </g>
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
