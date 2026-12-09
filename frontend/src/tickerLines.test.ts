import { describe, expect, it } from 'vitest'
import data from './test/fixtures.json'
import { clip, tickerLines } from './tickerLines'
import type { Analysis } from './types'

describe('clip', () => {
  it('leaves short text alone and cuts long text at a word boundary with an ellipsis', () => {
    expect(clip('short', 10)).toBe('short')
    expect(clip('one two three four', 10)).toBe('one two…')
  })
})

describe('tickerLines', () => {
  it('shows placeholder lines until data arrives', () => {
    const lines = tickerLines(null)
    expect(lines).toHaveLength(4)
    expect(lines.at(-1)).toMatch(/WAITING/)
  })

  it('summarises theses, caught attacks and the ledger state', () => {
    const a = data.analysis as unknown as Analysis
    const lines = tickerLines(a)
    expect(lines.some((l) => /CITATIONS VERIFIED/.test(l))).toBe(true)
    expect(lines.at(-1)).toBe(a.ledger_ok ? 'LEDGER · CHAIN INTACT' : 'LEDGER · CHAIN BROKEN')
  })
})
