import { useEffect, useRef } from 'react'
import { WATCHLIST, pct, signed } from '../api'
import { useCountUp, useReveal } from '../motion'
import type { Analysis, Health } from '../types'

/** Original roundel: a ring cut by a signal trace. */
export function Roundel({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 34 34" role="img" aria-label="Signal">
      <circle cx="17" cy="17" r="12.5" fill="none" stroke="currentColor" strokeWidth="3.4" />
      <path d="M1 17h9.5l3-6.5 4.5 13 3.5-6.5H33" fill="none" stroke="var(--brand)" strokeWidth="3.2" strokeLinejoin="miter" />
    </svg>
  )
}

/** A giant "%" that dissolves into drifting dots, drawn procedurally (seeded). No image file involved. */
function GrainGlyph() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const c = ref.current
    if (!c) return
    let dead = false
    const draw = () => {
      if (dead) return
      const w = c.clientWidth
      const h = c.clientHeight
      if (!w || !h) return
      const dpr = Math.min(2, window.devicePixelRatio || 1)
      c.width = w * dpr
      c.height = h * dpr
      const g = c.getContext('2d')!
      g.scale(dpr, dpr)
      const off = document.createElement('canvas')
      off.width = w
      off.height = h
      const o = off.getContext('2d', { willReadFrequently: true })!
      const size = Math.min(h * 0.62, w * 0.75)
      o.font = `700 ${size}px "Martian Mono Variable", monospace`
      o.textBaseline = 'top'
      o.fillText('%', w * 0.08, h * 0.03)
      const px = o.getImageData(0, 0, w, h).data
      let s = 11
      const rnd = () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296
      const step = 3
      for (let y = 0; y < h; y += step) {
        for (let x = 0; x < w; x += step) {
          if (px[(y * w + x) * 4 + 3] < 140) continue
          const fade = x / w // dissolve toward the right
          if (rnd() < fade * 1.1) {
            // detach: drift right and scatter
            const dx = rnd() * w * 0.35 * fade
            g.fillStyle = `rgba(245,245,247,${0.15 + rnd() * 0.5})`
            g.fillRect(x + dx, y + (rnd() - 0.5) * 18 * fade, 1.4, 1.4)
          } else {
            g.fillStyle = `rgba(245,245,247,${0.55 + rnd() * 0.45})`
            g.fillRect(x, y, 2, 2)
          }
        }
      }
    }
    void document.fonts.load('700 40px "Martian Mono Variable"').then(draw, draw)
    return () => {
      dead = true
    }
  }, [])
  return <canvas ref={ref} className="grain-cloud" aria-hidden="true" />
}

const clip = (s: string, n: number) => (s.length <= n ? s : s.slice(0, s.lastIndexOf(' ', n) > 0 ? s.lastIndexOf(' ', n) : n) + '…')

function DirMark({ d }: { d?: string }) {
  const path = d === 'outperform' ? 'M1 8L5 1l4 7z' : d === 'underperform' ? 'M1 1h8L5 8z' : 'M1 2h8v5H1z'
  return (
    <svg className="dirmark" width="10" height="9" viewBox="0 0 10 9" aria-hidden="true">
      <path d={path} fill="currentColor" />
    </svg>
  )
}

function ticks(a: Analysis | null): string[] {
  if (!a)
    return [
      'SCAN · HIDDEN TEXT AND INSTRUCTIONS ARE STRIPPED',
      'LEDGER · EVERY DOCUMENT IS HASHED INTO A CHAIN',
      'VERIFY · EVERY QUOTE MUST EXIST IN ITS SOURCE',
      'WAITING FOR LIVE DATA',
    ]
  const out: string[] = []
  for (const [t, th] of Object.entries(a.theses).slice(0, 8)) {
    const ok = th.verified.filter((v) => v.ok).length
    out.push(`${(WATCHLIST[t] ?? t).toUpperCase()} ${pct(th.probability)} · ${ok}/${th.verified.length} CITATIONS VERIFIED`)
  }
  for (const h of a.held.slice(0, 4))
    out.push(`KEPT OUT · ${h.ticker.replace('.NS', '')} ${h.event.replace(/_/g, ' ')} · ${clip(h.reason.split(':')[0], 46)}`)
  for (const s of a.security_log.slice(0, 3))
    out.push(`ATTACK CAUGHT · ${s.source} · ${s.findings.length} finding${s.findings.length === 1 ? '' : 's'} removed`)
  out.push(a.ledger_ok ? 'LEDGER · CHAIN INTACT' : 'LEDGER · CHAIN BROKEN')
  return out
}

function Viewfinder({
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

type Props = { analysis: Analysis | null; health: Health | null; selected: string; onEnter: () => void }

export default function Hero({ analysis, health, selected, onEnter }: Props) {
  const live = !!health && health.data_source !== 'synthetic-demo'
  const items = ticks(analysis)
  const stRef = useReveal<HTMLDivElement>(0.35)
  return (
    <section className="hero" aria-label="Signal introduction">
      <div className="hero-bar">
        <span className="brand">
          <Roundel /> <strong>SIGNAL</strong>
        </span>
        <span className="hero-desc">AI research desk for Indian stocks</span>
        <span className="spacer" />
        <span className="hero-note">PAPER TRADING ONLY</span>
        <button className="pill" onClick={onEnter}>
          OPEN THE DESK{' '}
          <svg width="12" height="11" viewBox="0 0 12 11" aria-hidden="true">
            <path d="M0 5.5h10M6 1l5 4.5L6 10" fill="none" stroke="currentColor" strokeWidth="2" />
          </svg>
        </button>
      </div>

      <div className="frame">
        <div className="frame-top">
          <span>001 / RESEARCH DESK</span>
          <span>NSE · NIFTY 50</span>
          <span>{health ? health.data_source.toUpperCase() : '...'} · DELAYED</span>
        </div>
        <div className="frame-main">
          <div className="col-left">
            <dl className="spec" aria-label="Desk status">
              <div style={{ ['--i' as string]: 0 }}>
                <dt>LEDGER</dt>
                <dd>{health ? `${health.docs} DOCUMENTS HASHED` : '--'}</dd>
              </div>
              <div style={{ ['--i' as string]: 1 }}>
                <dt>KEPT OUT</dt>
                <dd>{analysis ? `${analysis.held.length} HELD, ${analysis.security_log.length} ATTACKS CAUGHT` : '--'}</dd>
              </div>
              <div style={{ ['--i' as string]: 2 }}>
                <dt>DEBATE</dt>
                <dd>
                  {analysis?.theses[selected]
                    ? `${analysis.theses[selected].rounds ?? 1} ${(analysis.theses[selected].rounds ?? 1) === 1 ? 'ROUND' : 'ROUNDS'} · ${analysis.theses[selected].engine === 'ai' ? 'AI AGENTS' : 'RULE AGENTS'}`
                    : '--'}
                </dd>
              </div>
              <div style={{ ['--i' as string]: 3 }}>
                <dt>MODEL</dt>
                <dd>{health?.llm_last_model ? health.llm_last_model.split('/').pop()!.toUpperCase() : 'OFFLINE RULES'}</dd>
              </div>
              <div style={{ ['--i' as string]: 4 }}>
                <dt>LIMITS</dt>
                <dd>10% STOCK · 25% SECTOR · 10% CASH</dd>
              </div>
            </dl>
            <div className="wm">
              <p className="cap">A RESEARCH DESK THAT SHOWS ITS SOURCES.</p>
              <h1>
                <span className="sr-only">SIGNAL</span>
                <span className="w-l" aria-hidden="true">
                  SIGN
                </span>
                <span className="w-r" aria-hidden="true">
                  AL
                </span>
              </h1>
              <div className="ruler" aria-hidden="true" />
            </div>
          </div>
          <div className="col-mid">
            <div className="phone-slot">
              <Viewfinder analysis={analysis} selected={selected} live={live} onEnter={onEnter} />
            </div>
          </div>
          <div className="col-right">
            <GrainGlyph />
            <p className="cursor-copy">
              EVERY CLAIM LINKS TO A PASSAGE.
              <br />
              WHAT WE KEEP OUT IS LISTED, WITH THE REASON.
              <br />
              THE AI ARGUES. PLAIN CODE SETS THE NUMBERS.
              <br />
              <br />
              PAPER MONEY ONLY.
              <i className="block" aria-hidden="true" />
            </p>
          </div>
        </div>
        <div className="strip" role="marquee" aria-label="Live pipeline events">
          <b key={health?.docs ?? 0} className="pulse">
            001
          </b>
          <span className="strip-label">LIVE PIPELINE</span>
          <div className="strip-run" aria-hidden="true">
            <div className="strip-track">
              {[0, 1].map((k) => (
                <span key={k}>
                  {items.map((t, i) => (
                    <em key={i}>{t}</em>
                  ))}
                </span>
              ))}
            </div>
          </div>
          <span className="sr-only">{items.join('. ')}</span>
        </div>
        <div className="row2">
          <span>CHECK THE SOURCE.</span>
          <span />
          <button className="cue" onClick={() => document.querySelector('.statement')?.scrollIntoView({ behavior: 'smooth' })}>
            SCROLL TO EXPLORE ↓
          </button>
        </div>
        <div className="statement reveal" ref={stRef}>
          <h2>
            <span style={{ ['--i' as string]: 0 }}>CITE EVERYTHING.</span>
            <span style={{ ['--i' as string]: 1 }}>TRUST NOTHING UNVERIFIED.</span>
            <span style={{ ['--i' as string]: 2 }}>FORECAST HONESTLY.</span>
          </h2>
        </div>
      </div>
    </section>
  )
}
