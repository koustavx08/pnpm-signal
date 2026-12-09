import { companyName, pct } from '../api'
import type { Thesis } from '../types'

const HEADLINE: Record<string, string> = {
  outperform: 'Slightly more likely to beat the Nifty',
  underperform: 'Slightly more likely to trail the Nifty',
  neutral: 'Too close to call',
}

const signedPoints = (x: number) => `${x < 0 ? '−' : '+'}${Math.abs(x * 100).toFixed(1)} points`

/** The forecast in one sentence, then how it was built, on a 30 to 70 percent scale. */
export default function ForecastChart({ th }: { th: Thesis }) {
  const name = companyName(th.ticker)
  const at = (x: number) => Math.max(0, Math.min(100, ((x - 0.3) / 0.4) * 100))
  const bar = (a: number, b: number) => ({ left: `${at(Math.min(a, b))}%`, width: `${Math.max(0.6, Math.abs(at(b) - at(a)))}%` })
  const momentum = th.prior - 0.5
  const steps = [
    { name: 'Start: a coin flip', style: bar(0.3, 0.5), tone: 'base', value: '50%' },
    { name: 'Recent price trend', style: bar(0.5, th.prior), tone: momentum < 0 ? 'neg' : 'pos', value: signedPoints(momentum) },
    {
      name: 'Checked news',
      style: bar(th.prior, th.probability),
      tone: th.adjustment < 0 ? 'neg' : 'pos',
      value: signedPoints(th.adjustment),
    },
    { name: 'Our forecast', style: bar(0.3, th.probability), tone: 'final', value: pct(th.probability) },
    {
      name: 'Uncertainty range',
      style: bar(th.interval[0], th.interval[1]),
      tone: 'band',
      value: `${pct(th.interval[0])} to ${pct(th.interval[1])}`,
    },
  ]
  return (
    <section className="forecast" aria-label="Forecast">
      <p className="call">
        <strong>{pct(th.probability)}</strong>
        <span>{HEADLINE[th.direction]}</span>
      </p>
      <p className="says">
        We estimate a {pct(th.probability)} chance that {name} does better than the Nifty 50 over the next 4 weeks. It could reasonably be
        anywhere from {pct(th.interval[0])} to {pct(th.interval[1])}.
      </p>
      <ul className="waterfall">
        {steps.map((s) => (
          <li key={s.name}>
            <span>{s.name}</span>
            <span className="track" aria-hidden="true">
              <i className={s.tone} style={s.style} />
              <b />
            </span>
            <span className="num">{s.value}</span>
          </li>
        ))}
      </ul>
      <p className="muted small">
        Our backtests found no reliable edge, so forecasts stay close to 50%. Use this to study the evidence, not to decide a trade.
      </p>
    </section>
  )
}
