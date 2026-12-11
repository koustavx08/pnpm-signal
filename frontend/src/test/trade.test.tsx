import { readFileSync } from 'node:fs'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { axe } from 'vitest-axe'
import { orderText, receiptIsValid, signOrder } from '../bets'
import Trade from '../components/Trade'
import { createKey, identity, unlock } from '../keystore'
import { BET_CONTEXT, RECEIPT_CONTEXT, fromBase64, keypair, load, sha256, sign, toBase64, verify } from '../pqc'

beforeAll(async () => {
  await load(() => Promise.resolve(new Uint8Array(readFileSync('public/dilithium.wasm'))))
})
beforeEach(() => localStorage.clear())

const info = (publicKey: Uint8Array) => ({
  available: true,
  algorithm: 'ML-DSA-65',
  server_public_key: toBase64(publicKey),
  server_key_id: 'a'.repeat(64),
  capital_inr: 1_000_000,
  limits: { per_stock: 0.1, per_sector: 0.25, min_cash: 0.1 },
})

describe('keys and bets', () => {
  it('stores the secret key only encrypted, and needs the passphrase to sign', async () => {
    const me = await createKey('correct horse')
    expect((await identity())?.id).toBe(me.id)
    await expect(unlock('wrong passphrase')).rejects.toThrow('Wrong passphrase')
    const secret = await unlock('correct horse')
    expect(localStorage.getItem('signal.signing-key.v1')).not.toContain(toBase64(secret).slice(0, 60))

    const payload = orderText({ ticker: 'TCS.NS', side: 'buy', amount: 5000, price: 100 }, 'a'.repeat(64))
    const bet = await signOrder(payload, me.publicKey, 'correct horse')
    expect(await verify(fromBase64(me.publicKey), payload, fromBase64(bet.signature), BET_CONTEXT)).toBe(true)
  })

  it('refuses a receipt that is for another order or not signed by the server', async () => {
    const server = await keypair()
    const payload = '{"order":1}'
    const receipt = JSON.stringify({ order_sha256: await sha256(new TextEncoder().encode(payload)) })
    const bet = {
      payload,
      signature: '',
      receipt,
      receipt_signature: toBase64(await sign(server.secretKey, receipt, RECEIPT_CONTEXT)),
    }
    expect(await receiptIsValid(bet, info(server.publicKey))).toBe(true)
    expect(await receiptIsValid({ ...bet, payload: '{"order":2}' }, info(server.publicKey))).toBe(false)
    expect(await receiptIsValid(bet, info((await keypair()).publicKey))).toBe(false)
  })

  it('asks a new visitor to create a key, accessibly', async () => {
    const server = await keypair()
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) =>
        Promise.resolve(new Response(JSON.stringify(url === '/api/signing' ? info(server.publicKey) : { bets: [], cash_inr: 1_000_000 }))),
      ),
    )
    const user = userEvent.setup()
    const { container } = render(<Trade selected="TCS.NS" />)
    const field = await screen.findByLabelText(/passphrase/i)
    expect(await axe(container, { rules: { 'color-contrast': { enabled: false } } })).toHaveNoViolations()
    await user.type(field, 'correct horse')
    await user.click(screen.getByRole('button', { name: 'Create key' }))
    expect(await screen.findByRole('button', { name: 'Review bet' }, { timeout: 5000 })).toBeInTheDocument()
  })
})
