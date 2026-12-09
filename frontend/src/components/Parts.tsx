import { useReveal } from '../motion'
import type { Analysis, Health } from '../types'

type Props = { analysis: Analysis | null; health: Health | null; selected: string }

export default function Parts({ analysis, health, selected }: Props) {
  const ref = useReveal<HTMLDivElement>(0.12)
  const th = analysis?.theses[selected]
  const held = analysis?.held.length
  const attacks = analysis?.security_log.length
  return (
    <section className="parts" aria-label="Three working parts">
      <h2 className="sr-only">Three working parts</h2>
      <div className="parts-head">
        <span>THE DESK / THREE WORKING PARTS</span>
        <span>HOW A FORECAST IS BUILT</span>
      </div>
      <div className="parts-grid reveal" ref={ref}>
        <article className="part" style={{ ['--i' as string]: 0 }}>
          <header>
            <span>001 / EVIDENCE</span>
            <i aria-hidden="true">+</i>
          </header>
          <div className="part-fig fig-trust" aria-hidden="true">
            <p>TRUST FILTER / SOURCE TIERS</p>
            <ul>
              <li>
                <b>FILING OR REGULATOR</b>
                <span>ACCEPTED</span>
              </li>
              <li>
                <b>2 INDEPENDENT OUTLETS</b>
                <span>ACCEPTED</span>
              </li>
              <li className="off">
                <b>ONE SOCIAL POST</b>
                <span>KEPT OUT</span>
              </li>
              <li className="off">
                <b>INSTRUCTION-LIKE TEXT</b>
                <span>REMOVED</span>
              </li>
            </ul>
          </div>
          <h3>
            EVERY CLAIM
            <br />
            CITES A PASSAGE.
          </h3>
          <p>Hidden text is stripped, every document is hashed into a chain, and a quote that is not in its source never counts.</p>
          <footer>
            {health ? `${health.docs} DOCS HASHED` : '--'} · {held ?? '--'} KEPT OUT · {attacks ?? '--'} ATTACKS CAUGHT
          </footer>
        </article>

        <article className="part hot" style={{ ['--i' as string]: 1 }}>
          <header>
            <span>002 / DEBATE</span>
            <i aria-hidden="true">+</i>
          </header>
          <div className="part-fig fig-debate" aria-hidden="true">
            <b className="vert">002</b>
            <ul>
              <li>BULL_CASE</li>
              <li>BEAR_CASE</li>
              <li>RISK_CASE</li>
              <li>JUDGE_IS_CODE</li>
            </ul>
          </div>
          <h3>
            BULL, BEAR, RISK.
            <br />
            CODE IS THE JUDGE.
          </h3>
          <p>
            Agents argue from accepted facts only. They pick fact IDs, never quotes. Plain code re-verifies every citation and sets the
            number.
          </p>
          <footer>
            {th
              ? `${th.engine === 'ai' ? 'AI AGENTS' : 'RULE AGENTS'} · ${th.rounds ?? 1} ROUND${(th.rounds ?? 1) === 1 ? '' : 'S'}`
              : 'RUNNING THE DESK'}
          </footer>
        </article>

        <article className="part" style={{ ['--i' as string]: 2 }}>
          <header>
            <span>003 / FORECAST</span>
            <i aria-hidden="true">+</i>
          </header>
          <div className="part-fig fig-forecast" aria-hidden="true">
            <p>CAPPED BY CODE / ±10 POINTS</p>
            <div className="dots" />
            <code>p = base + clamp(evidence)</code>
          </div>
          <h3>
            FORECAST HONESTLY,
            <br />
            OR ABSTAIN.
          </h3>
          <p>
            Without a verified fact the estimate stays near its base rate. A model only switches on when it beats a constant 50% forecast
            out of sample.
          </p>
          <footer>10% STOCK · 25% SECTOR · 10% CASH</footer>
        </article>
      </div>
    </section>
  )
}
