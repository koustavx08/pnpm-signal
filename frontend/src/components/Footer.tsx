import { useEffect, useRef, useState, type MouseEvent } from 'react'
import { Roundel } from './Roundel'

const REPO = 'https://github.com/ruyamB/pnpm-signal'

/* The edge into the footer: noise on the left settles into one clear signal. Deterministic, so it never changes between renders. */
const NOISE = Array.from(
  { length: 48 },
  (_, i) => `${i * 12.5},${(70 + ((Math.sin(i * 12.9898) * 43758.5453) % 1) * 46 * (1 - i / 52)).toFixed(1)}`,
)
const TRACE = [...NOISE, '600,70', '780,70', '815,38', '860,108', '900,8', '935,70', '1200,70'].join(' L')

type Go = (path: string) => (e?: MouseEvent) => void

export default function Footer({ go }: { go: Go }) {
  const ref = useRef<HTMLElement>(null)
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) setSeen(true)
        else if (entry.boundingClientRect.top > 0) setSeen(false) // below the screen again: replay next time
      },
      { threshold: 0.15 },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [])

  return (
    <footer ref={ref} className={seen ? 'bigfoot seen' : 'bigfoot'}>
      <svg className="bigfoot-edge" viewBox="0 0 1200 120" preserveAspectRatio="none" aria-hidden="true">
        <path className="fill" d={`M${TRACE} L1200,121 L0,121 Z`} />
        <path className="trace" d={`M${TRACE}`} pathLength="1" />
      </svg>
      <div className="bigfoot-top">
        <p className="bigfoot-line">A research desk that shows its sources and ignores the noise.</p>
        <nav aria-label="Product">
          <p>Product</p>
          <a href="/" onClick={go('/')}>
            Overview
          </a>
          <a href="/app" onClick={go('/app')}>
            Open the desk
          </a>
          <a href="/docs" onClick={go('/docs')}>
            Docs
          </a>
        </nav>
        <nav aria-label="Check our work">
          <p>Check our work</p>
          <a href="/api/forecast/scorecard">Forecast scorecard</a>
          <a href="/api/ledger/verify">Verify the ledger</a>
          <a href="/api/ledger/export">Download the ledger</a>
        </nav>
        <nav aria-label="Code">
          <p>Code</p>
          <a href={REPO}>GitHub</a>
          <a href={`${REPO}#readme`}>Read me</a>
          <a href={`${REPO}/blob/main/SECURITY.md`}>Security</a>
        </nav>
      </div>

      <div className="bigfoot-mark" aria-hidden="true">
        <Roundel size={200} />
        <svg viewBox="0 0 600 100">
          <text x="0" y="88" textLength="600" lengthAdjust="spacingAndGlyphs">
            SIGNAL
          </text>
        </svg>
      </div>

      <p className="bigfoot-legal">
        <span>Paper trading only. Education, not investment advice.</span>
        <span>Forecasts are probabilities, never promises.</span>
      </p>
    </footer>
  )
}
