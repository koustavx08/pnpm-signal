import { describe, expect, it } from 'vitest'
import { change, points, windowed } from './chart'

const series = { ticker: 'T', source: 'x', dates: ['a', 'b', 'c'], close: [100, 110, 121], index: [1000, 1000, 1100] }

describe('chart maths', () => {
  it('computes change only with enough history', () => {
    expect(change(series.close, 1)).toBeCloseTo(0.1)
    expect(change(series.close, 3)).toBeNull()
  })
  it('rescales the index to the stock starting price', () => {
    expect(windowed(series, '1M').index).toEqual([100, 100, 110])
  })
  it('maps the highest value to the top', () => {
    expect(points([0, 10], 0, 10, 100, 50)).toBe('0.0,50.0 100.0,0.0')
  })
})
