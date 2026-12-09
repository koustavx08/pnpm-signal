import Scorecard from './Scorecard'
import ForecastChart from './ForecastChart'
import PriceChart from './PriceChart'
import Fold from './Fold'
import { useState } from 'react'
import { explainSimply, type Lang } from '../explain'
import type { Analysis, Argument, Claim, Thesis } from '../types'

type Props = {
  analysis: Analysis | null
  selected: string
  cited: Claim | null
  onCite: (c: Claim) => void
}

export default function Research({ analysis, selected, cited, onCite }: Props) {
  const th = analysis?.theses[selected]
  const change = analysis?.changes.find((c) => c.ticker === selected)

  return (
    <div>
      {th && (
        <Fold title="Forecast">
          <ForecastChart th={th} />
        </Fold>
      )}
      <Fold title="Price">
        <PriceChart ticker={selected} />
      </Fold>
      {th && (
        <Fold title="Evidence and debate">
          <Detail th={th} change={change?.why ?? []} cited={cited} onCite={onCite} />
        </Fold>
      )}
    </div>
  )
}

function Detail({ th, change, cited, onCite }: { th: Thesis; change: string[]; cited: Claim | null; onCite: (c: Claim) => void }) {
  const [lang, setLang] = useState<Lang>('en')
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
      <p className="meta">
        <strong className={th.citation_accuracy === 1 ? 'ok' : 'held-text'}>
          {th.verified.length
            ? `${th.verified.filter((v) => v.ok).length} of ${th.verified.length} claims passed the source check.`
            : 'No news claims to check yet.'}
        </strong>{' '}
        {th.engine === 'ai' ? 'AI agents argued this case.' : 'Rule-based agents argued this case.'} Code, not the AI, sets how far news can
        move the forecast.
      </p>

      {change.length > 0 && (
        <section className="changed">
          <h3>What changed since the last run</h3>
          <ul className="plain">
            {change.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h4 className="round">Opening arguments</h4>
        <Side title="For" args={bull.filter((a) => (a.round ?? 1) === 1)} cited={cited} onCite={onCite} />
        <Side title="Against" args={bear.filter((a) => (a.round ?? 1) === 1)} cited={cited} onCite={onCite} />
        <Side title="Risks" args={risk.filter((a) => (a.round ?? 1) === 1)} cited={cited} onCite={onCite} />
        {th.accepted_arguments.some((a) => a.round === 2) && (
          <>
            <h4 className="round">Replies</h4>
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
          <p className="muted">No checked news for this stock yet. Add a news item or try a scenario to see the agents respond.</p>
        )}
      </section>

      {th.dropped_arguments.length > 0 && (
        <section>
          <h3>Claims we removed: the source did not back them</h3>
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
