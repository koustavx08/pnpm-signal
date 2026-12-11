import { useCallback, useEffect, useRef, useState, Suspense, lazy } from 'react'
import { WATCHLIST, api } from './api'
import Alerts from './components/Alerts'
import Evidence from './components/Evidence'
import Feed from './components/Feed'
import Hero from './components/Hero'
import { Roundel } from './components/Roundel'
import Pipeline, { Curtain } from './components/Pipeline'
import Walk from './components/Walk'
import Parts from './components/Parts'
import Cta from './components/Cta'
import LedgerView from './components/LedgerView'
import Portfolio from './components/Portfolio'
import Research from './components/Research'
import Trust from './components/Trust'
import Trade from './components/Trade'
import TipCheck from './components/TipCheck'
import Signing from './components/Signing'

const Docs = lazy(() => import('./components/Docs'))
import Watchlist from './components/Watchlist'
import Sidebar from './components/Sidebar'
import Footer from './components/Footer'
import type { Analysis, Claim, Health, IngestResult } from './types'

type Tab = 'research' | 'tip' | 'bet' | 'portfolio' | 'kept' | 'ledger' | 'watch'

const currentPath = () => window.location.pathname.replace(/\/+$/, '') || '/'

const isPhone = () => window.matchMedia?.('(max-width: 760px)')?.matches === true

export default function App() {
  const [path, setPath] = useState(currentPath)
  const onApp = path === '/app'
  useEffect(() => {
    const on = () => setPath(currentPath())
    window.addEventListener('popstate', on)
    return () => window.removeEventListener('popstate', on)
  }, [])
  const go = (to: string) => (e?: React.MouseEvent) => {
    e?.preventDefault()
    window.history.pushState(null, '', to)
    setPath(currentPath())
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

  const [leftOpen, setLeftOpen] = useState(() => !isPhone())
  const [rightOpen, setRightOpen] = useState(true)
  const cite = (c: Claim) => {
    setCited(c)
    setRightOpen(true)
  }

  const select = (t: string) => {
    if (isPhone()) setLeftOpen(false)
    setSelected(t)
    selectedRef.current = t
    setCited(null)
    setTab('research')
    void run()
  }

  if (path === '/docs')
    return (
      <div className="app">
        <Suspense fallback={<p className="muted">Loading…</p>}>
          <Docs go={go} />
        </Suspense>
        <Footer go={go} />
      </div>
    )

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
          <Signing onDocs={go('/docs#signing')} />
          <Parts analysis={analysis} health={health} selected={selected} />
          <Walk analysis={analysis} selected={selected} onEnter={enter} />
          <Pipeline />
          <Cta onEnter={enter} />
        </main>
      )}
      {onApp && (
        <div id="desk" className="desk">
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
            <p className="tag">Pick a stock, read the forecast, and check every claim against its source.</p>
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
            <Sidebar side="left" label="Stocks and news" open={leftOpen} onToggle={() => setLeftOpen(!leftOpen)}>
              <Watchlist analysis={analysis} selected={selected} onSelect={select} />
              <Feed busy={busy} onIngested={ingested} onRerun={run} last={last} />
            </Sidebar>

            <section className="center" aria-label="Analysis">
              <nav className="tabs" aria-label="Views">
                {(
                  [
                    ['research', 'Research'],
                    ['tip', 'Check a tip'],
                    ['bet', 'Place a bet'],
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
              {busy && !analysis && <p className="muted">Getting prices and preparing forecasts. The first run can take about a minute.</p>}
              {busy && analysis && (
                <p className="muted" aria-live="polite">
                  Updating the forecasts…
                </p>
              )}

              <div key={tab} className="pane">
                {tab === 'research' && <Research analysis={analysis} selected={selected} cited={cited} onCite={cite} />}
                {tab === 'tip' && <TipCheck />}
                {tab === 'bet' && <Trade selected={selected} />}
                {tab === 'portfolio' && analysis && <Portfolio p={analysis.portfolio} />}
                {tab === 'kept' && analysis && <Trust a={analysis} />}
                {tab === 'ledger' && <LedgerView version={version} />}
                {tab === 'watch' && <Alerts watching={!!health?.watching} />}
              </div>
            </section>

            <Sidebar side="right" label="Source" open={rightOpen} onToggle={() => setRightOpen(!rightOpen)}>
              <Evidence cited={cited} thesis={analysis?.theses[selected]} />
            </Sidebar>
          </main>
        </div>
      )}
      <Footer go={go} />
    </div>
  )
}
