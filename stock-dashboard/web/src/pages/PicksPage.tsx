import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Sparkles, RefreshCw, Filter, History, Target, ShieldAlert, Info, Search } from 'lucide-react'
import { api, type Any } from '../lib/api'
import { rs, signedRs, tone, pct } from '../lib/format'
import { Badge, Card, Empty, Meter, Spark } from '../components/ui'

const TONE: Record<string, string> = { green: 'green', orange: 'orange', red: 'red' }

function PickCard({ p, rank, near = false }: { p: Any; rank: number; near?: boolean }) {
  const nav = useNavigate()
  return (
    <button onClick={() => nav(`/stock/${p.symbol}`)} className="card text-left p-4 hover:border-dim transition group fade-in">
      <div className="flex items-start justify-between">
        <div>
          <div className="flex items-center gap-2">{!near && <span className="num text-[11px] font-bold text-dim">#{rank}</span>}<span className="text-[17px] font-bold tracking-tight">{p.symbol}</span></div>
          <div className="num text-[13px] text-mute">{rs(p.price)} <span className={tone(p.ret_1m)}>{pct(p.ret_1m)} 1M</span></div>
        </div>
        <Badge tone={near ? 'gray' : TONE[p.tone]}>{near ? `${p.dist_to_entry_pct > 0 ? p.dist_to_entry_pct.toFixed(1) + '% above buy zone' : p.verdict}` : p.verdict}</Badge>
      </div>
      <div className="mt-2"><Spark data={p.spark} w={260} h={44} /></div>
      <div className="mt-3 grid grid-cols-3 gap-2 text-center">
        <div className="rounded-lg bg-brand/10 py-1.5"><div className="text-[10.5px] text-mute">Buy near</div><div className="num text-[13px] font-semibold text-brand">{rs(p.entry)}</div></div>
        <div className="rounded-lg bg-down/10 py-1.5"><div className="text-[10.5px] text-mute">Stop</div><div className="num text-[13px] font-semibold text-down">{rs(p.stop)}</div></div>
        <div className="rounded-lg bg-up/10 py-1.5"><div className="text-[10.5px] text-mute">Target</div><div className="num text-[13px] font-semibold text-up">{rs(p.target)}</div></div>
      </div>
      <div className="mt-3 border-t border-line pt-3">
        <div className="flex items-center justify-between text-[12px]"><span className="text-mute">Past year with this rule</span><span className="num font-semibold">{p.bt_n} trades</span></div>
        <div className="mt-1.5 flex items-center gap-2">
          <div className="flex-1"><Meter value={p.bt_win_rate || 0} color="#22c55e" /></div>
          <span className="num text-[12px] w-10 text-right">{Math.round(p.bt_win_rate || 0)}%</span>
        </div>
        <div className="mt-1.5 flex justify-between text-[12px]"><span className="text-mute">Avg per trade after charges</span><span className={`num font-semibold ${tone(p.bt_avg_pnl)}`}>{signedRs(p.bt_avg_pnl)}</span></div>
        <div className="mt-1 flex justify-between text-[12px]"><span className="text-mute">This trade: win / lose</span><span className="num"><span className="text-up">{signedRs(p.reward_rs)}</span> / <span className="text-down">{signedRs(-p.risk_rs)}</span></span></div>
      </div>
    </button>
  )
}

export default function PicksPage({ budget }: { budget: number }) {
  const nav = useNavigate()
  const [state, setState] = useState<Any>(null)
  const [q, setQ] = useState('')
  const [sort, setSort] = useState<{ k: string; dir: number }>({ k: 'score', dir: -1 })
  const timer = useRef<number | undefined>(undefined)

  const load = () => api.picks().then((s) => {
    setState(s)
    if (s.status.running) timer.current = window.setTimeout(load, 1500)
  })
  useEffect(() => { load(); return () => clearTimeout(timer.current) }, [])
  const scan = () => api.scan(budget).then(() => { clearTimeout(timer.current); load() })

  const st = state?.status, res = state?.result
  const rows = useMemo(() => {
    const all: Any[] = res?.all || []
    return all.filter((r) => r.symbol.includes(q.toUpperCase())).sort((a, b) => ((a[sort.k] ?? -1e9) > (b[sort.k] ?? -1e9) ? 1 : -1) * sort.dir)
  }, [res, q, sort])
  const th = (k: string, label: string, right = true) => (
    <th onClick={() => setSort({ k, dir: sort.k === k ? -sort.dir : -1 })} className={`cursor-pointer select-none px-3 py-2 font-semibold label ${right ? 'text-right' : 'text-left'} hover:text-ink`}>{label}{sort.k === k ? (sort.dir < 0 ? ' ↓' : ' ↑') : ''}</th>
  )

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-4">
        <div>
          <h1 className="text-[26px] font-bold tracking-tight flex items-center gap-2"><Sparkles className="text-warn" />Stock picks</h1>
          <p className="text-[13.5px] text-mute max-w-2xl">Scans hundreds of NSE stocks and keeps only the ones where our buy-zone rule has <b className="text-ink">made money after charges</b> on that stock in the past year, and a fresh setup is close to today's price.</p>
        </div>
        <button onClick={scan} disabled={st?.running} className="ml-auto flex items-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-[13.5px] font-semibold text-white hover:bg-brand/90 disabled:opacity-50">
          <RefreshCw size={16} className={st?.running ? 'animate-spin' : ''} />{st?.running ? 'Scanning…' : res ? 'Scan again' : 'Scan the market'}
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        {[
          [Filter, 'Not in a downtrend', 'Price above its long-term averages or close to it'],
          [Target, 'Setup near today', 'Buy zone within 5% of the current price'],
          [History, 'Rule worked here', 'At least 4 past trades, profit after charges, wins ≥ 1.2× losses'],
          [ShieldAlert, 'Risk known upfront', 'Every pick comes with a stop-loss and the ₹ you could lose'],
        ].map(([I, t, s]: Any) => (
          <div key={t} className="card p-3.5 flex gap-3"><I size={18} className="text-brand shrink-0 mt-0.5" /><div><div className="text-[13px] font-semibold">{t}</div><div className="text-[12px] text-mute">{s}</div></div></div>
        ))}
      </div>

      {st?.running && (
        <Card><div className="py-2">
          <div className="flex justify-between text-[13px]"><span>Scanning {st.universe || 'stocks'}…</span><span className="num text-mute">{st.done}/{st.total || '…'}</span></div>
          <div className="mt-2"><Meter value={st.done} max={st.total || 1} color="#3b82f6" /></div>
          <div className="mt-2 text-[12px] text-dim">Downloads 2 years of prices for each stock and replays the rule. Takes a few minutes for 500 stocks.</div>
        </div></Card>
      )}
      {st?.error && <Card><div className="text-down text-[13px]">Scan failed: {st.error}</div></Card>}

      {!res && !st?.running && <Card><Empty icon={<Sparkles size={28} />} title="No scan yet">Press “Scan the market”. It checks the Nifty 500 and takes a few minutes the first time.</Empty></Card>}

      {res && (
        <>
          {Math.round(res.budget) !== Math.round(budget) && (
            <div className="flex items-center gap-3 rounded-xl bg-brand/[.08] p-3.5 text-[13px] ring-1 ring-brand/30">
              <Info size={16} className="text-brand shrink-0" />
              <span>This scan used a <b>{rs(res.budget, 0)}</b> budget, but yours is now <b>{rs(budget, 0)}</b>. Charges weigh more on smaller trades, so the picks can change.</span>
              <button onClick={scan} disabled={st?.running} className="ml-auto shrink-0 rounded-lg bg-brand px-3 py-1.5 text-[12.5px] font-semibold text-white disabled:opacity-50">Scan with {rs(budget, 0)}</button>
            </div>
          )}
          <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-[12.5px] text-mute">
            <span>Last scan: <b className="text-ink">{res.when}</b></span><span>{res.universe}</span><span>{res.scanned} analysed</span><span>Budget {rs(res.budget, 0)}</span>
          </div>
          {res.picks.length ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-4">
              {res.picks.map((p: Any, i: number) => <PickCard key={p.symbol} p={p} rank={i + 1} />)}
            </div>
          ) : (
            <Card><Empty icon={<ShieldAlert size={28} />} title="Nothing passes every filter today">That's the system protecting you: no stock has both a ready setup and a profitable track record with this rule right now. Below are the ones to watch. Scan again after a few sessions.</Empty></Card>
          )}
          {!!res.near?.length && (
            <div>
              <h2 className="mb-1 text-[15px] font-semibold">Watchlist: worked before, not ready today</h2>
              <p className="mb-3 text-[12.5px] text-mute">The rule made money on these over the past year, but today's setup misses a filter (still in a downtrend, the buy zone is too far away, or the reward is too small after charges). Open one to see which.</p>
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-4 opacity-90">
                {res.near.map((p: Any, i: number) => <PickCard key={p.symbol} p={p} rank={i + 1} near />)}
              </div>
            </div>
          )}
          <div className="flex gap-2 rounded-xl bg-warn/[.07] p-3.5 text-[12.5px] text-ink/80 ring-1 ring-warn/25">
            <Info size={16} className="text-warn shrink-0 mt-0.5" />
            <span>Picks are ranked by how the rule did in the past, which doesn't guarantee the future. With ₹{Math.round(res.budget).toLocaleString('en-IN')}, charges are about ₹40 a round trip (~2%), so small moves lose money. Only put in what you can afford to lose, and always place the stop-loss.</span>
          </div>

          <Card title="Every stock scanned" right={<div className="flex items-center gap-2 rounded-lg bg-white/[.04] px-2.5 ring-1 ring-line"><Search size={14} className="text-dim" /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter" className="h-8 w-32 bg-transparent text-[13px] outline-none" /></div>} pad={false}>
            <div className="max-h-[520px] overflow-auto">
              <table className="w-full text-[13px]">
                <thead className="sticky top-0 bg-panel2 z-10"><tr className="border-b border-line">
                  {th('symbol', 'Stock', false)}<th className="label px-3 text-left">Trend</th>{th('price', 'Price')}{th('verdict', 'Verdict', false)}{th('dist_to_entry_pct', 'To buy zone')}{th('bt_n', 'Past trades')}{th('bt_win_rate', 'Win %')}{th('bt_avg_pnl', 'Avg ₹/trade')}{th('ret_3m', '3M')}{th('score', 'Score')}
                </tr></thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.symbol} onClick={() => nav(`/stock/${r.symbol}`)} className="border-b border-line/60 hover:bg-white/[.03] cursor-pointer">
                      <td className="px-3 py-2 font-semibold">{r.symbol}{r.is_pick && <Sparkles size={12} className="inline ml-1 text-warn" />}</td>
                      <td className="px-3 py-1"><Spark data={r.spark.slice(-60)} w={80} h={22} /></td>
                      <td className="num px-3 text-right">{rs(r.price)}</td>
                      <td className="px-3"><Badge tone={TONE[r.tone]}>{r.verdict}</Badge></td>
                      <td className="num px-3 text-right">{pct(r.dist_to_entry_pct, 1, false)}</td>
                      <td className="num px-3 text-right">{r.bt_n}</td>
                      <td className="num px-3 text-right">{r.bt_win_rate == null ? '–' : Math.round(r.bt_win_rate) + '%'}</td>
                      <td className={`num px-3 text-right ${tone(r.bt_avg_pnl)}`}>{signedRs(r.bt_avg_pnl)}</td>
                      <td className={`num px-3 text-right ${tone(r.ret_3m)}`}>{pct(r.ret_3m)}</td>
                      <td className="num px-3 text-right text-mute">{r.score.toFixed(0)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
