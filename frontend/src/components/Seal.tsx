import { useEffect, useState } from 'react'
import { api } from '../api'
import { FORECAST_CONTEXT, fromBase64, verify } from '../pqc'

type Checked = { at: number; probability: number; ok: boolean; count: number; copy: string }

/** The latest signed forecast for a stock, verified here in the browser. Shows nothing if there is none. */
export default function Seal({ ticker, probability }: { ticker: string; probability: number }) {
  const [seal, setSeal] = useState<Checked | null>(null)

  useEffect(() => {
    let current = true
    void (async () => {
      try {
        const [{ seals }, info] = await Promise.all([api.seals(ticker), api.signing()])
        const latest = seals?.[0]
        if (!latest) return
        const ok = await verify(fromBase64(info.server_public_key), latest.statement, fromBase64(latest.signature), FORECAST_CONTEXT)
        const s = JSON.parse(latest.statement) as { made_at: number; probability: number }
        const copy = JSON.stringify({ ...latest, server_public_key: info.server_public_key }, null, 2)
        if (current) setSeal({ at: s.made_at, probability: s.probability, ok, count: seals.length, copy })
      } catch {
        if (current) setSeal(null)
      }
    })()
    return () => {
      current = false
    }
  }, [ticker, probability])

  if (!seal) return null
  return (
    <p className="seal">
      <span className={seal.ok ? 'ok' : 'held-text'}>
        {seal.ok ? 'Sealed forecast: signature verified.' : 'Sealed forecast: signature does NOT verify.'}
      </span>{' '}
      {Math.round(seal.probability * 100)}%, signed {new Date(seal.at * 1000).toLocaleString('en-IN')}.{' '}
      <a href={`data:application/json,${encodeURIComponent(seal.copy)}`} download={`forecast-${ticker}-${seal.at}.json`}>
        Keep a copy
      </a>{' '}
      to check later that we did not change it.
    </p>
  )
}
