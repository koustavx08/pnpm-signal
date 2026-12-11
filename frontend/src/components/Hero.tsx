import { useReveal } from '../motion'
import { tickerLines } from '../tickerLines'
import type { Analysis, Health } from '../types'
import { GrainGlyph } from './GrainGlyph'
import { Roundel } from './Roundel'
import { Viewfinder } from './Viewfinder'

type Props = { analysis: Analysis | null; health: Health | null; selected: string; onEnter: () => void }

export default function Hero({ analysis, health, selected, onEnter }: Props) {
  const live = !!health && health.data_source !== 'synthetic-demo'
  const items = tickerLines(analysis)
  const stRef = useReveal<HTMLDivElement>(0.35)
  return (
    <section className="hero" aria-label="Signal introduction">
      <div className="hero-bar">
        <span className="brand">
          <Roundel /> <strong>SIGNAL</strong>
        </span>
        <span className="hero-desc">Post-quantum signed paper trading</span>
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
              <p className="cap lead">
                EVERY BET SIGNED.
                <br />
                POST-QUANTUM.
              </p>
              <p className="cap-sub">On a research desk for Indian stocks that shows its sources.</p>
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
              YOUR KEY SIGNS YOUR BET. PAPER MONEY ONLY.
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
            <span style={{ ['--i' as string]: 0 }}>SIGN EVERY BET.</span>
            <span style={{ ['--i' as string]: 1 }}>CITE EVERY CLAIM.</span>
            <span style={{ ['--i' as string]: 2 }}>FORECAST HONESTLY.</span>
          </h2>
        </div>
      </div>
    </section>
  )
}
