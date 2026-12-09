import { WATCHLIST, pct, signed } from '../api'
import type { Portfolio as P } from '../types'

const CHECKS: Record<string, string> = {
  position_limit: 'No stock above 10%',
  sector_limit: 'No sector above 25%',
  cash_buffer: 'At least 10% in cash',
  drawdown_limit: 'Worst stress loss within 12%',
}

export default function Portfolio({ p }: { p: P }) {
  const w = Object.entries(p.weights).sort((a, b) => b[1] - a[1])
  const worst = Math.max(0.0001, ...p.stress.map((s) => -s.portfolio_loss))
  return (
    <div className="portfolio">
      <h2>Paper portfolio</h2>
      <p className="muted">A practice portfolio for learning. No real money, no real trades.</p>

      <h3>Holdings</h3>
      {w.length === 0 ? (
        <p className="muted">Nothing cleared the minimum edge, so the portfolio is all cash. That is a valid answer.</p>
      ) : (
        <ul className="bars">
          {w.map(([t, x]) => (
            <li key={t}>
              <span>{WATCHLIST[t] ?? t}</span>
              <span className="bar"><i style={{ width: `${(x / 0.1) * 100}%` }} /></span>
              <span className="num">{pct(x, 1)}</span>
            </li>
          ))}
          <li>
            <span>Cash</span>
            <span className="bar"><i className="cash" style={{ width: `${Math.min(100, p.cash * 100)}%` }} /></span>
            <span className="num">{pct(p.cash, 1)}</span>
          </li>
        </ul>
      )}

      <h3>Limits</h3>
      <ul className="plain checks">
        {Object.entries(p.checks).map(([k, ok]) => (
          <li key={k} className={ok ? 'ok' : 'held-text'}>
            {ok ? 'Met' : 'Broken'}: {CHECKS[k] ?? k}
          </li>
        ))}
      </ul>
      {p.notes.map((n, i) => (
        <p key={i} className="note">{n}</p>
      ))}

      <h3>If markets turn</h3>
      <ul className="bars stress">
        {p.stress.map((s) => (
          <li key={s.scenario}>
            <span>{s.scenario}</span>
            <span className="bar"><i className="loss" style={{ width: `${(-s.portfolio_loss / worst) * 100}%` }} /></span>
            <span className="num">{signed(s.portfolio_loss, 2)}</span>
          </li>
        ))}
      </ul>
      <p className="muted small">{p.disclaimer}</p>
    </div>
  )
}
