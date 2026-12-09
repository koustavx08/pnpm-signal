import Scorecard from './Scorecard'
import { useState } from 'react'
import { WATCHLIST, pct, signed } from '../api'
import { explainSimply, type Lang } from '../explain'
import type { Analysis, Argument, Claim, Thesis } from '../types'

type Props = {
  analysis: Analysis
  selected: string
  onSelect: (t: string) => void
  cited: Claim | null
  onCite: (c: Claim) => void
}

const DIRECTION: Record<string, string> = {
  outperform: 'Leans to beat the index',
  underperform: 'Leans to lag the index',
  neutral: 'No clear lean',
}

export default function Research({ analysis, selected, onSelect, cited, onCite }: Props) {
  const rows = Object.values(analysis.theses).sort((a, b) => b.probability - a.probability)
  const th = analysis.theses[selected]
  const change = analysis.changes.find((c) => c.ticker === selected)

  return (
    <div>
      <ul className="rows" aria-label="Stocks">
        {rows.map((t) => {
          const ch = analysis.changes.find((c) => c.ticker === t.ticker)
          return (
            <li key={t.ticker}>
              <button
                className={t.ticker === selected ? 'row on' : 'row'}
                onClick={() => onSelect(t.ticker)}
                aria-pressed={t.ticker === selected}
              >
                <span className="who">
                  <strong>{WATCHLIST[t.ticker] ?? t.ticker}</strong>
                  <small>{t.ticker}</small>
                </span>
                <Range t={t} />
                <span className="prob">{pct(t.probability)}</span>
                <span className={ch && ch.before !== null ? (ch.delta < 0 ? 'delta down' : 'delta up') : 'delta'}>
                  {ch && ch.before !== null ? signed(ch.delta) : ''}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
      {th && <Detail th={th} change={change?.why ?? []} cited={cited} onCite={onCite} />}
    </div>
  )
}

/** Where the 4-week probability and its uncertainty sit on a 30 to 70 percent scale. */
function Range({ t }: { t: Thesis }) {
  const sc = (x: number) => Math.max(0, Math.min(100, ((x - 0.3) / 0.4) * 100))
  return (
    <span className="range" role="img" aria-label={`${pct(t.probability)}, range ${pct(t.interval[0])} to ${pct(t.interval[1])}`}>
      <i className="mid" />
      <i className="band" style={{ left: `${sc(t.interval[0])}%`, width: `${sc(t.interval[1]) - sc(t.interval[0])}%` }} />
      <i className="dot" style={{ left: `${sc(t.probability)}%` }} />
    </span>
  )
}

function Detail({ th, change, cited, onCite }: { th: Thesis; change: string[]; cited: Claim | null; onCite: (c: Claim) => void }) {
  const [lang, setLang] = useState<Lang>('en')
  const head = th.thesis.split('\n')[0]
  const bull = th.accepted_arguments.filter((a) => a.stance === 'bull')
  const bear = th.accepted_arguments.filter((a) => a.stance === 'bear')
  const risk = th.accepted_arguments.filter((a) => a.stance === 'risk')
  const explain = explainSimply(th, lang)

  function listen() {
    if (!('speechSynthesis' in window)) return
    window.speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(explain.join(' '))
    u.lang = lang === 'hi' ? 'hi-IN' : 'en-IN'
    window.speechSynthesis.speak(u)
  }

  return (
    <article className="detail" aria-label={`Research on ${th.ticker}`}>
      <header>
        <h2>{WATCHLIST[th.ticker] ?? th.ticker}</h2>
        <p className="lede">{head}</p>
        <p className="meta">
          {DIRECTION[th.direction]}. How we got {pct(th.probability, 1)}: 50% coin-flip baseline, {signed(th.prior - 0.5)} from price
          momentum, {signed(th.adjustment)} from verified evidence (capped, set by code, not by the AI).{' '}
          {th.engine === 'ai'
            ? 'Debated by the AI agents.'
            : 'Debated by free rule-based agents (open a stock with evidence to run the AI debate).'}{' '}
          Staying near 50% is deliberate: our backtests found no reliable edge. Citation check:{' '}
          <strong className={th.citation_accuracy === 1 ? 'ok' : 'held-text'}>
            {th.verified.filter((v) => v.ok).length} of {th.verified.length} claims verified
          </strong>
          .
        </p>
      </header>

      {change.length > 0 && (
        <section className="changed">
          <h3>What moved this</h3>
          <ul className="plain">
            {change.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h3>The debate</h3>
        <h4 className="round">Round 1: opening statements</h4>
        <Side title="For" args={bull.filter((a) => (a.round ?? 1) === 1)} cited={cited} onCite={onCite} />
        <Side title="Against" args={bear.filter((a) => (a.round ?? 1) === 1)} cited={cited} onCite={onCite} />
        <Side title="Risks" args={risk.filter((a) => (a.round ?? 1) === 1)} cited={cited} onCite={onCite} />
        {th.accepted_arguments.some((a) => a.round === 2) && (
          <>
            <h4 className="round">Round 2: replies and concessions</h4>
            <Side title="For" args={bull.filter((a) => a.round === 2)} cited={cited} onCite={onCite} />
            <Side title="Against" args={bear.filter((a) => a.round === 2)} cited={cited} onCite={onCite} />
            <Side title="Risks" args={risk.filter((a) => a.round === 2)} cited={cited} onCite={onCite} />
          </>
        )}
        {th.reasoning && (
          <p className="verdict-note">
            <strong>The judge:</strong> {th.reasoning}
          </p>
        )}
        {!th.accepted_arguments.length && (
          <p className="muted">No verified evidence yet. Add an item to the feed to give the agents something to argue about.</p>
        )}
      </section>

      {th.dropped_arguments.length > 0 && (
        <section>
          <h3>Removed for failing the citation check</h3>
          <ul className="plain">
            {th.dropped_arguments.map((d, i) => (
              <li key={i} className="held-text">
                {d.text} <small>({d.reasons.join(', ').replace(/_/g, ' ')})</small>
              </li>
            ))}
          </ul>
        </section>
      )}

      <Scorecard />

      <section className="simple">
        <div className="simple-head">
          <h3>In plain words</h3>
          <div className="seg" role="group" aria-label="Language">
            <button className={lang === 'en' ? 'on' : ''} onClick={() => setLang('en')}>
              English
            </button>
            <button className={lang === 'hi' ? 'on' : ''} onClick={() => setLang('hi')} lang="hi">
              हिन्दी
            </button>
          </div>
          <button className="link" onClick={listen}>
            Listen
          </button>
        </div>
        {explain.map((l, i) => (
          <p key={i} lang={lang === 'hi' ? 'hi' : 'en'}>
            {l}
          </p>
        ))}
      </section>
    </article>
  )
}

function Side({ title, args, cited, onCite }: { title: string; args: Argument[]; cited: Claim | null; onCite: (c: Claim) => void }) {
  if (!args.length) return null
  return (
    <div className="side">
      <h4>{title}</h4>
      <ul className="plain">
        {args.map((a, i) => (
          <li key={i}>
            <span className="argtext">{a.text}</span>
            {a.metrics.map((m) => (
              <span key={m.name} className="chip metric" title={`Source: ${m.source}`}>
                {m.name.replace(/_/g, ' ')} {m.value.toFixed(3)}
              </span>
            ))}
            {a.claims.map((c, k) => (
              <button
                key={k}
                className={cited && cited.doc_id === c.doc_id && cited.quote === c.quote ? 'chip cite on' : 'chip cite'}
                onClick={() => onCite(c)}
                aria-label={`Open source ${c.doc_id}`}
              >
                {c.doc_id}
              </button>
            ))}
          </li>
        ))}
      </ul>
    </div>
  )
}
