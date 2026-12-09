import { useEffect, useState } from 'react'

type Fold = { brier: number; brier_const: number }
type Rel = { bin: string; n: number; predicted: number; actual: number }
type Model = { auc_mean: number; auc_std: number; folds_beating_coin_flip: string; verdict: string; folds?: Fold[]; reliability?: Rel[] }
const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / Math.max(1, xs.length)
type Card = {
  backtest: { target?: string; stocks?: number; rows?: number; models?: Record<string, Model>; conclusion?: string }
  live_forecasts_logged: number
}

const NAMES: Record<string, string> = { logistic: 'Logistic regression', gradient_boosting: 'Gradient boosting' }

export default function Scorecard() {
  const [c, setC] = useState<Card | null>(null)
  useEffect(() => {
    fetch('/api/forecast/scorecard')
      .then((r) => r.json())
      .then(setC)
      .catch(() => setC(null))
  }, [])
  const models = c?.backtest.models
  if (!c || !models) return null
  return (
    <section>
      <h3>How good are these forecasts?</h3>
      <p>
        We tested two models on {c.backtest.stocks} stocks over about 10 years, one fold at a time and never peeking ahead. Target:{' '}
        {c.backtest.target}.
      </p>
      <table className="grid">
        <thead>
          <tr>
            <th>Model</th>
            <th>Accuracy score (0.50 = coin flip)</th>
            <th>Beat a coin flip in</th>
            <th>Error score (lower is better; always saying 50% scores 0.250)</th>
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
              <td>{m.folds ? mean(m.folds.map((f) => f.brier)).toFixed(4) : 'n/a'}</td>
              <td>{m.verdict}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {models.logistic?.reliability && (
        <>
          <h4>When the model said X%, what really happened? (logistic regression)</h4>
          <table className="grid">
            <thead>
              <tr>
                <th>Said</th>
                <th>Actually beat the median</th>
                <th>Cases</th>
              </tr>
            </thead>
            <tbody>
              {models.logistic.reliability.map((r) => (
                <tr key={r.bin}>
                  <td>{(r.predicted * 100).toFixed(0)}%</td>
                  <td>{(r.actual * 100).toFixed(0)}%</td>
                  <td>{r.n}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">Predictions barely track outcomes, so the desk does not use these models. It abstains and says so.</p>
        </>
      )}
      <p className="muted small">
        {c.backtest.conclusion} {c.live_forecasts_logged} live forecasts are logged so they can be scored once the 4 weeks have passed.
      </p>
    </section>
  )
}
