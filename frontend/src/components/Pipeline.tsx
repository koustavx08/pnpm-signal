const STEPS = [
  ['SCAN', 'Strips hidden text, bidi tricks and instruction-like sentences from every item.', 'CODE · RUST'],
  ['LEDGER', 'Hashes each document into a chain and a Merkle tree anyone can re-check.', 'CODE'],
  ['EXTRACT', 'A tool-less model returns entity, event and quote. Code confirms the quote exists.', 'MODEL + CODE'],
  ['TRUST', 'A serious claim needs a filing or two independent sources. The rest is kept out, with the reason.', 'CODE'],
  ['DEBATE', 'Bull, bear and risk argue two rounds from accepted facts only. They pick fact IDs, never quotes.', 'MODEL'],
  ['JUDGE', 'Re-verifies every citation, drops failures, nudges the 50% baseline by a capped amount.', 'CODE'],
  ['PORTFOLIO', 'Position, sector, cash and stress limits. Monte Carlo loss and drawdown. No model involved.', 'CODE · RUST'],
]

import { useReveal } from '../motion'

/** Two dithered halves that part like curtains as they scroll into view (CSS scroll-driven; static where unsupported). */
export function Curtain() {
  return (
    <div className="curtain" aria-hidden="true">
      <span className="half l" />
      <span className="half r" />
    </div>
  )
}

export default function Pipeline() {
  const ref = useReveal<HTMLOListElement>(0.15)
  return (
    <section className="pipeline" aria-label="How Signal decides">
      <h2 className="pipe-title">WHERE THE AI STOPS AND CODE DECIDES</h2>
      <ol className="pipe-grid reveal" ref={ref}>
        {STEPS.map(([name, text, who], i) => (
          <li key={name} style={{ ['--i' as string]: i }}>
            <span className="pipe-n">{String(i + 1).padStart(3, '0')}</span>
            <h3>{name}</h3>
            <p>{text}</p>
            <span className={`pipe-who ${who.startsWith('MODEL') ? 'model' : ''}`}>{who}</span>
          </li>
        ))}
        <li className="pipe-cta" style={{ ['--i' as string]: 7 }}>
          <p>
            AI PROPOSES.
            <br />
            PLAIN CODE
            <br />
            DISPOSES.
          </p>
        </li>
      </ol>
    </section>
  )
}
