import { useCallback, useEffect, useState } from 'react'
import { WATCHLIST, api, companyName, rupees } from '../api'
import { type Draft, orderText, receiptIsValid, signOrder } from '../bets'
import { type Identity, MIN_PASSPHRASE, createKey, forgetKey, identity } from '../keystore'
import type { BetBook, SignedBet, SigningInfo } from '../types'

type Row = SignedBet & { ok: boolean }

export default function Trade({ selected }: { selected: string }) {
  const [info, setInfo] = useState<SigningInfo | null>(null)
  const [me, setMe] = useState<Identity | null>(null)
  const [book, setBook] = useState<(BetBook & { rows: Row[] }) | null>(null)
  const [ticker, setTicker] = useState(selected)
  const [side, setSide] = useState<Draft['side']>('buy')
  const [amount, setAmount] = useState('50000')
  const [passphrase, setPassphrase] = useState('')
  const [review, setReview] = useState<{ draft: Draft; payload: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState('')

  const refresh = useCallback(async (who: Identity, server: SigningInfo) => {
    const b = await api.bets(who.id)
    const rows = await Promise.all(b.bets.map(async (bet) => ({ ...bet, ok: await receiptIsValid(bet, server) })))
    setBook({ ...b, rows })
  }, [])

  useEffect(() => {
    void (async () => {
      try {
        const server = await api.signing()
        setInfo(server)
        const who = await identity()
        setMe(who)
        if (who && server.available) await refresh(who, server)
      } catch (e) {
        setError((e as Error).message)
      }
    })()
  }, [refresh])

  async function run(task: () => Promise<void>) {
    setBusy(true)
    setError('')
    setDone('')
    try {
      await task()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const create = (e: React.FormEvent) => {
    e.preventDefault()
    void run(async () => {
      const who = await createKey(passphrase)
      setPassphrase('')
      setMe(who)
      await refresh(who, info!)
    })
  }

  const prepare = (e: React.FormEvent) => {
    e.preventDefault()
    void run(async () => {
      const series = await api.prices(ticker)
      const draft: Draft = { ticker, side, amount: Number(amount), price: series.close[series.close.length - 1] }
      setReview({ draft, payload: orderText(draft, info!.server_key_id) })
    })
  }

  const confirm = (e: React.FormEvent) => {
    e.preventDefault()
    void run(async () => {
      const bet = await api.placeBet(await signOrder(review!.payload, me!.publicKey, passphrase))
      setPassphrase('')
      setReview(null)
      setDone(
        (await receiptIsValid(bet, info!))
          ? 'Bet accepted. The server’s signed receipt checks out.'
          : 'Bet accepted, but the receipt did NOT verify.',
      )
      await refresh(me!, info!)
    })
  }

  const forget = () => {
    if (!window.confirm('Delete this signing key? Your past bets stay on the server, but you can no longer add to them.')) return
    forgetKey()
    setMe(null)
    setBook(null)
    setReview(null)
  }

  return (
    <div className="trade">
      <h2>Place a paper bet</h2>
      <p className="muted">
        Practice money only. You sign every bet with your own post-quantum key ({info?.algorithm ?? 'ML-DSA-65'}), and the server checks the
        signature before accepting it.
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {done && (
        <p className="ok" role="status">
          {done}
        </p>
      )}

      {info && !info.available && <p className="held-text">Signing is unavailable on this server, so no bets can be placed.</p>}

      {info?.available && !me && (
        <form onSubmit={create} className="stack">
          <h3>Create your signing key</h3>
          <p>
            It is made in this browser and never sent to us. A passphrase locks it. If you forget the passphrase, nobody can recover the
            key.
          </p>
          <label>
            Passphrase (at least {MIN_PASSPHRASE} characters)
            <input type="password" autoComplete="new-password" value={passphrase} onChange={(e) => setPassphrase(e.target.value)} />
          </label>
          <button className="primary" disabled={busy || passphrase.length < MIN_PASSPHRASE}>
            {busy ? 'Creating…' : 'Create key'}
          </button>
        </form>
      )}

      {info?.available && me && !review && (
        <form onSubmit={prepare} className="stack">
          <label>
            Stock
            <select value={ticker} onChange={(e) => setTicker(e.target.value)}>
              {Object.entries(WATCHLIST).map(([t, name]) => (
                <option key={t} value={t}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Side
            <select value={side} onChange={(e) => setSide(e.target.value as Draft['side'])}>
              <option value="buy">Buy</option>
              <option value="sell">Sell</option>
            </select>
          </label>
          <label>
            Amount in rupees
            <input type="number" min={1000} max={1000000} step={1000} value={amount} onChange={(e) => setAmount(e.target.value)} />
          </label>
          <button className="primary" disabled={busy}>
            Review bet
          </button>
        </form>
      )}

      {review && (
        <form onSubmit={confirm} className="stack consent">
          <h3>Sign to consent</h3>
          <p>
            <strong>
              {review.draft.side === 'buy' ? 'Buy' : 'Sell'} {rupees(review.draft.amount)} of {companyName(review.draft.ticker)} at{' '}
              {rupees(review.draft.price)}
            </strong>
          </p>
          <details>
            <summary>Exactly what you are signing</summary>
            <code className="signed-text">{review.payload}</code>
          </details>
          <label>
            Passphrase
            <input type="password" autoComplete="current-password" value={passphrase} onChange={(e) => setPassphrase(e.target.value)} />
          </label>
          <button className="primary" disabled={busy || !passphrase}>
            {busy ? 'Signing…' : 'Sign and place bet'}
          </button>
          <button type="button" className="secondary" onClick={() => setReview(null)}>
            Cancel
          </button>
        </form>
      )}

      {me && book && (
        <>
          <h3>Your signed bets</h3>
          <p className="muted small">
            Key {me.id.slice(0, 16)}… · Practice cash left: {rupees(book.cash_inr)}
          </p>
          {book.rows.length === 0 && <p className="muted">No bets yet.</p>}
          <ul className="plain bet-list">
            {book.rows.map((bet) => {
              const o = JSON.parse(bet.payload) as { ticker: string; side: string; amount_inr: number; price_inr: number; nonce: string }
              return (
                <li key={o.nonce}>
                  <strong>
                    {o.side === 'buy' ? 'Bought' : 'Sold'} {rupees(o.amount_inr)} of {companyName(o.ticker)}
                  </strong>{' '}
                  at {rupees(o.price_inr)}
                  <span className={bet.ok ? 'ok' : 'held-text'}>{bet.ok ? 'Receipt signature verified' : 'Receipt does not verify'}</span>
                </li>
              )
            })}
          </ul>
          <button type="button" className="secondary" onClick={forget}>
            Delete my key from this browser
          </button>
        </>
      )}
    </div>
  )
}
