import { useScramble } from '../motion'
import { Roundel } from './Roundel'

const TEXT = 'CHECK THE SOURCE.\nSIGN THE BET.'

export default function Cta({ onEnter }: { onEnter: () => void }) {
  const [ref, out] = useScramble<HTMLHeadingElement>(TEXT)
  return (
    <section className="cta-end" aria-label="Open the desk">
      <p className="cta-label">SIGNAL / PAPER MONEY ONLY</p>
      <div className="cta-row">
        <h2 ref={ref}>
          <span className="sr-only">{TEXT.replace('\n', ' ')}</span>
          <span aria-hidden="true">{out}</span>
        </h2>
        <div className="cta-side">
          <p>
            SIGNED WITH YOUR KEY. NO REAL TRADES.
            <br />
            EDUCATION, NOT ADVICE.
          </p>
          <button className="pill" onClick={onEnter}>
            OPEN THE DESK{' '}
            <svg width="12" height="11" viewBox="0 0 12 11" aria-hidden="true">
              <path d="M0 5.5h10M6 1l5 4.5L6 10" fill="none" stroke="currentColor" strokeWidth="2" />
            </svg>
          </button>
        </div>
      </div>
      <p className="cta-cap">
        <Roundel size={16} /> A RESEARCH DESK THAT SHOWS ITS SOURCES AND IGNORES THE NOISE.
      </p>
    </section>
  )
}
