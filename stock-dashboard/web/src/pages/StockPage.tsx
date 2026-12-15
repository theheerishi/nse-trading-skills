import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { AlertTriangle, NotebookPen, Radio, ExternalLink } from 'lucide-react'
import LiveCard from '../components/LiveCard'
import AccuracyCard from '../components/AccuracyCard'
import { CACT, DES, FA, NewsPanel, RV } from '../components/TerminalPanels'
import { FUNCS } from '../lib/commands'
import { api, type Any } from '../lib/api'
import { pct, rs, today } from '../lib/format'
import PriceChart from '../components/PriceChart'
import { Badge, Card, Segmented, Skeleton } from '../components/ui'
import { BacktestCard, FundamentalsCard, NewsCard, OddsCard, TicketCard, VerdictCard, VitalsCard } from '../components/StockPanels'

export default function StockPage({ budget, watchlist }: { budget: number; watchlist: string[] }) {
  const { symbol = watchlist[0] || 'BEL', fn: fnRaw = 'GP' } = useParams()
  const fn = fnRaw.toUpperCase()
  const nav = useNavigate()
  const [d, setD] = useState<Any>(null)
  const [err, setErr] = useState('')
  const [range, setRange] = useState('1Y')
  const [avg, setAvg] = useState(true)
  const [plan, setPlan] = useState(true)
  const [trades, setTrades] = useState(false)
  const [live, setLive] = useState(false)

  useEffect(() => {
    let live = true
    setErr(''); setD(null)
    api.stock(symbol, budget).then((x) => live && setD(x)).catch((e) => live && setErr(e.message))
    return () => { live = false }
  }, [symbol, budget])

  const toggle = (on: boolean, set: (b: boolean) => void, label: string) => (
    <button onClick={() => set(!on)} className={`rounded-md px-2.5 py-1 text-[12px] font-medium ring-1 transition ${on ? 'bg-brand/15 text-brand ring-brand/40' : 'text-mute ring-line hover:text-ink'}`}>{label}</button>
  )
  const addTrade = () => {
    sessionStorage.setItem('prefill', JSON.stringify({ symbol: d.ticker, buy_date: today(), buy_price: d.plan.entry, qty: d.plan.qty, stop: d.plan.stop, target: d.plan.target }))
    nav('/trades')
  }

  return (
    <div className="space-y-3">

      {err && <Card><div className="flex items-center gap-3 py-2 text-[14px]"><AlertTriangle className="text-warn" size={18} />{err}</div></Card>}
      {!d && !err && <div className="grid grid-cols-12 gap-4"><Skeleton className="col-span-12 h-16" /><Skeleton className="col-span-12 lg:col-span-8 h-[500px]" /><Skeleton className="col-span-12 lg:col-span-4 h-[500px]" /></div>}

      {d && (
        <>
          <div className="flex flex-wrap items-end gap-x-6 gap-y-2 fade-in">
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-[26px] font-bold tracking-tight">{d.ticker}</h1>
                <Badge>NSE</Badge>{d.profile.sector && <Badge tone="blue">{d.profile.sector}</Badge>}
              </div>
              <div className="text-[13px] text-mute">{d.profile.name}</div>
            </div>
            <div className="flex items-baseline gap-3">
              <div className="num text-[30px] font-bold tracking-tight">{rs(d.price)}</div>
              <div className={`num text-[14px] font-semibold ${d.change >= 0 ? 'text-up' : 'text-down'}`}>{d.change >= 0 ? '▲' : '▼'} {rs(Math.abs(d.change))} ({pct(d.change_pct, 2)})</div>
            </div>
            <div className="ml-auto flex items-center gap-3">
              <span className="text-[11.5px] text-dim">Updated {d.fetched}</span>
              <a href={`https://www.screener.in/company/${encodeURIComponent(d.ticker)}/consolidated/`} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 rounded-lg px-3 py-2 text-[13px] font-medium text-mute ring-1 ring-line hover:text-ink"><ExternalLink size={14} />Screener</a>
              <button onClick={() => setLive(!live)} className={`flex items-center gap-1.5 rounded-lg px-3 py-2 text-[13px] font-semibold ring-1 ${live ? 'bg-up/15 text-up ring-up/40' : 'text-ink ring-line hover:bg-white/5'}`}><Radio size={15} />{live ? 'Live on' : 'Go live'}</button>
              <button onClick={addTrade} disabled={!d.plan.qty} className="flex items-center gap-1.5 rounded-lg bg-brand px-3 py-2 text-[13px] font-semibold text-white hover:bg-brand/90 disabled:opacity-40"><NotebookPen size={15} />Track this trade</button>
            </div>
          </div>

          <div className="flex flex-wrap gap-1 border-b border-line">
            {FUNCS.map((f, i) => (
              <button key={f.code} onClick={() => nav(`/stock/${d.ticker}/${f.code}`)} title={`${f.desc} (Alt+${i + 1})`}
                className={`-mb-px flex items-center gap-1.5 border-b-2 px-3 py-2 text-[12.5px] ${fn === f.code ? 'border-amber text-amber' : 'border-transparent text-mute hover:text-ink'}`}>
                <span className="font-mono text-[10.5px] font-bold">{f.code}</span><span>{f.name}</span>
              </button>
            ))}
          </div>

          {live && <LiveCard sym={d.ticker} budget={budget} onClose={() => setLive(false)} />}
          {fn === 'DES' && <DES sym={d.ticker} price={d.price} />}
          {fn === 'FA' && <FA sym={d.ticker} />}
          {fn === 'RV' && <RV sym={d.ticker} />}
          {fn === 'CACT' && <CACT sym={d.ticker} />}
          {fn === 'N' && <NewsPanel news={d.news} name={d.profile.name} />}
          {fn === 'ACC' && <AccuracyCard sym={d.ticker} />}
          {fn === 'GP' && (

          <div className="grid grid-cols-12 gap-3">
            <Card className="col-span-12 lg:col-span-8" pad={false}
              title="Price chart" right={<div className="flex flex-wrap items-center gap-2">
                {toggle(avg, setAvg, 'Averages')}{toggle(plan, setPlan, 'Plan lines')}{toggle(trades, setTrades, 'Past trades')}
                <Segmented value={range} onChange={setRange} options={['3M', '6M', '1Y', '2Y'].map((v) => ({ value: v, label: v }))} />
              </div>}>
              <div className="px-2 pb-2"><PriceChart data={d} range={range} showAvg={avg} showPlan={plan} showTrades={trades} height={typeof window !== "undefined" && window.innerWidth < 768 ? 360 : 600} /></div>
              <div className="flex flex-wrap gap-4 px-4 pb-3 text-[11.5px] text-mute">
                {avg && <><span className="flex items-center gap-1.5"><i className="h-0.5 w-4 bg-[#60a5fa]" />50-day average</span><span className="flex items-center gap-1.5"><i className="h-0.5 w-4 bg-[#f59e0b]" />200-day average</span></>}
                {plan && <><span className="flex items-center gap-1.5"><i className="h-0.5 w-4 bg-up" />Target</span><span className="flex items-center gap-1.5"><i className="h-0.5 w-4 bg-brand" />Buy</span><span className="flex items-center gap-1.5"><i className="h-0.5 w-4 bg-down" />Stop-loss</span></>}
                {trades && <span>B = rule's past buys, numbers = ₹ result</span>}
              </div>
            </Card>
            <div className="col-span-12 lg:col-span-4 space-y-3">
              <VerdictCard v={d.verdict} />
              <TicketCard plan={d.plan} price={d.price} />
            </div>

            <div className="col-span-12 xl:col-span-7"><OddsCard sym={d.ticker} plan={d.plan} /></div>
            <div className="col-span-12 xl:col-span-5"><BacktestCard bt={d.backtest} /></div>
            <div className="col-span-12"><AccuracyCard sym={d.ticker} /></div>

            <div className="col-span-12 lg:col-span-5"><VitalsCard ind={d.indicators} price={d.price} /></div>
            <div className="col-span-12 lg:col-span-7"><NewsCard news={d.news} /></div>
            <div className="col-span-12"><FundamentalsCard profile={d.profile} /></div>
          </div>
          )}
          <div className="src">Prices: Yahoo Finance daily candles, last updated {d.fetched}; intraday quotes ~15 min delayed. Plan, odds and backtest are model outputs, not advice.</div>
        </>
      )}
    </div>
  )
}
