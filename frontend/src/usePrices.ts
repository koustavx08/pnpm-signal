import { useEffect, useState } from 'react'
import { api } from './api'
import type { PriceSeries } from './types'

const requests = new Map<string, Promise<PriceSeries>>()

/** One request per stock, shared by every component. A failed request is forgotten so it can be retried. */
function load(ticker: string): Promise<PriceSeries> {
  let request = requests.get(ticker)
  if (!request) {
    request = api.prices(ticker)
    requests.set(ticker, request)
    request.catch(() => requests.delete(ticker))
  }
  return request
}

export const clearPriceCache = () => requests.clear()

export function usePrices(ticker: string): { data?: PriceSeries; error?: string } {
  const [loaded, setLoaded] = useState<{ ticker: string; data?: PriceSeries; error?: string } | null>(null)
  useEffect(() => {
    load(ticker)
      .then((data) => setLoaded({ ticker, data }))
      .catch((e: Error) => setLoaded({ ticker, error: e.message }))
  }, [ticker])
  return loaded?.ticker === ticker ? loaded : {} // a result for the previously open stock is ignored
}
