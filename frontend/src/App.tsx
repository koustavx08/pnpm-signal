import { useCallback, useEffect, useState } from 'react'
import { WATCHLIST, api } from './api'
import Alerts from './components/Alerts'
import Evidence from './components/Evidence'
import Feed from './components/Feed'
import LedgerView from './components/LedgerView'
import Portfolio from './components/Portfolio'
import Research from './components/Research'
import Trust from './components/Trust'
import type { Analysis, Claim, Health, IngestResult } from './types'

type Tab = 'research' | 'portfolio' | 'kept' | 'ledger' | 'watch'

export default function App() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [tab, setTab] = useState<Tab>('research')
  const [selected, setSelected] = useState('HDFCBANK.NS')
  const [cited, setCited] = useState<Claim | null>(null)
  const [last, setLast] = useState<IngestResult | null>(null)
  const [version, setVersion] = useState(0)

  const run = useCallback(async () => {
    setBusy(true)
    setError('')
    try {
      setAnalysis(await api.analyze(Object.keys(WATCHLIST)))
      setVersion((v) => v + 1)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }, [])

  useEffect(() => {
    api.health().then(setHealth).catch((e: Error) => setError(`Cannot reach the API: ${e.message}`))
    void run()
  }, [run])

  const ingested = (r: IngestResult) => {
    setLast(r)
    void run()
  }

  const synthetic = health?.data_source === 'synthetic-demo'
  const heldCount = analysis?.held.length ?? 0

  return (
    <div className="app">
      <header className="top">
        <h1>Signal</h1>
        <p className="tag">A research desk that shows its sources and ignores the noise.</p>
        <div className="status" aria-live="polite">
          {health && (
            <span className={synthetic ? 'chip held' : 'chip ok'}>
              {synthetic ? 'Demo data, not real prices' : `Live prices via ${health.data_source}`}
            </span>
          )}
          {analysis && (
            <button className="chip linkchip" onClick={() => setTab('ledger')}>
              {analysis.ledger_ok ? 'Ledger intact' : 'Ledger broken'}
            </button>
          )}
        </div>
      </header>
      <p className="banner" role="note">
        Education and research only, not investment advice. Paper trading only. Forecasts are probabilities, never promises.
      </p>

      <main className="layout">
        <Feed busy={busy} onIngested={ingested} onRerun={run} last={last} />

        <section className="center" aria-label="Analysis">
          <nav className="tabs" aria-label="Views">
            {(
              [
                ['research', 'Research'],
                ['portfolio', 'Portfolio'],
                ['kept', `Kept out${heldCount ? ` (${heldCount})` : ''}`],
                ['ledger', 'Ledger'],
                ['watch', 'Price watch'],
              ] as [Tab, string][]
            ).map(([k, label]) => (
              <button key={k} className={tab === k ? 'tab on' : 'tab'} onClick={() => setTab(k)} aria-current={tab === k ? 'page' : undefined}>
                {label}
              </button>
            ))}
          </nav>
          {error && <p className="error" role="alert">{error}</p>}
          {busy && !analysis && <p className="muted">Fetching prices and running the research desk. The first run can take up to a minute.</p>}
          {busy && analysis && <p className="muted" aria-live="polite">Re-running the analysis…</p>}

          {tab === 'research' && analysis && (
            <Research analysis={analysis} selected={selected} onSelect={(t) => { setSelected(t); setCited(null) }} cited={cited} onCite={setCited} />
          )}
          {tab === 'portfolio' && analysis && <Portfolio p={analysis.portfolio} />}
          {tab === 'kept' && analysis && <Trust a={analysis} />}
          {tab === 'ledger' && <LedgerView version={version} />}
          {tab === 'watch' && <Alerts watching={!!health?.watching} />}
        </section>

        <Evidence cited={cited} thesis={analysis?.theses[selected]} />
      </main>
    </div>
  )
}
