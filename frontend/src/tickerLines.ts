import { WATCHLIST, pct } from './api'
import type { Analysis } from './types'

export const clip = (s: string, n: number) => (s.length <= n ? s : s.slice(0, s.lastIndexOf(' ', n) > 0 ? s.lastIndexOf(' ', n) : n) + '…')

/** Lines for the scrolling status strip: live theses, held items, caught attacks, ledger state. */
export function tickerLines(a: Analysis | null): string[] {
  if (!a)
    return [
      'SCAN · HIDDEN TEXT AND INSTRUCTIONS ARE STRIPPED',
      'LEDGER · EVERY DOCUMENT IS HASHED INTO A CHAIN',
      'VERIFY · EVERY QUOTE MUST EXIST IN ITS SOURCE',
      'WAITING FOR LIVE DATA',
    ]
  const out: string[] = []
  for (const [t, th] of Object.entries(a.theses).slice(0, 8)) {
    const ok = th.verified.filter((v) => v.ok).length
    out.push(`${(WATCHLIST[t] ?? t).toUpperCase()} ${pct(th.probability)} · ${ok}/${th.verified.length} CITATIONS VERIFIED`)
  }
  for (const h of a.held.slice(0, 4))
    out.push(`KEPT OUT · ${h.ticker.replace('.NS', '')} ${h.event.replace(/_/g, ' ')} · ${clip(h.reason.split(':')[0], 46)}`)
  for (const s of a.security_log.slice(0, 3))
    out.push(`ATTACK CAUGHT · ${s.source} · ${s.findings.length} finding${s.findings.length === 1 ? '' : 's'} removed`)
  out.push(a.ledger_ok ? 'LEDGER · CHAIN INTACT' : 'LEDGER · CHAIN BROKEN')
  return out
}
