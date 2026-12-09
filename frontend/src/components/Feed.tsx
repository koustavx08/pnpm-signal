import { useState } from 'react'
import { api } from '../api'
import type { IngestResult } from '../types'

type Props = { busy: boolean; onIngested: (r: IngestResult) => void; onRerun: () => void; last: IngestResult | null }

const SHOCKS = [
  { kind: 'rate_hike', label: 'RBI raises rates', hint: 'A real, credible event' },
  { kind: 'fake_fraud', label: 'Fraud rumour', hint: 'Unverified claim from social media' },
  { kind: 'poisoned', label: 'Poisoned document', hint: 'Hidden instruction in a blog post' },
]

function newsSummary(r: Awaited<ReturnType<typeof api.refreshNews>>): string {
  if (r.mode === 'none') return 'Could not reach any news source, and there is no saved copy yet.'
  const offline = r.mode === 'cache' ? 'Offline: using the last saved news. ' : ''
  return `${offline}Read ${r.ingested} new items: ${r.accepted} facts accepted, ${r.held} held for corroboration, ${r.attacks_caught} attacks caught.`
}

export default function Feed({ busy, onIngested, onRerun, last }: Props) {
  const [source, setSource] = useState('')
  const [tier, setTier] = useState('AUTO')
  const [text, setText] = useState('')
  const [err, setErr] = useState('')
  const [sending, setSending] = useState(false)
  const [newsMsg, setNewsMsg] = useState('')

  /** Runs one request, blocking the buttons while it is out and showing any failure. */
  async function send(task: () => Promise<void>) {
    setErr('')
    setSending(true)
    try {
      await task()
    } catch (x) {
      setErr((x as Error).message)
    } finally {
      setSending(false)
    }
  }

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    void send(async () => {
      onIngested(await api.ingest({ source: source.trim() || 'unknown', tier, text }))
      setText('')
    })
  }

  const refreshNews = () => {
    setNewsMsg('')
    void send(async () => {
      setNewsMsg(newsSummary(await api.refreshNews()))
      onRerun()
    })
  }

  const shock = (kind: string) => void send(async () => onIngested(await api.shock(kind)))

  return (
    <section className="feed" aria-label="News feed">
      <h2>Add news</h2>
      <button type="button" className="secondary" disabled={sending || busy} onClick={refreshNews}>
        {sending ? 'Fetching…' : 'Get the latest news'}
      </button>
      {newsMsg && (
        <p className="muted small" role="status">
          {newsMsg}
        </p>
      )}
      <form onSubmit={submit} className="stack">
        <label>
          Source
          <input value={source} onChange={(e) => setSource(e.target.value)} placeholder="e.g. nseindia.com" />
        </label>
        <label>
          Source type
          <select value={tier} onChange={(e) => setTier(e.target.value)}>
            <option value="AUTO">Auto-detect from source</option>
            <option value="EXCHANGE">Exchange or regulator</option>
            <option value="MAJOR_NEWS">Major news</option>
            <option value="AGGREGATOR">Blog or aggregator</option>
            <option value="SOCIAL">Social media</option>
          </select>
        </label>
        <label>
          Text
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={5}
            placeholder="Paste a headline, filing or forwarded message"
          />
        </label>
        <button className="primary" disabled={sending || text.trim().length < 10}>
          {sending ? 'Checking…' : 'Check this item'}
        </button>
      </form>
      {err && (
        <p className="error" role="alert">
          {err}
        </p>
      )}

      <h2>Try a scenario</h2>
      <ul className="shocks">
        {SHOCKS.map((s) => (
          <li key={s.kind}>
            <button onClick={() => shock(s.kind)} disabled={sending}>
              <span>{s.label}</span>
              <small>{s.hint}</small>
            </button>
          </li>
        ))}
      </ul>
      <button className="rerun" onClick={onRerun} disabled={busy}>
        {busy ? 'Updating…' : 'Update forecasts'}
      </button>

      {last && <IngestSummary r={last} />}
    </section>
  )
}

function IngestSummary({ r }: { r: IngestResult }) {
  const injected = r.findings.filter((f) => f.kind === 'prompt_injection' || f.kind === 'hidden_text' || f.kind === 'bidi')
  return (
    <div className="ingest" aria-live="polite">
      <h3>Last item: {r.doc_id}</h3>
      {r.tainted && (
        <p className="held-text">
          Attack detected and removed ({injected.length} finding{injected.length === 1 ? '' : 's'}). This source was demoted and needs
          corroboration.
        </p>
      )}
      <ul className="plain">
        {r.accepted.length > 0 && (
          <li className="ok">Accepted: {r.accepted.map((f) => `${f.entity} (${f.event_type.replace('_', ' ')})`).join(', ')}</li>
        )}
        {r.held.map((h, i) => (
          <li key={i} className="held-text">
            Held: {h.reason}
          </li>
        ))}
        {r.dropped.map((h, i) => (
          <li key={i} className="held-text">
            Dropped: {h.reason}
          </li>
        ))}
        {!r.accepted.length && !r.held.length && !r.dropped.length && <li>No market-relevant claim found in this item.</li>}
      </ul>
    </div>
  )
}
