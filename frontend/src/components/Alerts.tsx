import { useEffect, useState } from 'react'
import { api, signed } from '../api'
import type { Alert } from '../types'

export default function Alerts({ watching }: { watching: boolean }) {
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState('')

  useEffect(() => {
    api
      .alerts()
      .then((a) => setAlerts([...a].reverse()))
      .catch(() => undefined)
    const es = new EventSource('/api/alerts/stream')
    es.addEventListener('alert', (e) => {
      const a = JSON.parse((e as MessageEvent).data) as Alert
      setAlerts((s) => (s.some((x) => x.id === a.id) ? s : [a, ...s]))
    })
    return () => es.close()
  }, [])

  async function check() {
    setBusy(true)
    setNote('')
    try {
      const fresh = await api.tick()
      setAlerts((s) => [...fresh.filter((a) => !s.some((x) => x.id === a.id)).reverse(), ...s])
      setNote(fresh.length ? `${fresh.length} new alert${fresh.length > 1 ? 's' : ''}.` : 'No unusual moves right now.')
    } catch (e) {
      setNote((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <h2>Price watch</h2>
      <p className="muted">
        The watch agent compares each stock's move today with its own normal daily swing. When a move is unusually large, it re-runs the
        research and explains it, citing verified evidence or saying there is none. It never tells you to buy or sell.
      </p>
      <p className="muted">
        {watching ? 'The background watch is running.' : 'The background watch is off. You can still check prices now.'}
      </p>
      <button onClick={check} disabled={busy}>
        {busy ? 'Checking prices…' : 'Check prices now'}
      </button>
      {note && <p aria-live="polite">{note}</p>}
      {alerts.length === 0 ? (
        <p className="muted">No alerts yet.</p>
      ) : (
        <ul className="ruled">
          {alerts.map((a) => (
            <li key={a.id}>
              <p>
                <strong>{a.name}</strong> <span className={a.kind === 'drop' ? 'delta down' : 'delta up'}>{signed(a.move)}</span> at{' '}
                {a.price} ·{' '}
                <small>
                  {new Date(a.ts).toLocaleTimeString()} · data: {a.data_source}
                </small>
              </p>
              <p className="argtext">{a.summary}</p>
              <p className="muted small">{a.disclaimer}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
