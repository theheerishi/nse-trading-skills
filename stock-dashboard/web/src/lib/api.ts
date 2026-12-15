/* eslint-disable @typescript-eslint/no-explicit-any */
export type Any = any

async function req(path: string, init?: RequestInit) {
  const r = await fetch(path, init)
  const body = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(body?.detail || `Request failed (${r.status})`)
  return body
}

export const api = {
  meta: () => req('/api/meta'),
  stock: (sym: string, budget: number) => req(`/api/stock/${encodeURIComponent(sym)}?budget=${budget}`),
  sim: (sym: string, p: { entry: number; stop: number; target: number; qty: number; horizon: number; paths: number; drift: string }) =>
    req(`/api/sim/${encodeURIComponent(sym)}?` + new URLSearchParams(Object.entries(p).map(([k, v]) => [k, String(v)]))),
  picks: () => req('/api/picks'),
  overview: () => req('/api/overview'),
  quotes: (syms: string[]) => req(`/api/quotes?symbols=${encodeURIComponent(syms.join(','))}`),
  des: (sym: string) => req(`/api/des/${encodeURIComponent(sym)}`),
  fa: (sym: string) => req(`/api/fa/${encodeURIComponent(sym)}`),
  events: (sym: string) => req(`/api/events/${encodeURIComponent(sym)}`),
  peers: (sym: string) => req(`/api/peers/${encodeURIComponent(sym)}`),
  news: () => req('/api/news'),
  accuracy: (sym: string) => req(`/api/accuracy/${encodeURIComponent(sym)}`),
  scan: (budget: number, list?: { symbols: string[]; label: string }) =>
    req(`/api/picks/scan?budget=${budget}`, list ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(list) } : { method: 'POST' }),
  live: (sym: string, budget: number) => req(`/api/live/${encodeURIComponent(sym)}?budget=${budget}`),
  trades: () => req('/api/trades'),
  addTrade: (t: Any) => req('/api/trades', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(t) }),
  closeTrade: (id: string, sell_date: string, sell_price: number) =>
    req(`/api/trades/${id}/close`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ sell_date, sell_price }) }),
  deleteTrade: (id: string) => req(`/api/trades/${id}`, { method: 'DELETE' }),
}
