import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, type Any } from '../lib/api'
import { pct } from '../lib/format'
import { Card, Skeleton, Spark } from '../components/ui'

const heatColor = (v: number) => {
  const a = Math.min(1, Math.abs(v) / 3)
  return v >= 0 ? `rgba(34,197,94,${0.12 + a * 0.7})` : `rgba(244,63,94,${0.12 + a * 0.7})`
}
const c = (v: number | null | undefined) => (v == null ? 'text-mute' : v >= 0 ? 'text-up' : 'text-down')
const fmt = (v: number) => v?.toLocaleString('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 })
const SentDot = ({ s }: { s: number }) => <span className={`inline-block h-2 w-2 rounded-full shrink-0 ${s > 0 ? 'bg-up' : s < 0 ? 'bg-down' : 'bg-dim'}`} title={s > 0 ? 'positive' : s < 0 ? 'negative' : 'neutral'} />

export default function MarketPage() {
  const nav = useNavigate()
  const [o, setO] = useState<Any>(null)
  const [n, setN] = useState<Any>(null)
  const [hz, setHz] = useState<'chg_pct' | 'w1' | 'm1'>('chg_pct')
  useEffect(() => {
    api.overview().then(setO).catch(() => {})
    api.news().then(setN).catch(() => {})
  }, [])
  if (!o) return <div className="grid grid-cols-12 gap-3">{[...Array(6)].map((_, i) => <Skeleton key={i} className="col-span-12 lg:col-span-6 h-64" />)}</div>
  const groups = ['India', 'World', 'Macro']
  const br = o.breadth, tot = br.advancers + br.decliners + br.unchanged || 1
  const sectors = [...o.sectors].sort((a: Any, b: Any) => b.chg_pct - a.chg_pct)
  const bySector: Record<string, Any[]> = {}
  for (const h of o.heatmap) (bySector[h.sector] ||= []).push(h)
  return (
    <div className="space-y-3">
      <div className="flex items-baseline gap-3"><h1 className="font-mono text-[18px] font-bold text-amber">MKT</h1><span className="text-[13px] text-mute">Indian market overview</span></div>
      <div className="grid grid-cols-12 gap-3">
        <Card code="WEI" title="Indices, currencies & commodities" className="col-span-12 xl:col-span-7" pad={false} src={o.meta}>
          <table className="dense w-full text-[12px] font-mono">
            <thead><tr className="text-dim text-[10.5px] border-b border-line">{['', 'Last', 'Chg', '%1D', '%1W', '%1M', '%1Y', '1Y range', '3M'].map((h) => <th key={h} className={`font-semibold ${h ? 'text-right' : 'text-left'}`}>{h}</th>)}</tr></thead>
            {groups.map((g) => (
              <tbody key={g}>
                <tr><td colSpan={9} className="pt-2 text-[10.5px] text-amber/80 font-sans font-bold tracking-wider">{g.toUpperCase()}</td></tr>
                {o.indices.filter((i: Any) => i.group === g).map((i: Any) => {
                  const pos = i.hi52 > i.lo52 ? ((i.last - i.lo52) / (i.hi52 - i.lo52)) * 100 : 50
                  return (
                    <tr key={i.ticker} className="border-b border-line/50">
                      <td className="text-ink font-sans font-medium">{i.name}</td>
                      <td className="text-right">{fmt(i.last)}</td>
                      <td className={`text-right ${c(i.chg)}`}>{i.chg >= 0 ? '+' : ''}{fmt(i.chg)}</td>
                      <td className={`text-right font-semibold ${c(i.chg_pct)}`}>{pct(i.chg_pct, 2)}</td>
                      <td className={`text-right ${c(i.w1)}`}>{pct(i.w1, 1)}</td>
                      <td className={`text-right ${c(i.m1)}`}>{pct(i.m1, 1)}</td>
                      <td className={`text-right ${c(i.y1)}`}>{pct(i.y1, 1)}</td>
                      <td className="w-24"><div className="relative h-1 rounded bg-white/10"><div className="absolute -top-[3px] h-[10px] w-[3px] rounded bg-amber" style={{ left: `calc(${pos}% - 1px)` }} /></div></td>
                      <td className="text-right"><Spark data={i.spark} w={70} h={18} /></td>
                    </tr>
                  )
                })}
              </tbody>
            ))}
          </table>
        </Card>

        <div className="col-span-12 xl:col-span-5 space-y-3">
          <Card code="BRDT" title={`Breadth · ${br.universe}`} src={o.meta}>
            <div className="flex h-5 overflow-hidden rounded">
              <div className="bg-up/80" style={{ width: `${(br.advancers / tot) * 100}%` }} /><div className="bg-dim/60" style={{ width: `${(br.unchanged / tot) * 100}%` }} /><div className="bg-down/80" style={{ width: `${(br.decliners / tot) * 100}%` }} />
            </div>
            <div className="mt-1.5 flex justify-between font-mono text-[12px]"><span className="text-up">▲ {br.advancers} advancing</span><span className="text-mute">{br.unchanged} flat</span><span className="text-down">{br.decliners} declining ▼</span></div>
            <div className="mt-3 grid grid-cols-2 gap-3">
              {[['Top gainers', o.gainers], ['Top losers', o.losers]].map(([t, rows]: Any) => (
                <div key={t}><div className="text-[10.5px] text-mute font-semibold tracking-wider mb-1">{t.toUpperCase()}</div>
                  {rows.map((r: Any) => <button key={r.symbol} onClick={() => nav(`/stock/${r.symbol}/GP`)} className="flex w-full justify-between py-0.5 font-mono text-[12px] hover:bg-white/5 px-1 rounded"><span>{r.symbol}</span><span className={c(r.chg_pct)}>{pct(r.chg_pct, 2)}</span></button>)}
                </div>
              ))}
            </div>
          </Card>
          <Card code="SECT" title="Sector indices · today" src={o.meta}>
            <div className="h-[230px]">
              <ResponsiveContainer>
                <BarChart data={sectors} layout="vertical" margin={{ top: 0, right: 30, left: 10, bottom: 0 }}>
                  <XAxis type="number" hide /><YAxis type="category" dataKey="name" width={90} interval={0} tick={{ fill: '#8d97a8', fontSize: 10.5, fontFamily: 'JetBrains Mono' }} axisLine={false} tickLine={false} />
                  <Tooltip cursor={{ fill: 'rgba(255,255,255,.03)' }} contentStyle={{ background: '#12151b', border: '1px solid #1b2028', fontSize: 12 }} formatter={(v: Any) => [pct(v, 2), '1D']} />
                  <Bar dataKey="chg_pct" radius={2} label={{ position: 'right', fill: '#8d97a8', fontSize: 10, formatter: (v: Any) => pct(v, 2) }}>
                    {sectors.map((s: Any) => <Cell key={s.name} fill={s.chg_pct >= 0 ? '#22c55e' : '#f43f5e'} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </div>

        <Card code="HEAT" title="Nifty 50 heatmap" className="col-span-12 xl:col-span-8" src={o.meta}
          right={<div className="flex gap-1 font-mono text-[11px]">{(['chg_pct', 'w1', 'm1'] as const).map((k) => <button key={k} onClick={() => setHz(k)} className={`px-2 py-0.5 rounded ${hz === k ? 'bg-amber/15 text-amber' : 'text-mute hover:text-ink'}`}>{{ chg_pct: '1D', w1: '1W', m1: '1M' }[k]}</button>)}</div>}>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
            {Object.entries(bySector).map(([sec, rows]) => (
              <div key={sec}>
                <div className="text-[10.5px] text-mute font-semibold tracking-wider mb-1">{sec.toUpperCase()}</div>
                <div className="grid grid-cols-3 gap-[3px]">
                  {rows.map((r) => (
                    <button key={r.symbol} onClick={() => nav(`/stock/${r.symbol}/GP`)} className="rounded-[3px] px-1 py-1.5 text-center hover:ring-1 hover:ring-ink/50" style={{ background: heatColor(r[hz]) }}>
                      <div className="font-mono text-[10.5px] font-semibold truncate">{r.symbol}</div>
                      <div className="font-mono text-[10px]">{pct(r[hz], 1)}</div>
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card code="N" title="Market news" className="col-span-12 xl:col-span-4" pad={false} src={n ? `${n.meta.source} · sentiment ${n.meta.sentiment}` : ''}>
          <ul className="max-h-[460px] overflow-y-auto divide-y divide-line/60">
            {(n?.items || []).map((x: Any) => (
              <li key={x.url + x.title}><a href={x.url} target="_blank" rel="noreferrer" className="flex gap-2.5 px-3.5 py-2 hover:bg-white/[.03]">
                <SentDot s={x.sentiment} />
                <div className="min-w-0"><div className="text-[12.5px] leading-snug">{x.title}</div><div className="src mt-0.5">{x.source} · {String(x.date || '').slice(0, 16).replace('T', ' ')}</div></div>
              </a></li>
            ))}
            {!n && <li className="p-4"><Skeleton className="h-40" /></li>}
          </ul>
        </Card>
      </div>
      <div className="src">Not shown yet: option chain, open interest and FII/DII flows. There's no free, licensed source for them.</div>
    </div>
  )
}
