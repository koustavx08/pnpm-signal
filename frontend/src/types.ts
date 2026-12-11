export type Claim = { text: string; doc_id: string; quote: string }
export type Metric = { name: string; value: number; source: string }
export type Argument = {
  agent: string
  stance: 'bull' | 'bear' | 'risk'
  text: string
  claims: Claim[]
  metrics: Metric[]
  weight: number
  round?: number
  kind?: 'opening' | 'rebuttal' | 'concession'
  replies_to?: string
}
export type VerifiedClaim = {
  claim: Claim
  status: string
  ok: boolean
  start: number | null
  end: number | null
  match: 'exact' | 'fuzzy' | 'none'
  score: number
  detail: string
}
export type Thesis = {
  ticker: string
  horizon: string
  prior: number
  adjustment: number
  probability: number
  interval: [number, number]
  direction: 'outperform' | 'underperform' | 'neutral'
  thesis: string
  accepted_arguments: Argument[]
  dropped_arguments: { agent: string; text: string; reasons: string[] }[]
  verified: VerifiedClaim[]
  citation_accuracy: number
  reasoning?: string
  rounds?: number
  engine?: 'ai' | 'rules'
}
export type PriceSeries = { ticker: string; source: string; dates: string[]; close: number[]; index: number[] }
export type Stress = { scenario: string; portfolio_loss: number }
export type Portfolio = {
  weights: Record<string, number>
  cash: number
  sector_exposure: Record<string, number>
  stress: Stress[]
  worst_case: number
  checks: Record<string, boolean>
  compliant: boolean
  scaled_down_by: number
  monte_carlo: {
    paths?: number
    var95?: number
    cvar95?: number
    var99?: number
    p_breach?: number
    limit?: number
    engine?: string
    mdd_median?: number
    mdd95?: number
    p_mdd_breach?: number
  }
  notes: string[]
  disclaimer: string
}
export type Held = { doc_id: string; source: string; tier: number; ticker: string; event: string; text: string; reason: string }
export type Finding = { kind: string; detail: string; severity: number }
export type SecurityEntry = { source: string; title: string; risk: number; findings: Finding[]; action: string }
export type Change = { ticker: string; before: number | null; after: number; delta: number; why: string[] }
export type Analysis = {
  theses: Record<string, Thesis>
  portfolio: Portfolio
  held: Held[]
  security_log: SecurityEntry[]
  changes: Change[]
  ledger_ok: boolean
  ledger_msg: string
  data_source: string
  model: Record<string, unknown>
  disclaimer: string
}
export type Fact = { entity: string; ticker: string; event_type: string; summary: string; quote: string; doc_id: string }
export type IngestResult = {
  doc_id: string
  tainted: boolean
  effective_tier: number
  findings: Finding[]
  accepted: Fact[]
  held: { fact: Fact; reason: string }[]
  dropped: { fact: Fact; reason: string }[]
}
export type Doc = {
  doc_id: string
  source: string
  tier: number
  title: string
  text: string
  content_hash: string
  entry_hash: string
  tainted: boolean
}
export type LedgerRow = {
  doc_id: string
  source: string
  tier: number
  title: string
  tainted: boolean
  entry_hash: string
  preview: string
}
export type Anchor = { height: number; head_hash: string; merkle_root: string; ts: string }
export type Proof = {
  doc_id: string
  entry_hash: string
  index: number
  path: { hash: string; side: string }[]
  root: string
  valid: boolean
}
export type Alert = {
  id: number
  ts: string
  ticker: string
  name: string
  kind: 'drop' | 'rise'
  move: number
  z: number
  price: number
  summary: string
  probability: number
  direction: string
  evidence: string[]
  unverified_ignored: number
  data_source: string
  disclaimer: string
}
export type Health = {
  ok: boolean
  data_source: string
  watching: boolean
  docs: number
  native?: string | null
  llm?: string
  llm_last_model?: string | null
  llm_fallbacks?: number
  prewarmed?: boolean
}

export type NewsRefresh = {
  mode: 'live' | 'cache' | 'none'
  fetched: number
  new: number
  ingested: number
  accepted: number
  held: number
  dropped: number
  attacks_caught: number
}

export interface SigningInfo {
  available: boolean
  algorithm: string
  server_public_key: string
  server_key_id: string
  capital_inr: number
  limits: { per_stock: number; per_sector: number; min_cash: number }
}

export interface SignedBet {
  payload: string
  signature: string
  receipt: string
  receipt_signature: string
}

export interface BetBook {
  bets: SignedBet[]
  cash_inr: number
  cost_inr: Record<string, number>
}

export interface SignedForecast {
  statement: string
  signature: string
}

export interface TipResult {
  verdict: 'manipulation' | 'hype' | 'unsupported' | 'related' | 'nothing_to_check'
  warnings: string[]
  claims: { company: string; event: string; quote: string; sources: { doc_id: string; source: string; quote: string }[] }[]
}
