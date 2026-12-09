import type { Thesis } from '../types'

export const thesis = (over: Partial<Thesis> = {}): Thesis => ({
  ticker: 'TCS.NS',
  horizon: '4 weeks',
  prior: 0.5,
  adjustment: 0,
  probability: 0.5,
  interval: [0.4, 0.6],
  direction: 'neutral',
  thesis: '',
  accepted_arguments: [],
  dropped_arguments: [],
  verified: [],
  citation_accuracy: 1,
  ...over,
})

export const evidence = {
  agent: 'bull',
  stance: 'bull' as const,
  text: 't',
  claims: [{ text: 'Profit up', doc_id: 'd1', quote: 'profit up 9%' }],
  metrics: [],
  weight: 0.1,
}
