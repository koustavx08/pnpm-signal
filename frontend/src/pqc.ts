// ML-DSA-65 (Dilithium3) in the browser: public/dilithium.wasm is the pq-crystals reference code,
// built by native/dilithium/build.py --wasm. Nothing here implements cryptography itself.

export const SIZES = { publicKey: 1952, secretKey: 4032, signature: 3309 }
export const BET_CONTEXT = 'signal-bet-v1'
export const RECEIPT_CONTEXT = 'signal-receipt-v1'
export const FORECAST_CONTEXT = 'signal-forecast-v1'

type Exports = {
  memory: WebAssembly.Memory
  pk_ptr(): number
  sk_ptr(): number
  sig_ptr(): number
  msg_ptr(): number
  ctx_ptr(): number
  keypair(): number
  sign(mlen: number, ctxlen: number): number
  verify(siglen: number, mlen: number, ctxlen: number): number
  wipe(): void
}

const MSG_MAX = 16384
const text = new TextEncoder()
let loading: Promise<Exports> | null = null

const fetchWasm = () =>
  fetch('/dilithium.wasm').then((r) => {
    if (!r.ok) throw new Error('The signing module could not be loaded.')
    return r.arrayBuffer()
  })

/** Loads the module once. Tests pass the bytes in directly. */
export function load(source: () => Promise<BufferSource> = fetchWasm): Promise<Exports> {
  loading ??= source()
    .then(async (bytes) => {
      const wasm: { memory?: WebAssembly.Memory } = {}
      const random = (ptr: number, len: number) => void crypto.getRandomValues(new Uint8Array(wasm.memory!.buffer, ptr, len))
      const { instance } = await WebAssembly.instantiate(bytes, { env: { random } })
      const x = instance.exports as unknown as Exports
      wasm.memory = x.memory
      return x
    })
    .catch((e: unknown) => {
      loading = null
      throw e
    })
  return loading
}

const write = (x: Exports, ptr: number, data: Uint8Array) => new Uint8Array(x.memory.buffer).set(data, ptr)
const read = (x: Exports, ptr: number, len: number) => new Uint8Array(x.memory.buffer).slice(ptr, ptr + len)

function writeMessage(x: Exports, message: string, context: string) {
  const m = text.encode(message)
  const c = text.encode(context)
  if (m.length > MSG_MAX) throw new Error('Message is too long to sign.')
  write(x, x.msg_ptr(), m)
  write(x, x.ctx_ptr(), c)
  return [m.length, c.length] as const
}

export async function keypair() {
  const x = await load()
  if (x.keypair() !== 0) throw new Error('Key generation failed.')
  const keys = { publicKey: read(x, x.pk_ptr(), SIZES.publicKey), secretKey: read(x, x.sk_ptr(), SIZES.secretKey) }
  x.wipe()
  return keys
}

export async function sign(secretKey: Uint8Array, message: string, context: string) {
  const x = await load()
  write(x, x.sk_ptr(), secretKey)
  const length = x.sign(...writeMessage(x, message, context))
  x.wipe()
  if (length !== SIZES.signature) throw new Error('Signing failed.')
  return read(x, x.sig_ptr(), length)
}

export async function verify(publicKey: Uint8Array, message: string, signature: Uint8Array, context: string) {
  if (publicKey.length !== SIZES.publicKey || signature.length !== SIZES.signature) return false
  const x = await load()
  write(x, x.pk_ptr(), publicKey)
  write(x, x.sig_ptr(), signature)
  return x.verify(signature.length, ...writeMessage(x, message, context)) === 1
}

export const toBase64 = (b: Uint8Array) => btoa(Array.from(b, (c) => String.fromCharCode(c)).join(''))
export const fromBase64 = (s: string) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0))
export const hex = (b: ArrayBuffer | Uint8Array) => Array.from(new Uint8Array(b), (c) => c.toString(16).padStart(2, '0')).join('')
export const sha256 = async (b: Uint8Array) => hex(await crypto.subtle.digest('SHA-256', new Uint8Array(b)))
