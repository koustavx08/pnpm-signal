import { renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { prefersReducedMotion, sha256Hex, useCountUp } from './motion'

const reduced = (on: boolean) =>
  vi.stubGlobal('matchMedia', (q: string) => ({ matches: on, media: q, addEventListener() {}, removeEventListener() {} }))

afterEach(() => vi.unstubAllGlobals())

describe('sha256Hex', () => {
  it('matches the published SHA-256 test vectors', async () => {
    expect(await sha256Hex('')).toBe('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')
    expect(await sha256Hex('abc')).toBe('ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
  })
})

describe('prefersReducedMotion', () => {
  it('reads the media query', () => {
    reduced(true)
    expect(prefersReducedMotion()).toBe(true)
    reduced(false)
    expect(prefersReducedMotion()).toBe(false)
  })
})

describe('useCountUp', () => {
  it('starts at the target and snaps to a new one when motion is reduced', async () => {
    reduced(true)
    const { result, rerender } = renderHook(({ n }) => useCountUp(n), { initialProps: { n: 10 as number | null } })
    expect(result.current).toBe(10)
    rerender({ n: 42 })
    await vi.waitFor(() => expect(result.current).toBe(42))
  })
})
