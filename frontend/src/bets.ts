// Building, signing and checking paper bets. The text that is signed is exactly what the server receives.
import { unlock } from './keystore'
import { BET_CONTEXT, RECEIPT_CONTEXT, fromBase64, hex, sha256, sign, toBase64, verify } from './pqc'
import type { SignedBet, SigningInfo } from './types'

export type Draft = { ticker: string; side: 'buy' | 'sell'; amount: number; price: number }

export function orderText(d: Draft, serverKeyId: string, now = Date.now()) {
  return JSON.stringify({
    v: 1,
    ticker: d.ticker,
    side: d.side,
    amount_inr: d.amount,
    price_inr: d.price,
    issued_at: Math.floor(now / 1000),
    nonce: hex(crypto.getRandomValues(new Uint8Array(16))),
    server_key_id: serverKeyId,
  })
}

export async function signOrder(payload: string, publicKey: string, passphrase: string) {
  const secret = await unlock(passphrase)
  try {
    return { payload, public_key: publicKey, signature: toBase64(await sign(secret, payload, BET_CONTEXT)) }
  } finally {
    secret.fill(0)
  }
}

/** Checked here in the browser: the server really signed this receipt, and it is for this order. */
export async function receiptIsValid(bet: SignedBet, info: SigningInfo) {
  const signed = await verify(fromBase64(info.server_public_key), bet.receipt, fromBase64(bet.receipt_signature), RECEIPT_CONTEXT)
  const receipt = JSON.parse(bet.receipt) as { order_sha256: string }
  return signed && receipt.order_sha256 === (await sha256(new TextEncoder().encode(bet.payload)))
}
