import { clip } from '../tickerLines'
import { signed, pct, WATCHLIST } from '../api'
import { useCountUp } from '../motion'
import type { Analysis } from '../types'

function DirMark({ d }: { d?: string }) {
  const path = d === 'outperform' ? 'M1 8L5 1l4 7z' : d === 'underperform' ? 'M1 1h8L5 8z' : 'M1 2h8v5H1z'
  return (
    <svg className="dirmark" width="10" height="9" viewBox="0 0 10 9" aria-hidden="true">
      <path d={path} fill="currentColor" />
    </svg>
  )
}

export function Viewfinder({
  analysis,
  selected,
  live,
  onEnter,
}: {
  analysis: Analysis | null
  selected: string
  live: boolean
  onEnter: () => void
}) {
  const hasProof = (k: string) => !!analysis?.theses[k]?.verified.some((v) => v.ok)
  // show the open stock; if it has no verified passage yet, feature one that does (labelled), never invent a quote
  const featured = analysis ? (hasProof(selected) ? selected : (Object.keys(analysis.theses).find(hasProof) ?? selected)) : selected
  const th = analysis?.theses[featured]
  const proof = th?.verified.find((v) => v.ok)
  const ok = th ? th.verified.filter((v) => v.ok).length : 0
  const total = analysis ? Object.keys(analysis.theses).length : 0
  const shown = useCountUp(th ? Math.round(th.probability * 100) : null)
  const dirCls = th?.direction === 'outperform' ? 'up' : th?.direction === 'underperform' ? 'down' : ''
  const sc = (x: number) => Math.max(0, Math.min(100, ((x - 0.3) / 0.4) * 100))
  const held = analysis?.held.length ?? 0
  const attacks = analysis?.security_log.length ?? 0
  return (
    <div className="device" role="group" aria-label="Live forecast viewfinder">
      <div className="device-top">
        <span>{live ? 'LIVE PRICES' : 'DEMO DATA'}</span>
        <span>4W VS NIFTY 50</span>
      </div>
      <div className="vf" key={featured}>
        <p className="vf-name">
          {WATCHLIST[featured] ?? featured}
          {featured !== selected && <small> · FEATURED</small>}
        </p>
        <p className={`vf-prob ${dirCls}`}>{shown != null ? `${Math.round(shown)}%` : '--'}</p>
        <p className={`vf-dir ${dirCls}`}>
          {th ? (
            <>
              <DirMark d={th.direction} /> {th.direction.toUpperCase()}
            </>
          ) : (
            'RUNNING THE DESK'
          )}
        </p>
        <span className="range vf-range" aria-hidden="true">
          <i className="mid" />
          {th && <i className="band" style={{ left: `${sc(th.interval[0])}%`, width: `${sc(th.interval[1]) - sc(th.interval[0])}%` }} />}
          {th && <i className="dot" style={{ left: `${sc(th.probability)}%` }} />}
        </span>
        <p className="vf-range-text">{th ? `RANGE ${pct(th.interval[0])} TO ${pct(th.interval[1])}` : ' '}</p>
        <blockquote className={proof ? 'vf-quote framed' : 'vf-quote'}>
          {proof && (
            <>
              <i className="br tl" />
              <i className="br tr" />
              <i className="br bl" />
              <i className="br brr" />
            </>
          )}
          {proof ? (
            <>
              <span>“{clip(proof.claim.quote, 112)}”</span>
              <cite>{proof.claim.doc_id} · EXACT PASSAGE FOUND</cite>
            </>
          ) : (
            <span className="dim">
              {analysis
                ? `0 OF ${total} STOCKS HAVE A VERIFIED PASSAGE YET. FORECASTS STAY NEAR THEIR BASELINE.`
                : 'Waiting for prices and evidence.'}
            </span>
          )}
        </blockquote>
      </div>
      <dl className="readout">
        <div>
          <dt>BASE</dt>
          <dd>{th ? pct(th.prior, 1) : '--'}</dd>
        </div>
        <div>
          <dt>EVIDENCE</dt>
          <dd>{th ? signed(th.adjustment) : '--'}</dd>
        </div>
        <div>
          <dt>CITED</dt>
          <dd>{th ? `${ok}/${th.verified.length}` : '--'}</dd>
        </div>
        <div>
          <dt>KEPT OUT</dt>
          <dd>{analysis ? held : '--'}</dd>
        </div>
        <div>
          <dt>ATTACKS</dt>
          <dd>{analysis ? attacks : '--'}</dd>
        </div>
        <div>
          <dt>LEDGER</dt>
          <dd>{analysis ? (analysis.ledger_ok ? 'OK' : 'BROKEN') : '--'}</dd>
        </div>
      </dl>
      <button className="shutter" onClick={onEnter} aria-label="Open the desk">
        <span />
      </button>
    </div>
  )
}
