import { useCallback, useEffect, useRef, useState } from 'react'
import { WATCHLIST, api } from './api'
import Alerts from './components/Alerts'
import Evidence from './components/Evidence'
import Feed from './components/Feed'
import Hero, { Roundel } from './components/Hero'
import Pipeline, { Curtain } from './components/Pipeline'
import Walk from './components/Walk'
import Parts from './components/Parts'
import Cta from './components/Cta'
import LedgerView from './components/LedgerView'
import Portfolio from './components/Portfolio'
import Research from './components/Research'
import Trust from './components/Trust'
import type { Analysis, Claim, Health, IngestResult } from './types'

type Tab = 'research' | 'portfolio' | 'kept' | 'ledger' | 'watch'

const isApp = () => window.location.pathname.replace(/\/+$/, '') === '/app'

export default function App() {
  const [onApp, setOnApp] = useState(isApp)
  useEffect(() => {
    const on = () => setOnApp(isApp())
    window.addEventListener('popstate', on)
    return () => window.removeEventListener('popstate', on)
  }, [])
  const go = (path: '/' | '/app') => (e?: React.MouseEvent) => {
    e?.preventDefault()
    window.history.pushState(null, '', path)
    setOnApp(path === '/app')
    window.scrollTo(0, 0)
  }

  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [tab, setTab] = useState<Tab>('research')
  const [selected, setSelected] = useState('HDFCBANK.NS')
  const [cited, setCited] = useState<Claim | null>(null)
  const [last, setLast] = useState<IngestResult | null>(null)
  const [version, setVersion] = useState(0)
  const selectedRef = useRef('HDFCBANK.NS') // the open stock gets the AI debate (the LLM allows ~14 calls a minute); the rest use free rule-based agents

  const run = useCallback(async () => {
    setBusy(true)
    setError('')
    try {
      setAnalysis(await api.analyze(Object.keys(WATCHLIST), [selectedRef.current]))
      setVersion((v) => v + 1)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }, [])

  useEffect(() => {
    api
      .health()
      .then(setHealth)
      .catch((e: Error) => setError(`Cannot reach the API: ${e.message}`))
    // fetch-on-mount: run() flips busy/error before awaiting, which is the intended loading state
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void run()
  }, [run])

  const ingested = (r: IngestResult) => {
    setLast(r)
    void run()
  }

  const enter = go('/app')
  const synthetic = health?.data_source === 'synthetic-demo'
  const heldCount = analysis?.held.length ?? 0

  return (
    <div className="app">
      <a
        className="skip"
        href="#main"
        onClick={(e) => {
          e.preventDefault()
          const m = document.getElementById('main')
          m?.focus()
          m?.scrollIntoView()
        }}
      >
        Skip to content
      </a>
      {!onApp && (
        <main id="main" tabIndex={-1}>
          <Hero analysis={analysis} health={health} selected={selected} onEnter={enter} />
          <Curtain />
          <Parts analysis={analysis} health={health} selected={selected} />
          <Walk analysis={analysis} selected={selected} onEnter={enter} />
          <Pipeline />
          <Cta onEnter={enter} />
        </main>
      )}
      {onApp && (
        <section id="desk" className="desk" aria-label="The research desk">
          <nav className="appbar" aria-label="Site">
            <a href="/" onClick={go('/')} className="brand-link">
              <Roundel size={28} />
              <b>SIGNAL</b>
            </a>
            <a href="/" onClick={go('/')}>
              ← OVERVIEW
            </a>
          </nav>
          <header className="top">
            <h1>THE DESK</h1>
            <p className="tag">Open a stock, add a feed item, and check any claim against its source.</p>
            <div className="status" aria-live="polite">
              {health && (
                <span className={synthetic ? 'chip held' : 'chip ok'}>
                  {synthetic ? 'Demo data, not real prices' : `Live prices via ${health.data_source}`}
                </span>
              )}
              {health?.llm && (
                <span
                  className={health.llm.startsWith('offline') || (health.llm_fallbacks ?? 0) > 0 ? 'chip held' : 'chip ok'}
                  title={health.llm}
                >
                  {health.llm.startsWith('offline')
                    ? 'AI: offline rules'
                    : `AI: ${(health.llm_last_model ?? health.llm).split('/').pop()}${(health.llm_fallbacks ?? 0) > 0 ? ` (${health.llm_fallbacks} fallbacks)` : ''}`}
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

          <main className="layout" id="main" tabIndex={-1}>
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
                  <button
                    key={k}
                    className={tab === k ? 'tab on' : 'tab'}
                    onClick={() => setTab(k)}
                    aria-current={tab === k ? 'page' : undefined}
                  >
                    {label}
                  </button>
                ))}
              </nav>
              <div className={busy ? 'busybar on' : 'busybar'} aria-hidden="true" />
              {error && (
                <p className="error" role="alert">
                  {error}
                </p>
              )}
              {busy && !analysis && (
                <p className="muted">Fetching prices and running the research desk. The first run can take up to a minute.</p>
              )}
              {busy && analysis && (
                <p className="muted" aria-live="polite">
                  Re-running the analysis…
                </p>
              )}

              <div key={tab} className="pane">
                {tab === 'research' && analysis && (
                  <Research
                    analysis={analysis}
                    selected={selected}
                    onSelect={(t) => {
                      setSelected(t)
                      selectedRef.current = t
                      setCited(null)
                      void run()
                    }}
                    cited={cited}
                    onCite={setCited}
                  />
                )}
                {tab === 'portfolio' && analysis && <Portfolio p={analysis.portfolio} />}
                {tab === 'kept' && analysis && <Trust a={analysis} />}
                {tab === 'ledger' && <LedgerView version={version} />}
                {tab === 'watch' && <Alerts watching={!!health?.watching} />}
              </div>
            </section>

            <Evidence cited={cited} thesis={analysis?.theses[selected]} />
          </main>
        </section>
      )}
      <footer className="foot">
        <span>SIGNAL · PAPER TRADING ONLY · EDUCATION, NOT INVESTMENT ADVICE</span>
        <span>FORECASTS ARE PROBABILITIES, NEVER PROMISES</span>
      </footer>
    </div>
  )
}
