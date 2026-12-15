export const FUNCS: { code: string; name: string; desc: string }[] = [
  { code: 'GP', name: 'Chart & plan', desc: 'Price chart, verdict, trade plan, simulations' },
  { code: 'DES', name: 'Description', desc: 'Company profile, key stats, owners, analyst targets' },
  { code: 'FA', name: 'Financials', desc: 'Income, balance sheet, cash flow, ratio trends' },
  { code: 'RV', name: 'Peers', desc: 'Compare with same-industry stocks' },
  { code: 'CACT', name: 'Events', desc: 'Earnings dates, dividends, splits' },
  { code: 'N', name: 'News', desc: 'Headlines with sentiment' },
  { code: 'ACC', name: 'Accuracy', desc: 'How accurate the simulations were on this stock' },
]
export const PAGES: Record<string, string> = { MKT: '/market', TOP: '/market', PICKS: '/picks', MOST: '/picks', TRADES: '/trades', PORT: '/trades', LEARN: '/learn', HELP: '/learn' }

/** Parse "BEL DES", "des", "MKT", "HAL" into a route. */
export function parseCommand(input: string, current?: string): string | null {
  const parts = input.trim().toUpperCase().replace(/<GO>/g, '').split(/\s+/).filter(Boolean)
  if (!parts.length) return null
  const [a, b] = parts
  if (PAGES[a] && !b) return PAGES[a]
  const isFn = (x?: string) => !!x && FUNCS.some((f) => f.code === x)
  if (isFn(a) && !b) return current ? `/stock/${encodeURIComponent(current)}/${a}` : null
  if (b && isFn(b)) return `/stock/${encodeURIComponent(a)}/${b}`
  if (/^[A-Z0-9][A-Z0-9&-]{0,19}$/.test(a.replace(/^NSE:/, ''))) return `/stock/${encodeURIComponent(a.replace(/^NSE:/, ''))}/GP`
  return null
}
