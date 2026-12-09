import { useEffect, useRef, useState } from 'react'
import { TIERS, api } from '../api'
import type { Claim, Doc, Thesis, VerifiedClaim } from '../types'

type Props = { cited: Claim | null; thesis: Thesis | undefined }

export default function Evidence({ cited, thesis }: Props) {
  const [loaded, setLoaded] = useState<{ id: string; doc?: Doc; err?: string } | null>(null)
  const current = cited && loaded?.id === cited.doc_id ? loaded : null // derived: a stale result for another citation is simply ignored
  const doc = current?.doc ?? null
  const err = current?.err ?? ''
  const mark = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (!cited) return
    const id = cited.doc_id
    api
      .doc(id)
      .then((d) => setLoaded({ id, doc: d }))
      .catch((e: Error) => setLoaded({ id, err: e.message }))
  }, [cited])

  const vc: VerifiedClaim | undefined = cited
    ? thesis?.verified.find((v) => v.claim.doc_id === cited.doc_id && v.claim.quote === cited.quote)
    : undefined

  useEffect(() => {
    mark.current?.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }, [doc, vc])

  if (!cited)
    return (
      <aside className="evidence" aria-label="Source document">
        <h2>Source</h2>
        <p className="muted">Pick a citation such as doc_0001 to see the exact passage it comes from, highlighted in the original text.</p>
        {thesis && (
          <p className="muted">
            {thesis.verified.filter((v) => v.ok).length} of {thesis.verified.length} claims for this stock passed the check.
          </p>
        )}
      </aside>
    )

  return (
    <aside className="evidence" aria-label="Source document">
      <h2>Source</h2>
      <p className="claimline">
        <span className="muted">Claim</span> {cited.text}
      </p>
      {err && <p className="error">{err}</p>}
      {doc && (
        <>
          <p className="docmeta">
            {doc.doc_id} from <strong>{doc.source}</strong>, {TIERS[doc.tier] ?? 'unknown tier'}
            {doc.tainted && <span className="chip held"> attack removed</span>}
          </p>
          {vc && (
            <p className={vc.ok ? 'verdict ok' : 'verdict held-text'}>
              {vc.ok
                ? `Verified: quote found ${vc.match === 'exact' ? 'exactly' : 'with small differences'} and every number in the claim appears in it.`
                : `Not verified: ${vc.detail || vc.status.replace(/_/g, ' ')}.`}
            </p>
          )}
          <div className="doc" tabIndex={0} role="region" aria-label="Source text">
            {vc && vc.start !== null && vc.end !== null ? (
              <>
                {doc.text.slice(0, vc.start)}
                <mark ref={mark}>{doc.text.slice(vc.start, vc.end)}</mark>
                {doc.text.slice(vc.end)}
              </>
            ) : (
              doc.text
            )}
          </div>
          <p className="hash" title="Entry hash in the evidence ledger">
            Ledger entry {doc.entry_hash.slice(0, 16)}…
          </p>
        </>
      )}
    </aside>
  )
}
