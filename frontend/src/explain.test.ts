import { describe, expect, it } from 'vitest'
import { explainSimply } from './explain'
import { evidence, thesis } from './test/fixtures'

describe('explainSimply', () => {
  it('calls a mid-range probability a coin flip and names the company', () => {
    const [headline, verdict] = explainSimply(thesis({ probability: 0.5 }), 'en')
    expect(headline).toContain('Tata Consultancy Services')
    expect(headline).toContain('50%')
    expect(verdict).toMatch(/coin flip/)
  })

  it.each([
    [0.7, /slightly positive/],
    [0.3, /slightly negative/],
  ])('leans with probability %s', (p, text) => {
    expect(explainSimply(thesis({ probability: p }), 'en')[1]).toMatch(text)
  })

  it('counts cited sources and removed claims, with correct plurals', () => {
    const one = explainSimply(thesis({ accepted_arguments: [evidence], dropped_arguments: [{ agent: 'a', text: 'x', reasons: [] }] }), 'en')
    expect(one.join(' ')).toContain('1 checked source.')
    expect(one.join(' ')).toContain('1 claim was removed')
    const two = explainSimply(
      thesis({ accepted_arguments: [evidence, evidence], dropped_arguments: Array(2).fill({ agent: 'a', text: 'x', reasons: [] }) }),
      'en',
    )
    expect(two.join(' ')).toContain('2 checked sources')
    expect(two.join(' ')).toContain('2 claims were removed')
  })

  it('always ends with the not-advice disclaimer, in both languages', () => {
    expect(explainSimply(thesis(), 'en').at(-1)).toMatch(/not investment advice/)
    expect(explainSimply(thesis(), 'hi').at(-1)).toMatch(/सलाह नहीं/)
  })

  it('says there is no checked news when nothing is cited', () => {
    expect(explainSimply(thesis(), 'en')[2]).toMatch(/no checked news/)
  })
})
