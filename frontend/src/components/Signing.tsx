import { useEffect, useState } from 'react'
import { BET_CONTEXT, SIZES, hex, keypair, sign, verify } from '../pqc'

const STEPS = [
  ['Your browser makes a key', 'An ML-DSA-65 key pair. A passphrase locks the private half, and it never leaves your device.'],
  ['You read the bet and sign it', 'Typing your passphrase is your consent. The signature covers the exact text you were shown.'],
  ['The server checks it', 'Signature first. Then age, replay, price and your limits. Any failure and the bet is refused.'],
  ['You get a signed receipt', 'The server signs what it accepted, and your browser verifies that signature too.'],
]

const message = (amount: string) => `{"side":"buy","ticker":"TCS.NS","amount_inr":${amount || 0}}`

type Signed = { publicKey: Uint8Array; signature: Uint8Array; ms: number }

/** A real signature made in this page with a throwaway key. Change the amount and it stops verifying. */
function TryIt() {
  const [amount, setAmount] = useState('50000')
  const [signed, setSigned] = useState<Signed | null>(null)
  const [checked, setChecked] = useState<{ for: string; ok: boolean } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const text = message(amount)
  const valid = checked?.for === text ? checked.ok : null

  useEffect(() => {
    if (!signed) return
    let current = true
    void verify(signed.publicKey, text, signed.signature, BET_CONTEXT).then((ok) => current && setChecked({ for: text, ok }))
    return () => {
      current = false
    }
  }, [signed, text])

  const run = async () => {
    setBusy(true)
    setError('')
    try {
      const keys = await keypair()
      const start = performance.now()
      const signature = await sign(keys.secretKey, text, BET_CONTEXT)
      const ms = performance.now() - start
      keys.secretKey.fill(0)
      setChecked(null)
      setSigned({ publicKey: keys.publicKey, signature, ms })
    } catch {
      setError('Signing could not start in this browser.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="tryit">
      <h3>Try it here</h3>
      <label>
        Amount in rupees
        <input inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value.replace(/\D/g, '').slice(0, 7))} />
      </label>
      <p className="tryit-label">The bet as text</p>
      <code>{text}</code>
      <button type="button" className="primary" onClick={() => void run()} disabled={busy}>
        {signed ? 'Sign this version' : 'Sign this bet'}
      </button>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div aria-live="polite">
        {signed && (
          <>
            <p className="tryit-label">
              Signature, {SIZES.signature.toLocaleString('en-IN')} bytes, made in {signed.ms.toFixed(0)} ms
            </p>
            <code className="tryit-sig">{hex(signed.signature.slice(0, 96))}…</code>
          </>
        )}
        {valid !== null && (
          <p className={valid ? 'verdict ok' : 'verdict bad'}>
            {valid ? 'Verified. This is what was signed.' : 'Rejected. The text changed after signing.'}
          </p>
        )}
      </div>
      <p className="muted small">Uses a throwaway key. Nothing is sent or placed.</p>
    </div>
  )
}

export default function Signing({ onDocs }: { onDocs: (e: React.MouseEvent) => void }) {
  return (
    <section className="signing" id="signing" aria-labelledby="signing-title">
      <h2 id="signing-title">How a bet gets signed</h2>
      <p className="signing-lead">
        Signatures from today&rsquo;s common schemes could be forged by a large enough quantum computer. Signal uses CRYSTALS-Dilithium,
        standardised by NIST as ML-DSA, compiled from its authors&rsquo; reference code.
      </p>
      <div className="signing-body">
        <ol>
          {STEPS.map(([title, body]) => (
            <li key={title}>
              <h3>{title}</h3>
              <p>{body}</p>
            </li>
          ))}
        </ol>
        <TryIt />
      </div>
      <p className="signing-foot">
        Practice money only. Not independently audited, and the connection itself is ordinary TLS.{' '}
        <a href="/docs#signing" onClick={onDocs}>
          Read the full design
        </a>
      </p>
    </section>
  )
}
