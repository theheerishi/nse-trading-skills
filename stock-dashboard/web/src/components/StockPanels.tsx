import { useEffect, useState } from 'react'
import { Area, AreaChart, Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine } from 'recharts'
import { CheckCircle2, XCircle, ArrowRight, Newspaper, Dice5, History, Gauge, Building2, Loader2 } from 'lucide-react'
import { api, type Any } from '../lib/api'
import { pct, rs, rs0, signedRs, tone } from '../lib/format'
import { Badge, Card, Empty, Segmented, Stat, Tip } from './ui'

const TONE_HEX: Record<string, string> = { green: '#22c55e', orange: '#f59e0b', red: '#f43f5e' }

export function VerdictCard({ v }: { v: Any }) {
  const c = TONE_HEX[v.tone] || '#8a94a6'
  return (
    <Card className="relative overflow-hidden">
      <div className="absolute inset-x-0 top-0 h-24 opacity-25 pointer-events-none" style={{ background: `radial-gradient(60% 100% at 20% 0%, ${c}, transparent)` }} />
      <div className="relative pt-4">
        <div className="label">Verdict for today</div>
        <div className="mt-1.5 flex items-center gap-3">
          <div className="text-[28px] font-bold tracking-tight" style={{ color: c }}>{v.label}</div>
        </div>
        <p className="mt-1 text-[13.5px] text-ink/80 leading-snug">{v.headline}</p>
        <div className="mt-4 flex items-center gap-2">
          {Array.from({ length: v.out_of }).map((_, i) => (
            <div key={i} className="h-2 flex-1 rounded-full" style={{ background: i < v.score ? c : 'rgba(255,255,255,.07)' }} />
          ))}
          <span className="num ml-1 text-[12px] text-mute">{v.score}/{v.out_of}</span>
        </div>
        <ul className="mt-3 space-y-1.5">
          {v.good.map((g: string) => <li key={g} className="flex items-center gap-2 text-[13px]"><CheckCircle2 size={15} className="text-up shrink-0" />{g}</li>)}
          {v.bad.map((b: string) => <li key={b} className="flex items-center gap-2 text-[13px] text-ink/75"><XCircle size={15} className="text-down shrink-0" />{b}</li>)}
        </ul>
        <div className="mt-4 flex gap-2 rounded-lg bg-white/[.04] p-3 text-[13px] ring-1 ring-line">
          <ArrowRight size={16} className="mt-0.5 shrink-0 text-brand" /><span>{v.next_step}</span>
        </div>
      </div>
    </Card>
  )
}

export function Ladder({ plan, price }: { plan: Any; price: number }) {
  const lo = Math.min(plan.stop, price) * 0.995, hi = Math.max(plan.target, price) * 1.005
  const y = (v: number) => 100 - ((v - lo) / (hi - lo)) * 100
  const rows = [
    { k: 'Target', v: plan.target, c: '#22c55e' },
    { k: 'Breakeven', v: plan.breakeven, c: '#8a94a6' },
    { k: 'Buy', v: plan.entry, c: '#3b82f6' },
    { k: 'Stop', v: plan.stop, c: '#f43f5e' },
  ]
  return (
    <div className="relative h-[168px] ml-1">
      <div className="absolute left-[78px] w-2 rounded-full" style={{ top: `${y(plan.target)}%`, height: `${y(plan.entry) - y(plan.target)}%`, background: 'linear-gradient(#22c55e, #22c55e55)' }} />
      <div className="absolute left-[78px] w-2 rounded-full" style={{ top: `${y(plan.entry)}%`, height: `${y(plan.stop) - y(plan.entry)}%`, background: 'linear-gradient(#f43f5e55, #f43f5e)' }} />
      {rows.map((r) => (
        <div key={r.k} className="absolute left-0 right-0 flex items-center -translate-y-1/2" style={{ top: `${y(r.v)}%` }}>
          <span className="w-[70px] text-[11px] text-mute text-right pr-2">{r.k}</span>
          <span className="h-px flex-1 ml-4" style={{ background: r.c, opacity: .5 }} />
          <span className="num ml-2 text-[12.5px] font-semibold" style={{ color: r.c }}>{rs(r.v)}</span>
        </div>
      ))}
      <div className="absolute left-[90px] flex items-center gap-1 -translate-y-1/2" style={{ top: `${y(price)}%` }}>
        <span className="h-0 w-0 border-y-[5px] border-y-transparent border-r-[7px] border-r-ink" /><span className="num rounded bg-ink px-1.5 text-[10px] font-bold text-bg">NOW {rs(price)}</span>
      </div>
    </div>
  )
}

export function TicketCard({ plan, price }: { plan: Any; price: number }) {
  const fee = plan.charges_at_target?.total ?? 0
  return (
    <Card title="Trade plan" right={<Badge tone="blue">{plan.qty} shares · {rs0(plan.capital_used)}</Badge>}>
      <Ladder plan={plan} price={price} />
      <div className="mt-3 grid grid-cols-3 gap-3 border-t border-line pt-3">
        <Stat label="If target" value={signedRs(plan.reward_rs)} valueClass="text-up" tip="Profit if it reaches the target, after all Groww charges." />
        <Stat label="If stop" value={signedRs(-plan.risk_rs)} valueClass="text-down" tip="Loss if the stop-loss is hit, charges included." />
        <Stat label="Charges" value={rs0(fee)} tip="Brokerage, STT, exchange fees, stamp duty, DP charge and GST for one buy + one sell." />
      </div>
      <div className="mt-3 flex items-center gap-2 text-[12px] text-mute">
        Win {plan.risk_rs > 0 ? (plan.reward_rs / plan.risk_rs).toFixed(1) : '–'}× what you risk · stop is {pct(((plan.stop - plan.entry) / plan.entry) * 100, 1, false)} below buy
      </div>
    </Card>
  )
}

export function OddsCard({ sym, plan }: { sym: string; plan: Any }) {
  const [horizon, setHorizon] = useState('10')
  const [drift, setDrift] = useState<'none' | 'historical'>('none')
  const [sim, setSim] = useState<Any>(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    if (!plan.qty) return
    let live = true
    setBusy(true)
    api.sim(sym, { entry: plan.entry, stop: plan.stop, target: plan.target, qty: plan.qty, horizon: +horizon, paths: 1_000_000, drift })
      .then((d) => live && setSim(d)).catch(() => live && setSim(null)).finally(() => live && setBusy(false))
    return () => { live = false }
  }, [sym, plan.entry, plan.stop, plan.target, plan.qty, horizon, drift])

  const pie = sim ? [
    { name: 'Hits target', v: sim.p_target, c: '#22c55e' },
    { name: 'Hits stop', v: sim.p_stop, c: '#f43f5e' },
    { name: 'Neither (sell at end)', v: sim.p_time, c: '#64748b' },
  ] : []
  const hist = sim ? sim.hist.counts.map((c: number, i: number) => ({ x: (sim.hist.edges[i] + sim.hist.edges[i + 1]) / 2, c })) : []
  return (
    <Card title={<><Dice5 size={15} className="text-brand" />1,000,000 simulated futures</>}
      right={<div className="flex gap-2">
        <Segmented value={horizon} onChange={setHorizon} options={[{ value: '5', label: '1W' }, { value: '10', label: '2W' }, { value: '20', label: '1M' }]} />
        <Segmented value={drift} onChange={setDrift} options={[{ value: 'none', label: 'No edge' }, { value: 'historical', label: 'Past trend' }]} />
      </div>}>
      {!plan.qty ? <Empty title="One share costs more than your budget" /> : !sim ? (
        <div className="flex h-[210px] items-center justify-center text-mute gap-2"><Loader2 className="animate-spin" size={16} />Running a million scenarios…</div>
      ) : (
        <div className={`grid grid-cols-1 md:grid-cols-[180px_1fr] gap-4 transition ${busy ? 'opacity-50' : ''}`}>
          <div className="relative h-[180px]">
            <ResponsiveContainer>
              <PieChart>
                <Pie data={pie} dataKey="v" innerRadius={58} outerRadius={80} stroke="none" startAngle={90} endAngle={-270}>
                  {pie.map((p) => <Cell key={p.name} fill={p.c} />)}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <div className="num text-[26px] font-bold text-up">{Math.round(sim.p_target * 100)}%</div>
              <div className="text-[11px] text-mute">reach target</div>
            </div>
          </div>
          <div>
            <div className="grid grid-cols-3 gap-3">
              <Stat label="Stop first" value={`${Math.round(sim.p_stop * 100)}%`} valueClass="text-down" />
              <Stat label="End in profit" value={`${Math.round(sim.p_profit * 100)}%`} />
              <Stat label="Avg result" value={signedRs(sim.ev)} valueClass={tone(sim.ev)} tip="Average profit or loss per trade across all million paths, after charges. Under 'No edge' this is close to minus the charges by design: it shows what charges cost you when the stock has no real tendency up or down." />
            </div>
            <div className="mt-3 h-[110px]">
              <ResponsiveContainer>
                <BarChart data={hist} margin={{ top: 4, right: 0, left: 0, bottom: 0 }} barCategoryGap={1}>
                  <XAxis dataKey="x" tickFormatter={(v) => '₹' + Math.round(v)} tick={{ fill: '#5b6576', fontSize: 10 }} axisLine={false} tickLine={false} interval={11} />
                  <YAxis hide />
                  <ReferenceLine x={hist.reduce((b: Any, h: Any) => (Math.abs(h.x) < Math.abs(b.x) ? h : b), hist[0])?.x} stroke="#3b4556" />
                  <Tooltip cursor={{ fill: 'rgba(255,255,255,.04)' }} contentStyle={{ background: '#151a23', border: '1px solid #1f2733', borderRadius: 8, fontSize: 12 }}
                    formatter={(v: Any) => [(v / sim.n_paths * 100).toFixed(1) + '% of paths', '']} labelFormatter={(v: Any) => "Profit ≈ " + signedRs(Number(v))} />
                  <Bar dataKey="c" radius={[2, 2, 0, 0]}>
                    {hist.map((h: Any, i: number) => <Cell key={i} fill={h.x >= 0 ? '#22c55e' : '#f43f5e'} fillOpacity={0.75} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="text-[11.5px] text-dim">Profit/loss spread across all paths. Built by replaying this stock's real daily moves from the last year in random order: a model of what could happen, not a forecast.</div>
          </div>
        </div>
      )}
    </Card>
  )
}

export function BacktestCard({ bt }: { bt: Any }) {
  const eq = (bt.trades as Any[]).reduce((acc: Any[], t: Any) => { acc.push({ d: t.sell_date, v: (acc.at(-1)?.v || 0) + t.pnl }); return acc }, [{ d: 'start', v: 0 }])
  const total = bt.total_pnl
  return (
    <Card title={<><History size={15} className="text-brand" />Has this rule worked on this stock?</>}
      right={<Tip text="We replayed the exact same buy-zone / stop / target rule on this stock over the past year, one trade at a time, using only the data available on each day. Charges included." />}>
      {!bt.n ? <Empty title="No past trades triggered">The rule didn't find a setup on this stock in the past year.</Empty> : <>
        <div className="grid grid-cols-4 gap-3">
          <Stat label="Trades" value={bt.n} sub={`${bt.targets} hit target`} />
          <Stat label="Win rate" value={`${Math.round(bt.win_rate)}%`} />
          <Stat label="Avg / trade" value={signedRs(bt.avg_pnl)} valueClass={tone(bt.avg_pnl)} />
          <Stat label="Total" value={signedRs(total)} valueClass={tone(total)} />
        </div>
        <div className="mt-3 h-[120px]">
          <ResponsiveContainer>
            <AreaChart data={eq} margin={{ top: 4, right: 4, left: 4, bottom: 0 }}>
              <defs><linearGradient id="eqg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={total >= 0 ? '#22c55e' : '#f43f5e'} stopOpacity=".35" /><stop offset="1" stopColor={total >= 0 ? '#22c55e' : '#f43f5e'} stopOpacity="0" /></linearGradient></defs>
              <XAxis dataKey="d" hide /><YAxis hide domain={['dataMin', 'dataMax']} />
              <ReferenceLine y={0} stroke="#3b4556" strokeDasharray="3 3" />
              <Tooltip contentStyle={{ background: '#151a23', border: '1px solid #1f2733', borderRadius: 8, fontSize: 12 }} formatter={(v: Any) => [signedRs(v), 'Running total']} />
              <Area dataKey="v" type="monotone" stroke={total >= 0 ? '#22c55e' : '#f43f5e'} strokeWidth={2} fill="url(#eqg)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <div className="text-[11.5px] text-dim">Running profit with a ₹2,000-sized position. {bt.n < 6 ? 'Few trades, so treat this as a weak signal.' : 'Past results don\'t guarantee future ones.'}</div>
      </>}
    </Card>
  )
}

function RsiGauge({ v }: { v: number }) {
  const a = Math.PI * (1 - Math.min(100, Math.max(0, v)) / 100)
  const x = 60 + 46 * Math.cos(a), y = 58 - 46 * Math.sin(a)
  const c = v >= 70 ? '#f43f5e' : v <= 30 ? '#22c55e' : '#f59e0b'
  return (
    <svg viewBox="0 0 120 66" className="w-full max-w-[150px]">
      <path d="M14 58 A46 46 0 0 1 106 58" fill="none" stroke="rgba(255,255,255,.07)" strokeWidth="9" strokeLinecap="round" />
      <path d="M14 58 A46 46 0 0 1 37 18.2" fill="none" stroke="#22c55e55" strokeWidth="9" />
      <path d="M83 18.2 A46 46 0 0 1 106 58" fill="none" stroke="#f43f5e55" strokeWidth="9" />
      <circle cx={x} cy={y} r="6" fill={c} stroke="#0a0d12" strokeWidth="2" />
      <text x="60" y="54" textAnchor="middle" className="num" fill="#e7ebf2" fontSize="18" fontWeight="700">{Math.round(v)}</text>
    </svg>
  )
}

export function VitalsCard({ ind, price }: { ind: Any; price: number }) {
  const pos = ind.high52 > ind.low52 ? ((price - ind.low52) / (ind.high52 - ind.low52)) * 100 : 50
  const trendUp = ind.sma50 && ind.sma200 && price > ind.sma50 && ind.sma50 > ind.sma200
  return (
    <Card title={<><Gauge size={15} className="text-brand" />Health check</>}>
      <div className="grid grid-cols-[130px_1fr] gap-4 items-center">
        <div className="text-center">
          <RsiGauge v={ind.rsi14 ?? 50} />
          <div className="text-[11.5px] text-mute -mt-1 flex items-center justify-center gap-1">Momentum (RSI) <Tip text="RSI runs 0 to 100. Above 70 the stock has run up fast (often pauses). Below 30 it has fallen fast. 40–60 is calm." /></div>
        </div>
        <div className="space-y-3">
          <div>
            <div className="flex justify-between text-[11.5px] text-mute"><span>52-week low {rs0(ind.low52)}</span><span>high {rs0(ind.high52)}</span></div>
            <div className="relative mt-1.5 h-1.5 rounded-full bg-gradient-to-r from-down/50 via-warn/40 to-up/50">
              <div className="absolute -top-1 h-3.5 w-1 rounded bg-ink" style={{ left: `calc(${pos}% - 2px)` }} />
            </div>
          </div>
          <div className="flex items-center gap-2 text-[13px]">
            <Badge tone={trendUp ? 'green' : 'orange'}>{trendUp ? 'Uptrend' : 'No clear uptrend'}</Badge>
            <span className="text-mute text-[12px]">50-day avg {rs0(ind.sma50)} · 200-day {rs0(ind.sma200)}</span>
          </div>
        </div>
      </div>
      <div className="mt-4 grid grid-cols-4 gap-2">
        {[['1M', ind.ret_1m], ['3M', ind.ret_3m], ['1Y', ind.ret_1y]].map(([k, f]) => [k, f == null ? null : f * 100]).map(([k, v]) => (
          <div key={k as string} className="rounded-lg bg-white/[.03] p-2 ring-1 ring-line text-center">
            <div className="label">{k}</div><div className={`num text-[14px] font-semibold ${tone(v as number)}`}>{pct(v as number)}</div>
          </div>
        ))}
        <div className="rounded-lg bg-white/[.03] p-2 ring-1 ring-line text-center">
          <div className="label">Volume</div><div className="num text-[14px] font-semibold">{ind.volume_vs_20d ? ind.volume_vs_20d.toFixed(1) + '×' : '–'}</div>
        </div>
      </div>
    </Card>
  )
}

export function NewsCard({ news }: { news: Any[] }) {
  return (
    <Card title={<><Newspaper size={15} className="text-brand" />Latest news</>}>
      {!news.length ? <Empty title="No recent headlines found" /> : (
        <ul className="divide-y divide-line -mx-1">
          {news.slice(0, 8).map((n) => (
            <li key={n.url}><a href={n.url} target="_blank" rel="noreferrer" className="block rounded-md px-1 py-2.5 hover:bg-white/[.03]">
              <div className="text-[13px] leading-snug text-ink/90">{n.title}</div>
              <div className="mt-0.5 text-[11.5px] text-dim">{[n.source, n.date].filter(Boolean).join(' · ')}</div>
            </a></li>
          ))}
        </ul>
      )}
    </Card>
  )
}

export function FundamentalsCard({ profile }: { profile: Any }) {
  const f = profile.fundamentals || []
  return (
    <Card title={<><Building2 size={15} className="text-brand" />Company numbers</>}>
      {!f.length ? <Empty title="Not available">Yahoo didn't return company numbers for this stock right now.</Empty> : (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
          {f.map((x: Any) => (
            <div key={x.metric} className="rounded-lg bg-white/[.03] px-3 py-2 ring-1 ring-line">
              <div className="text-[11px] text-mute truncate">{x.metric}</div>
              <div className="num text-[14px] font-semibold truncate">{x.value}</div>
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}
