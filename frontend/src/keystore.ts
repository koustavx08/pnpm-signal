// The user's signing key, kept in this browser. The secret half is stored only encrypted:
// PBKDF2-SHA256 turns the passphrase into an AES-256-GCM key. Nothing here is sent to the server.
import { fromBase64, keypair, sha256, toBase64 } from './pqc'

const SLOT = 'signal.signing-key.v1'
const ITERATIONS = 600_000
export const MIN_PASSPHRASE = 8

type Stored = { publicKey: string; salt: string; iv: string; secret: string }
export type Identity = { publicKey: string; id: string }

function stored(): Stored | null {
  const raw = localStorage.getItem(SLOT)
  return raw ? (JSON.parse(raw) as Stored) : null
}

async function wrappingKey(passphrase: string, salt: Uint8Array<ArrayBuffer>) {
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(passphrase), 'PBKDF2', false, ['deriveKey'])
  return crypto.subtle.deriveKey(
    { name: 'PBKDF2', hash: 'SHA-256', salt, iterations: ITERATIONS },
    base,
    { name: 'AES-GCM', length: 256 },
    false,
    ['encrypt', 'decrypt'],
  )
}

export async function identity(): Promise<Identity | null> {
  const s = stored()
  return s ? { publicKey: s.publicKey, id: await sha256(fromBase64(s.publicKey)) } : null
}

export async function createKey(passphrase: string): Promise<Identity> {
  if (passphrase.length < MIN_PASSPHRASE) throw new Error(`Use at least ${MIN_PASSPHRASE} characters.`)
  const keys = await keypair()
  const salt = crypto.getRandomValues(new Uint8Array(16))
  const iv = crypto.getRandomValues(new Uint8Array(12))
  const secret = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, await wrappingKey(passphrase, salt), new Uint8Array(keys.secretKey))
  keys.secretKey.fill(0)
  const record: Stored = {
    publicKey: toBase64(keys.publicKey),
    salt: toBase64(salt),
    iv: toBase64(iv),
    secret: toBase64(new Uint8Array(secret)),
  }
  localStorage.setItem(SLOT, JSON.stringify(record))
  return (await identity())!
}

/** The caller must overwrite the returned bytes once it has signed. */
export async function unlock(passphrase: string): Promise<Uint8Array> {
  const s = stored()
  if (!s) throw new Error('No signing key in this browser.')
  try {
    const key = await wrappingKey(passphrase, fromBase64(s.salt))
    return new Uint8Array(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: fromBase64(s.iv) }, key, fromBase64(s.secret)))
  } catch {
    throw new Error('Wrong passphrase.')
  }
}

export const forgetKey = () => localStorage.removeItem(SLOT)
