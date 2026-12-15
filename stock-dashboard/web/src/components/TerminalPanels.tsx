import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, type Any } from '../lib/api'
import { pct, rs } from '../lib/format'
import { Card, Empty, Skeleton } from './ui'

function useLoad(fn: () => Promise<Any>, deps: unknown[]) {
  const [d, setD] = useState<Any>(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    let live = true
    setD(null); setErr('')
    fn().then((x) => live && setD(x)).catch((e) => live && setErr(e.message))
    return () => { live = false }
  }, deps)
  return [d, err] as const
}
const Loading = () => <div className="grid grid-cols-12 gap-3"><Skeleton className="col-span-12 lg:col-span-8 h-72" /><Skeleton className="col-span-12 lg:col-span-4 h-72" /></div>
const num = (v: number | null | undefined, d = 1) => (v == null ? '–' : v.toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d }))
const c = (v: number | null | undefined) => (v == null ? '' : v >= 0 ? 'text-up' : 'text-down')

export function DES({ sym, price }: { sym: string; price: number }) {
  const [d, err] = useLoad(() => api.des(sym), [sym])
  if (err) return <Card><Empty title={err} /></Card>
  if (!d) return <Loading />
  const t = d.targets
  const recs = d.recs ? [['Strong buy', d.recs.strongBuy, '#16a34a'], ['Buy', d.recs.buy, '#22c55e'], ['Hold', d.recs.hold, '#8d97a8'], ['Sell', d.recs.sell, '#f43f5e'], ['Strong sell', d.recs.strongSell, '#be123c']] : []
  const recTot = recs.reduce((s, r: Any) => s + r[1], 0) || 1
  return (
    <div className="grid grid-cols-12 gap-3">
      <Card code="DES" title={d.name} className="col-span-12 xl:col-span-7" src={d.meta}>
        <div className="flex flex-wrap gap-x-6 gap-y-1 text-[12px] font-mono text-mute mb-3">
          {d.sector && <span>SECTOR <b className="text-ink">{d.sector}</b></span>}{d.industry && <span>INDUSTRY <b className="text-ink">{d.industry}</b></span>}
          {d.employees && <span>EMPLOYEES <b className="text-ink">{d.employees.toLocaleString('en-IN')}</b></span>}{d.city && <span>HQ <b className="text-ink">{d.city}</b></span>}{d.isin && <span>ISIN <b className="text-ink">{d.isin}</b></span>}
        </div>
        <p className="text-[13px] leading-relaxed text-ink/85 line-clamp-[9]">{d.summary || 'No description available.'}</p>
        {d.website && <a href={d.website} target="_blank" rel="noreferrer" className="mt-2 inline-block text-[12px] text-amber hover:underline">{d.website}</a>}
        {!!d.officers.length && <div className="mt-4 grid grid-cols-2 md:grid-cols-3 gap-2">{d.officers.map((o: Any) => <div key={o.name} className="rounded bg-white/[.03] px-2.5 py-1.5 ring-1 ring-line"><div className="text-[12px] font-medium truncate">{o.name}</div><div className="text-[11px] text-mute truncate">{o.title}</div></div>)}</div>}
      </Card>
      <Card code="KEY" title="Key statistics" className="col-span-12 xl:col-span-5" pad={false} src={d.meta}>
        <table className="dense w-full text-[12.5px]"><tbody>
          {d.stats.map((s: Any) => <tr key={s.label} className="border-b border-line/50"><td className="text-mute">{s.label}</td><td className="text-right font-mono font-semibold">{s.value}</td></tr>)}
        </tbody></table>
      </Card>
      <Card code="ANR" title="Analyst view" className="col-span-12 md:col-span-6" src={d.meta}>
        {!t?.mean ? <Empty title="No analyst coverage on Yahoo" /> : <>
          <div className="flex items-baseline gap-4 font-mono">
            <div><div className="label">Mean target</div><div className="text-[22px] font-bold">{rs(t.mean)}</div></div>
            <div className={`text-[14px] ${c(t.mean - price)}`}>{pct(((t.mean - price) / price) * 100, 1)} vs now</div>
            <div className="ml-auto text-right text-[12px] text-mute">{d.analysts} analysts<br />consensus <b className="text-amber uppercase">{d.recommendation?.replace('_', ' ')}</b></div>
          </div>
          {(() => { const lo = Math.min(t.low, price), hi = Math.max(t.high, price), x = (v: number) => ((v - lo) / (hi - lo || 1)) * 100; return (
            <div className="relative mt-6 mb-6 h-1.5 rounded bg-white/10">
              <div className="absolute h-1.5 rounded bg-amber/40" style={{ left: `${x(t.low)}%`, width: `${x(t.high) - x(t.low)}%` }} />
              {[['Low', t.low], ['Mean', t.mean], ['High', t.high]].map(([k, v]: Any) => <div key={k} className="absolute -top-5 -translate-x-1/2 text-center font-mono text-[10px] text-mute" style={{ left: `${x(v)}%` }}>{k}<div className="mx-auto mt-0.5 h-4 w-px bg-amber" /><div className="mt-1">{num(v, 0)}</div></div>)}
              <div className="absolute top-3 -translate-x-1/2 font-mono text-[10px] font-bold text-ink" style={{ left: `${x(price)}%` }}>▲ NOW</div>
            </div>) })()}
          {!!recs.length && <div className="mt-8"><div className="flex h-3 overflow-hidden rounded">{recs.map((r: Any) => <div key={r[0]} style={{ width: `${(r[1] / recTot) * 100}%`, background: r[2] }} title={`${r[0]}: ${r[1]}`} />)}</div>
            <div className="mt-1.5 flex flex-wrap gap-x-3 text-[11px] font-mono text-mute">{recs.map((r: Any) => <span key={r[0]}><i className="inline-block h-2 w-2 rounded-sm mr-1" style={{ background: r[2] }} />{r[0]} {r[1]}</span>)}</div></div>}
        </>}
      </Card>
      <Card code="HDS" title="Who owns it" className="col-span-12 md:col-span-6" src={d.meta}>
        {!d.holders.length && !d.institutions.length ? <Empty title="No ownership data on Yahoo" /> : <>
          <div className="space-y-2">{d.holders.map((h: Any) => <div key={h.label}><div className="flex justify-between text-[12px]"><span className="text-mute">{h.label}</span><span className="font-mono font-semibold">{h.value.toFixed(1)}%</span></div><div className="h-1 rounded bg-white/10"><div className="h-1 rounded bg-amber" style={{ width: `${Math.min(100, h.value)}%` }} /></div></div>)}</div>
          {!!d.institutions.length && <table className="dense mt-3 w-full text-[12px]"><tbody>{d.institutions.map((i: Any) => <tr key={i.holder} className="border-b border-line/50"><td className="truncate max-w-[260px]">{i.holder}</td><td className="text-right font-mono">{i.pct.toFixed(2)}%</td></tr>)}</tbody></table>}
        </>}
      </Card>
    </div>
  )
}

function StatementTable({ title, code, t, unit, src }: { title: string; code: string; t: Any; unit: string; src: Any }) {
  if (!t?.rows?.length) return <Card code={code} title={title} src={src}><Empty title="Not available on Yahoo for this stock" /></Card>
  return (
    <Card code={code} title={`${title} · ${unit}`} pad={false} src={src}>
      <table className="dense w-full text-[12px] font-mono">
        <thead><tr className="border-b border-line text-[10.5px] text-dim"><th className="text-left font-semibold"></th>{t.periods.map((p: string) => <th key={p} className="text-right font-semibold">{p}</th>)}<th className="w-24" /></tr></thead>
        <tbody>{t.rows.map((r: Any) => {
          const vals = r.values.filter((v: Any) => v != null), mx = Math.max(...vals.map(Math.abs), 1)
          return (
            <tr key={r.label} className="border-b border-line/50">
              <td className="font-sans text-mute">{r.label}</td>
              {r.values.map((v: Any, i: number) => <td key={i} className={`text-right ${v < 0 ? 'text-down' : ''}`}>{v == null ? '–' : v.toLocaleString('en-IN', { maximumFractionDigits: unit === '%' ? 1 : 1 })}</td>)}
              <td><div className="flex h-5 items-end gap-[2px] justify-end">{r.values.map((v: Any, i: number) => <div key={i} className="w-2.5 rounded-t-[1px]" style={{ height: `${v == null ? 0 : Math.max(2, (Math.abs(v) / mx) * 20)}px`, background: v < 0 ? '#f43f5e' : '#ffa31a' }} />)}</div></td>
            </tr>
          )
        })}</tbody>
      </table>
    </Card>
  )
}

export function FA({ sym }: { sym: string }) {
  const [d, err] = useLoad(() => api.fa(sym), [sym])
  if (err) return <Card><Empty title={err} /></Card>
  if (!d) return <Loading />
  const rev = d.annual.rows.find((r: Any) => r.label === 'Revenue'), ni = d.annual.rows.find((r: Any) => r.label === 'Net income')
  const chart = rev ? d.annual.periods.map((p: string, i: number) => ({ p, rev: rev.values[i], ni: ni?.values[i] })) : []
  return (
    <div className="grid grid-cols-12 gap-3">
      <Card code="FA" title="Revenue vs net profit · ₹ crore" className="col-span-12 xl:col-span-5" src={d.meta}>
        {!chart.length ? <Empty title="No annual results on Yahoo" /> : <div className="h-[230px]"><ResponsiveContainer>
          <BarChart data={chart} margin={{ top: 8, right: 0, left: 0, bottom: 0 }}>
            <XAxis dataKey="p" tick={{ fill: '#8d97a8', fontSize: 10.5 }} axisLine={false} tickLine={false} /><YAxis hide />
            <Tooltip cursor={{ fill: 'rgba(255,255,255,.03)' }} contentStyle={{ background: '#12151b', border: '1px solid #1b2028', fontSize: 12 }} formatter={(v: Any, k: Any) => ['₹' + num(v, 0) + ' Cr', k === 'rev' ? 'Revenue' : 'Net profit']} />
            <Bar dataKey="rev" fill="#ffa31a" radius={[2, 2, 0, 0]} /><Bar dataKey="ni" fill="#22c55e" radius={[2, 2, 0, 0]} />
          </BarChart></ResponsiveContainer></div>}
        <div className="flex gap-4 text-[11px] text-mute"><span><i className="inline-block h-2 w-2 bg-amber mr-1" />Revenue</span><span><i className="inline-block h-2 w-2 bg-up mr-1" />Net profit</span></div>
      </Card>
      <div className="col-span-12 xl:col-span-7"><StatementTable code="RAT" title="Ratio trends" t={d.ratios} unit="%" src={d.meta} /></div>
      <div className="col-span-12 xl:col-span-6"><StatementTable code="IS" title="Income statement (annual)" t={d.annual} unit={d.unit} src={d.meta} /></div>
      <div className="col-span-12 xl:col-span-6"><StatementTable code="ISQ" title="Quarterly results" t={d.quarterly} unit={d.unit} src={d.meta} /></div>
      <div className="col-span-12 xl:col-span-6"><StatementTable code="BS" title="Balance sheet" t={d.balance} unit={d.unit} src={d.meta} /></div>
      <div className="col-span-12 xl:col-span-6"><StatementTable code="CF" title="Cash flow" t={d.cashflow} unit={d.unit} src={d.meta} /></div>
    </div>
  )
}

export function RV({ sym }: { sym: string }) {
  const nav = useNavigate()
  const [d, err] = useLoad(() => api.peers(sym), [sym])
  const [sort, setSort] = useState('mcap_cr')
  if (err) return <Card><Empty title={err} /></Card>
  if (!d) return <Loading />
  if (!d.rows.length) return <Card code="RV" title="Peers"><Empty title="No industry found for this stock">Peers come from the Nifty 500 industry list, so stocks outside it have none.</Empty></Card>
  const cols: [string, string, number][] = [['price', 'Price', 2], ['mcap_cr', 'Mkt cap ₹Cr', 0], ['pe', 'P/E', 1], ['pb', 'P/B', 1], ['roe', 'ROE %', 1], ['margin', 'Net margin %', 1], ['rev_growth', 'Rev growth %', 1], ['div_yield', 'Div yld %', 2], ['y1', '1Y %', 1]]
  const rows = [d.rows[0], ...[...d.rows.slice(1)].sort((a: Any, b: Any) => (b[sort] ?? -1e12) - (a[sort] ?? -1e12))]
  const med = (k: string) => { const v = d.rows.map((r: Any) => r[k]).filter((x: Any) => x != null).sort((a: number, b: number) => a - b); return v.length ? v[Math.floor(v.length / 2)] : null }
  const metric = ['pe', 'roe', 'y1'] as const
  return (
    <div className="grid grid-cols-12 gap-3">
      <Card code="RV" title={`Peers · ${d.industry}`} className="col-span-12" pad={false} src={d.meta}>
        <table className="dense w-full text-[12px] font-mono">
          <thead><tr className="border-b border-line text-[10.5px] text-dim"><th className="text-left">Stock</th>{cols.map(([k, l]) => <th key={k} onClick={() => setSort(k)} className={`cursor-pointer text-right hover:text-ink ${sort === k ? 'text-amber' : ''}`}>{l}</th>)}</tr></thead>
          <tbody>
            {rows.map((r: Any, i: number) => (
              <tr key={r.symbol} onClick={() => nav(`/stock/${r.symbol}/RV`)} className={`cursor-pointer border-b border-line/50 ${i === 0 ? 'bg-amber/[.07]' : ''}`}>
                <td><span className="font-semibold">{r.symbol}</span> <span className="font-sans text-[11px] text-dim">{r.name?.slice(0, 26)}</span></td>
                {cols.map(([k, , dd]) => <td key={k} className={`text-right ${['y1', 'rev_growth'].includes(k) ? c(r[k]) : ''}`}>{num(r[k], dd)}</td>)}
              </tr>
            ))}
            <tr className="text-mute"><td>Median</td>{cols.map(([k, , dd]) => <td key={k} className="text-right">{num(med(k), dd)}</td>)}</tr>
          </tbody>
        </table>
      </Card>
      {metric.map((k) => (
        <Card key={k} code="RV" title={{ pe: 'P/E (lower = cheaper)', roe: 'ROE % (higher = better)', y1: '1-year return %' }[k]} className="col-span-12 md:col-span-4" src={d.meta}>
          <div className="h-[200px]"><ResponsiveContainer>
            <BarChart data={d.rows.filter((r: Any) => r[k] != null)} layout="vertical" margin={{ left: 0, right: 30, top: 0, bottom: 0 }}>
              <XAxis type="number" hide /><YAxis type="category" dataKey="symbol" width={86} interval={0} tick={{ fill: '#8d97a8', fontSize: 10.5, fontFamily: 'JetBrains Mono' }} axisLine={false} tickLine={false} />
              <Tooltip cursor={{ fill: 'rgba(255,255,255,.03)' }} contentStyle={{ background: '#12151b', border: '1px solid #1b2028', fontSize: 12 }} formatter={(v: Any) => [num(v, 1), '']} />
              <Bar dataKey={k} radius={2} label={{ position: 'right', fill: '#8d97a8', fontSize: 10, formatter: (v: Any) => num(v, 1) }}>
                {d.rows.filter((r: Any) => r[k] != null).map((r: Any) => <Cell key={r.symbol} fill={r.symbol === d.rows[0].symbol ? '#ffa31a' : '#3b4556'} />)}
              </Bar>
            </BarChart></ResponsiveContainer></div>
        </Card>
      ))}
    </div>
  )
}

export function CACT({ sym }: { sym: string }) {
  const [d, err] = useLoad(() => api.events(sym), [sym])
  if (err) return <Card><Empty title={err} /></Card>
  if (!d) return <Loading />
  return (
    <div className="grid grid-cols-12 gap-3">
      <Card code="EVTS" title="Upcoming" className="col-span-12 md:col-span-4" pad={false} src={d.meta}>
        {!d.upcoming.length ? <Empty title="Nothing scheduled on Yahoo" /> : <table className="dense w-full text-[12.5px]"><tbody>{d.upcoming.map((u: Any) => <tr key={u.label} className="border-b border-line/50"><td className="text-mute">{u.label}</td><td className="text-right font-mono">{u.value}</td></tr>)}</tbody></table>}
      </Card>
      <Card code="ERN" title="Earnings: estimate vs reported EPS" className="col-span-12 md:col-span-8" pad={false} src={d.meta}>
        {!d.earnings.length ? <Empty title="No earnings history on Yahoo" /> : <table className="dense w-full text-[12.5px] font-mono">
          <thead><tr className="border-b border-line text-[10.5px] text-dim">{['Date', 'EPS est.', 'EPS reported', 'Surprise'].map((h, i) => <th key={h} className={i ? 'text-right' : 'text-left'}>{h}</th>)}</tr></thead>
          <tbody>{d.earnings.map((e: Any) => <tr key={e.date} className="border-b border-line/50"><td>{e.date}</td><td className="text-right">{num(e.eps_est, 2)}</td><td className="text-right">{num(e.eps, 2)}</td><td className={`text-right ${c(e.surprise)}`}>{e.surprise == null ? '–' : pct(e.surprise, 1)}</td></tr>)}</tbody>
        </table>}
      </Card>
      <Card code="DVD" title="Dividends (₹ per share)" className="col-span-12 md:col-span-8" src={d.meta}>
        {!d.dividends.length ? <Empty title="No dividends on record" /> : <div className="h-[180px]"><ResponsiveContainer>
          <BarChart data={[...d.dividends].reverse()}><XAxis dataKey="date" tick={{ fill: '#8d97a8', fontSize: 10 }} axisLine={false} tickLine={false} /><YAxis hide />
            <Tooltip cursor={{ fill: 'rgba(255,255,255,.03)' }} contentStyle={{ background: '#12151b', border: '1px solid #1b2028', fontSize: 12 }} formatter={(v: Any) => ['₹' + v, 'Dividend']} />
            <Bar dataKey="amount" fill="#ffa31a" radius={[2, 2, 0, 0]} label={{ position: 'top', fill: '#8d97a8', fontSize: 10 }} /></BarChart></ResponsiveContainer></div>}
      </Card>
      <Card code="SPLT" title="Splits & bonus" className="col-span-12 md:col-span-4" pad={false} src={d.meta}>
        {!d.splits.length ? <Empty title="No splits on record" /> : <table className="dense w-full text-[12.5px] font-mono"><tbody>{d.splits.map((s: Any) => <tr key={s.date} className="border-b border-line/50"><td>{s.date}</td><td className="text-right">{s.ratio >= 1 ? `${s.ratio}:1` : `1:${(1 / s.ratio).toFixed(0)}`}</td></tr>)}</tbody></table>}
      </Card>
    </div>
  )
}

export function NewsPanel({ news, name }: { news: Any[]; name: string }) {
  const pos = news.filter((n) => n.sentiment > 0).length, neg = news.filter((n) => n.sentiment < 0).length, neu = news.length - pos - neg
  return (
    <div className="grid grid-cols-12 gap-3">
      <Card code="N" title={`News · ${name}`} className="col-span-12 lg:col-span-8" pad={false} src="Yahoo Finance + Google News RSS · minutes · sentiment keyword-based">
        {!news.length ? <Empty title="No recent headlines found" /> : <ul className="divide-y divide-line/60">{news.map((n) => (
          <li key={n.url}><a href={n.url} target="_blank" rel="noreferrer" className="flex gap-3 px-3.5 py-2.5 hover:bg-white/[.03]">
            <span className={`mt-0.5 font-mono text-[10px] font-bold w-9 shrink-0 ${n.sentiment > 0 ? 'text-up' : n.sentiment < 0 ? 'text-down' : 'text-dim'}`}>{n.sentiment > 0 ? 'POS' : n.sentiment < 0 ? 'NEG' : 'NEU'}</span>
            <div><div className="text-[13px] leading-snug">{n.title}</div><div className="src mt-0.5">{n.source} · {String(n.date || '').slice(0, 16).replace('T', ' ')}</div></div>
          </a></li>))}</ul>}
      </Card>
      <Card code="SENT" title="Headline tone" className="col-span-12 lg:col-span-4" src="keyword-based, a rough guide">
        <div className="flex h-4 overflow-hidden rounded">{[[pos, '#22c55e'], [neu, '#586273'], [neg, '#f43f5e']].map(([v, col]: Any, i) => <div key={i} style={{ width: `${(v / (news.length || 1)) * 100}%`, background: col }} />)}</div>
        <div className="mt-2 flex justify-between font-mono text-[12px]"><span className="text-up">{pos} positive</span><span className="text-mute">{neu} neutral</span><span className="text-down">{neg} negative</span></div>
        <p className="mt-3 text-[12px] text-mute">Tags come from words in each headline (for example “surge”, “order win” vs “falls”, “probe”). They're a quick scan, not a reading of the article.</p>
      </Card>
    </div>
  )
}
