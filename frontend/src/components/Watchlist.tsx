import { useEffect, useState } from 'react'
import { WATCHLIST, api, pct, signed } from '../api'
import { change, points } from '../chart'
import type { Analysis, PriceSeries } from '../types'

type Props = { analysis: Analysis | null; selected: string; onSelect: (t: string) => void }

export default function Watchlist({ analysis, selected, onSelect }: Props) {
  const [prices, setPrices] = useState<Record<string, PriceSeries>>({})

  useEffect(() => {
    for (const t of Object.keys(WATCHLIST))
      api
        .prices(t)
        .then((s) => setPrices((p) => ({ ...p, [t]: s })))
        .catch(() => undefined) // the row simply shows no price
  }, [])

  return (
    <ul className="watch" aria-label="Stocks">
      {Object.entries(WATCHLIST).map(([t, name]) => {
        const s = prices[t]?.close?.length ? prices[t] : undefined
        const day = s ? change(s.close, 1) : null
        const spark = s?.close.slice(-63)
        const th = analysis?.theses[t]
        const moved = analysis?.changes.find((c) => c.ticker === t && c.before !== null)
        return (
          <li key={t}>
            <button className={t === selected ? 'row on' : 'row'} aria-pressed={t === selected} onClick={() => onSelect(t)}>
              <span className="who">
                <strong>{name}</strong>
                <small className={day === null ? '' : day < 0 ? 'down' : 'up'}>
                  {s ? `₹${s.close[s.close.length - 1].toLocaleString('en-IN')}` : t} {day === null ? '' : signed(day, 2)}
                </small>
              </span>
              <svg className="spark" viewBox="0 -2 60 24" aria-hidden="true">
                {spark && <polyline points={points(spark, Math.min(...spark), Math.max(...spark), 60, 20)} />}
              </svg>
              <span className="prob" title="Chance of beating the Nifty 50 over 4 weeks">
                {th ? pct(th.probability) : '…'}
                {moved && <small className={moved.delta < 0 ? 'down' : 'up'}>{signed(moved.delta)}</small>}
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
