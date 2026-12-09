import { TIERS, WATCHLIST } from '../api'
import type { Analysis } from '../types'

export default function Trust({ a }: { a: Analysis }) {
  return (
    <div className="trust">
      <h2>What we kept out</h2>
      <p className="muted">Items that did not earn a place in the thesis. They stay visible so you can see why.</p>
      {a.held.length === 0 ? (
        <p className="muted">Nothing held back so far. Try the fraud rumour from the feed panel.</p>
      ) : (
        <ul className="ruled">
          {a.held.map((h, i) => (
            <li key={i}>
              <p>
                <strong>{WATCHLIST[h.ticker] ?? h.ticker}</strong> · {h.event.replace(/_/g, ' ')} · {h.doc_id} from {h.source} (
                {TIERS[h.tier]})
              </p>
              <p className="argtext">{h.text}</p>
              <p className="held-text">{h.reason}</p>
            </li>
          ))}
        </ul>
      )}

      <h2>Attacks caught</h2>
      {a.security_log.length === 0 ? (
        <p className="muted">No attacks logged so far. Try the poisoned document.</p>
      ) : (
        <ul className="ruled">
          {a.security_log.map((s, i) => (
            <li key={i}>
              <p>
                <strong>{s.source}</strong>: {s.title || 'untitled'}. Risk {Math.round(s.risk * 100)} out of 100, action:{' '}
                {s.action.replace(/_/g, ' ')}.
              </p>
              <ul className="plain">
                {s.findings.map((f, k) => (
                  <li key={k}>
                    <span className="chip held">{f.kind.replace(/_/g, ' ')}</span> {f.detail}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
