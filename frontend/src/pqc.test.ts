import { readFileSync, writeFileSync } from 'node:fs'
import { ml_dsa65 } from '@noble/post-quantum/ml-dsa.js'
import { beforeAll, describe, expect, it } from 'vitest'
import { BET_CONTEXT, RECEIPT_CONTEXT, SIZES, fromBase64, keypair, load, sign, toBase64, verify } from './pqc'
import fromServer from './test/server-signature.json'

const bytes = (s: string) => new TextEncoder().encode(s)
const context = bytes(BET_CONTEXT)

beforeAll(async () => {
  await load(() => Promise.resolve(new Uint8Array(readFileSync('public/dilithium.wasm'))))
})

describe('the browser signing module', () => {
  it('signs and verifies, and rejects any change', async () => {
    const k = await keypair()
    expect([k.publicKey.length, k.secretKey.length]).toEqual([SIZES.publicKey, SIZES.secretKey])
    const sig = await sign(k.secretKey, 'buy 1', BET_CONTEXT)
    expect(await verify(k.publicKey, 'buy 1', sig, BET_CONTEXT)).toBe(true)
    expect(await verify(k.publicKey, 'buy 2', sig, BET_CONTEXT)).toBe(false)
    expect(await verify(k.publicKey, 'buy 1', sig, RECEIPT_CONTEXT)).toBe(false)
    sig[0] ^= 1
    expect(await verify(k.publicKey, 'buy 1', sig, BET_CONTEXT)).toBe(false)
  })

  it('agrees with an independent ML-DSA-65 implementation, in both directions', async () => {
    const ours = await keypair()
    const sig = await sign(ours.secretKey, 'order', BET_CONTEXT)
    expect(ml_dsa65.verify(sig, bytes('order'), ours.publicKey, { context })).toBe(true)

    const theirs = ml_dsa65.keygen()
    const other = ml_dsa65.sign(bytes('order'), theirs.secretKey, { context })
    expect(await verify(theirs.publicKey, 'order', other, BET_CONTEXT)).toBe(true)
  })

  it('verifies a signature made by the server library', async () => {
    const { public_key, message, signature } = fromServer
    expect(await verify(fromBase64(public_key), message, fromBase64(signature), BET_CONTEXT)).toBe(true)
  })

  it.runIf(process.env.WRITE_VECTOR)('writes a vector for the server tests', async () => {
    const k = await keypair()
    const message = 'signed by the browser module'
    const signature = toBase64(await sign(k.secretKey, message, BET_CONTEXT))
    writeFileSync('../backend/tests/browser_signature.json', JSON.stringify({ public_key: toBase64(k.publicKey), message, signature }))
  })
})
