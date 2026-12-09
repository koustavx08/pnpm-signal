import { WATCHLIST, pct, rupees, signed } from '../api'
import { change, points } from '../chart'
import type { Analysis, Change, Thesis } from '../types'
import { usePrices } from '../usePrices'

type Props = { analysis: Analysis | null; selected: string; onSelect: (t: string) => void }
type RowProps = { ticker: string; name: string; thesis?: Thesis; moved?: Change; open: boolean; onSelect: (t: string) => void }

const SPARK_DAYS = 63
const tone = (x: number) => (x < 0 ? 'down' : 'up')

export default function Watchlist({ analysis, selected, onSelect }: Props) {
  return (
    <ul className="watch" aria-label="Stocks">
      {Object.entries(WATCHLIST).map(([t, name]) => (
        <li key={t}>
          <Row
            ticker={t}
            name={name}
            thesis={analysis?.theses[t]}
            moved={analysis?.changes.find((c) => c.ticker === t && c.before !== null)}
            open={t === selected}
            onSelect={onSelect}
          />
        </li>
      ))}
    </ul>
  )
}

function Row({ ticker, name, thesis, moved, open, onSelect }: RowProps) {
  const { data } = usePrices(ticker) // on failure the row simply shows no price
  const close = data?.close?.length ? data.close : undefined
  const day = close ? change(close, 1) : null
  const spark = close?.slice(-SPARK_DAYS)
  return (
    <button className={open ? 'row on' : 'row'} aria-pressed={open} onClick={() => onSelect(ticker)}>
      <span className="who">
        <strong>{name}</strong>
        <small className={day === null ? '' : tone(day)}>
          {close ? rupees(close[close.length - 1]) : ticker} {day === null ? '' : signed(day, 2)}
        </small>
      </span>
      <svg className="spark" viewBox="0 -2 60 24" aria-hidden="true">
        {spark && <polyline points={points(spark, Math.min(...spark), Math.max(...spark), 60, 20)} />}
      </svg>
      <span className="prob" title="Chance of beating the Nifty 50 over 4 weeks">
        {thesis ? pct(thesis.probability) : '…'}
        {moved && <small className={tone(moved.delta)}>{signed(moved.delta)}</small>}
      </span>
    </button>
  )
}
