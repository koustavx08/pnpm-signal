import { useState } from 'react'
import { api } from '../api'
import type { TipResult } from '../types'

const VERDICTS: Record<TipResult['verdict'], [string, string]> = {
  manipulation: ['Do not trust this', 'It contains hidden text or instructions aimed at software that reads it.'],
  hype: ['Treat as hype', 'It uses the language of pump-and-dump tips.'],
  unsupported: ['Not backed up', 'Our verified sources report no such event. That does not prove it is false.'],
  related: ['Similar news is verified', 'Trusted sources report this kind of event. Compare the details below.'],
  nothing_to_check: ['Nothing to check', 'We found no company event in this text that we know how to check.'],
}

export default function TipCheck() {
  const [text, setText] = useState('')
  const [result, setResult] = useState<TipResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    setResult(null)
    try {
      setResult(await api.checkTip(text))
    } catch (x) {
      setError((x as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="trade">
      <h2>Check a tip</h2>
      <p className="muted">
        Paste a forwarded message or headline. It is compared with the news this desk has verified, and is never added to it.
      </p>
      <form onSubmit={submit} className="stack">
        <label>
          The tip
          <textarea rows={4} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} />
        </label>
        <button className="primary" disabled={busy || !text.trim()}>
          {busy ? 'Checking…' : 'Check this tip'}
        </button>
      </form>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div aria-live="polite">
        {result && (
          <>
            <h3 className={result.verdict === 'related' ? 'ok' : 'held-text'}>{VERDICTS[result.verdict][0]}</h3>
            <p>{VERDICTS[result.verdict][1]}</p>
            {result.warnings.length > 0 && (
              <ul>
                {result.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            )}
            <ul className="plain bet-list">
              {result.claims.map((c, i) => (
                <li key={i}>
                  <strong>
                    {c.company}: {c.event.replace(/_/g, ' ')}
                  </strong>
                  <span className="muted">In your tip: “{c.quote}”</span>
                  {c.sources.map((s) => (
                    <span key={s.doc_id}>
                      {s.source}: “{s.quote}”
                    </span>
                  ))}
                  {c.sources.length === 0 && <span className="held-text">No verified source.</span>}
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </div>
  )
}
