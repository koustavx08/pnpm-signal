import type {
  SigningInfo,
  SignedForecast,
  TipResult,
  SignedBet,
  BetBook,
  PriceSeries,
  NewsRefresh,
  Alert,
  Analysis,
  Anchor,
  Doc,
  Health,
  IngestResult,
  LedgerRow,
  Proof,
} from './types'

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let detail = ''
    try {
      detail = (await r.json()).detail
    } catch {
      /* body was not JSON */
    }
    throw new Error(detail || `${r.status} ${r.statusText}`)
  }
  return r.json() as Promise<T>
}

const post = (url: string, body?: unknown) =>
  fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined })

export const api = {
  prices: (t: string) => fetch(`/api/prices/${encodeURIComponent(t)}`).then(j<PriceSeries>),
  health: () => fetch('/api/health').then(j<Health>),
  analyze: (tickers: string[], deep: string[]) => post('/api/analyze', { tickers, deep }).then(j<Analysis>),
  ingest: (b: { source: string; tier: string; text: string; title?: string }) => post('/api/ingest', b).then(j<IngestResult>),
  shock: (kind: string) => post(`/api/shock/${kind}`).then(j<IngestResult>),
  doc: (id: string) => fetch(`/api/doc/${id}`).then(j<Doc>),
  ledger: () => fetch('/api/ledger').then(j<LedgerRow[]>),
  verify: () => fetch('/api/ledger/verify').then(j<{ ok: boolean; message: string; anchor: Anchor }>),
  proof: (id: string) => fetch(`/api/ledger/proof/${id}`).then(j<Proof>),
  alerts: () => fetch('/api/alerts').then(j<Alert[]>),
  refreshNews: () => post('/api/news/refresh?max_items=16').then(j<NewsRefresh>),
  tick: () => post('/api/watch/tick').then(j<Alert[]>),
  seals: (t: string) => fetch(`/api/seals/${encodeURIComponent(t)}`).then(j<{ seals: SignedForecast[] }>),
  checkTip: (text: string) => post('/api/check-tip', { text }).then(j<TipResult>),
  signing: () => fetch('/api/signing').then(j<SigningInfo>),
  placeBet: (b: { payload: string; public_key: string; signature: string }) => post('/api/bets', b).then(j<SignedBet>),
  bets: (keyId: string) => fetch(`/api/bets/${keyId}`).then(j<BetBook>),
}

export const TIERS: Record<number, string> = {
  1: 'Exchange or regulator',
  2: 'Major news',
  3: 'Blog or aggregator',
  4: 'Social media',
  5: 'Untrusted',
}

export const WATCHLIST: Record<string, string> = {
  'HDFCBANK.NS': 'HDFC Bank',
  'ICICIBANK.NS': 'ICICI Bank',
  'RELIANCE.NS': 'Reliance Industries',
  'INFY.NS': 'Infosys',
  'TCS.NS': 'Tata Consultancy Services',
  'BAJFINANCE.NS': 'Bajaj Finance',
  'DLF.NS': 'DLF',
  'ADANIENT.NS': 'Adani Enterprises',
}

export const companyName = (ticker: string) => WATCHLIST[ticker] ?? ticker
export const rupees = (v: number) => `₹${v.toLocaleString('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 })}`

export const pct = (x: number, d = 0) => `${(x * 100).toFixed(d)}%`
export const signed = (x: number, d = 1) => `${x >= 0 ? '+' : '−'}${Math.abs(x * 100).toFixed(d)}%`
