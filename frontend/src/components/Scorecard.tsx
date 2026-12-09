import { useEffect, useState } from 'react'

type Model = { auc_mean: number; auc_std: number; folds_beating_coin_flip: string; verdict: string }
type Card = { backtest: { target?: string; stocks?: number; rows?: number; models?: Record<string, Model>; conclusion?: string }; live_forecasts_logged: number }

const NAMES: Record<string, string> = { logistic: 'Logistic regression', gradient_boosting: 'Gradient boosting' }

export default function Scorecard() {
  const [c, setC] = useState<Card | null>(null)
  useEffect(() => {
    fetch('/api/forecast/scorecard').then((r) => r.json()).then(setC).catch(() => setC(null))
  }, [])
  const models = c?.backtest.models
  if (!c || !models) return null
  return (
    <section>
      <h3>How good are these forecasts?</h3>
      <p>
        We tested two models on {c.backtest.stocks} stocks over about 10 years, one fold at a time and never peeking ahead. Target: {c.backtest.target}.
      </p>
      <table className="grid">
        <thead>
          <tr>
            <th>Model</th>
            <th>Accuracy score (0.50 = coin flip)</th>
            <th>Beat a coin flip in</th>
            <th>Verdict</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(models).map(([k, m]) => (
            <tr key={k}>
              <td>{NAMES[k] ?? k}</td>
              <td>
                {m.auc_mean.toFixed(3)} ± {m.auc_std.toFixed(3)}
              </td>
              <td>{m.folds_beating_coin_flip} tests</td>
              <td>{m.verdict}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">
        {c.backtest.conclusion} {c.live_forecasts_logged} live forecasts are logged so they can be scored once the 4 weeks have passed.
      </p>
    </section>
  )
}
