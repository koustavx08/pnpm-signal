import { useCallback, useEffect, useState } from 'react'
import { TIERS, api } from '../api'
import type { Anchor, LedgerRow, Proof } from '../types'

export default function LedgerView({ version }: { version: number }) {
  const [rows, setRows] = useState<LedgerRow[]>([])
  const [ver, setVer] = useState<{ ok: boolean; message: string; anchor: Anchor } | null>(null)
  const [proofs, setProofs] = useState<Record<string, Proof>>({})
  const [err, setErr] = useState('')

  const load = useCallback(() => {
    api
      .ledger()
      .then(setRows)
      .catch((e: Error) => setErr(e.message))
    api
      .verify()
      .then(setVer)
      .catch((e: Error) => setErr(e.message))
  }, [])
  useEffect(load, [load, version])

  return (
    <div>
      <h2>Evidence ledger</h2>
      <p className="muted">
        Every document an agent can cite is stored in a hash chain. Changing a stored document breaks the chain. Each entry also has a
        Merkle proof against one root hash, which can be published outside this system.
      </p>
      {err && <p className="error">{err}</p>}
      {ver && (
        <div className="anchor">
          <p className={ver.ok ? 'ok' : 'held-text'}>{ver.ok ? 'Chain intact.' : `Chain broken: ${ver.message}`}</p>
          <p className="hash">Entries {ver.anchor.height}</p>
          <p className="hash">Merkle root {ver.anchor.merkle_root}</p>
          <p className="hash">Head {ver.anchor.head_hash}</p>
          <button onClick={load}>Verify again</button>
        </div>
      )}
      {rows.length === 0 ? (
        <p className="muted">The ledger is empty. Add something to the feed.</p>
      ) : (
        <ul className="ruled">
          {rows.map((r) => (
            <li key={r.doc_id}>
              <p>
                <strong>{r.doc_id}</strong> from {r.source}, {TIERS[r.tier]}
                {r.tainted && <span className="chip held"> attack removed</span>}
              </p>
              <p className="argtext">{r.preview}</p>
              <p className="hash">{r.entry_hash}</p>
              {proofs[r.doc_id] ? (
                <p className={proofs[r.doc_id].valid ? 'ok' : 'held-text'}>
                  Proof {proofs[r.doc_id].valid ? 'valid' : 'invalid'}: {proofs[r.doc_id].path.length} steps to the root.
                </p>
              ) : (
                <button className="link" onClick={() => api.proof(r.doc_id).then((p) => setProofs((s) => ({ ...s, [r.doc_id]: p })))}>
                  Check inclusion proof
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
