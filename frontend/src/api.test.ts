import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, pct, signed } from './api'

const reply = (body: unknown, init: ResponseInit = {}) => Promise.resolve(new Response(JSON.stringify(body), init))

afterEach(() => vi.unstubAllGlobals())

describe('api', () => {
  it('returns parsed JSON on success', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => reply({ ok: true })),
    )
    await expect(api.health()).resolves.toEqual({ ok: true })
  })

  it('surfaces the server detail message on errors', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => reply({ detail: 'too many requests, slow down' }, { status: 429 })),
    )
    await expect(api.tick()).rejects.toThrow('too many requests, slow down')
  })

  it('falls back to the status line when the error body is not JSON', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response('boom', { status: 502, statusText: 'Bad Gateway' }))),
    )
    await expect(api.health()).rejects.toThrow('502 Bad Gateway')
  })

  it('posts analyze requests as JSON', async () => {
    const f = vi.fn(() => reply({}))
    vi.stubGlobal('fetch', f)
    await api.analyze(['TCS.NS'], [])
    expect(f).toHaveBeenCalledWith(
      '/api/analyze',
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ tickers: ['TCS.NS'], deep: [] }) }),
    )
  })
})

describe('formatters', () => {
  it('formats percentages and signed changes', () => {
    expect(pct(0.256)).toBe('26%')
    expect(pct(0.256, 1)).toBe('25.6%')
    expect(signed(0.012)).toBe('+1.2%')
    expect(signed(-0.034)).toBe('−3.4%')
  })
})
