import { useEffect, useRef, useState } from 'react'
import { Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Pause } from 'lucide-react'
import { api, type Any } from '../lib/api'
import { rs, signedRs, tone } from '../lib/format'
import { Badge, Card, Stat } from './ui'

const EVERY = 15_000

export default function LiveCard({ sym, budget, onClose }: { sym: string; budget: number; onClose: () => void }) {
  const [d, setD] = useState<Any>(null)
  const [err, setErr] = useState('')
  const [hist, setHist] = useState<{ t: string; p: number; price: number }[]>([])
  const [tick, setTick] = useState(0)
  const busy = useRef(false)

  useEffect(() => { setHist([]); setD(null) }, [sym, budget])
  useEffect(() => {
    let live = true
    const run = async () => {
      if (busy.current) return
      busy.current = true
      try {
        const x = await api.live(sym, budget)
        if (!live) return
        setD(x); setErr('')
        if (x.now_sim) setHist((h) => [...h.slice(-119), { t: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }), p: Math.round(x.now_sim.p_target * 1000) / 10, price: x.price }])
      } catch (e: Any) { if (live) setErr(e.message) } finally { busy.current = false }
    }
    run()
    const id = window.setInterval(() => { setTick((t) => t + 1); run() }, EVERY)
    return () => { live = false; clearInterval(id) }
  }, [sym, budget])

  const s = d?.now_sim, p = d?.plan
  const pts = d?.intraday?.points || []
  const lo = p ? Math.min(p.stop, ...pts.map((x: Any) => x.price)) : 0
  const hi = p ? Math.max(p.target, ...pts.map((x: Any) => x.price)) : 0
  return (
    <Card className="ring-1 ring-up/25"
      title={<><span className="relative flex h-2.5 w-2.5">{d?.market?.open && <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-up opacity-60" />}<span className={`relative inline-flex h-2.5 w-2.5 rounded-full ${d?.market?.open ? 'bg-up' : 'bg-dim'}`} /></span>
        Live: if you buy {sym} right now</>}
      right={<div className="flex items-center gap-2"><span className="text-[11.5px] text-dim num">{d ? `Price at ${d.intraday.time} · checked ${d.market.now}` : 'Loading…'}</span>
        <button onClick={onClose} className="flex items-center gap-1 rounded-md px-2 py-1 text-[12px] text-mute ring-1 ring-line hover:text-ink"><Pause size={12} />Stop</button></div>}>
      {err && <div className="text-[13px] text-down">{err}</div>}
      {d && (
        <div className="grid grid-cols-1 lg:grid-cols-[1.3fr_1fr_1fr] gap-5">
          <div>
            <div className="flex items-baseline gap-3"><span className="num text-[24px] font-bold">{rs(d.price)}</span><Badge tone={d.verdict.tone}>{d.verdict.label}</Badge></div>
            <div className="h-[130px] mt-1">
              <ResponsiveContainer>
                <LineChart data={pts} margin={{ top: 6, right: 40, left: 0, bottom: 0 }}>
                  <XAxis dataKey="t" tick={{ fill: '#5b6576', fontSize: 10 }} axisLine={false} tickLine={false} minTickGap={40} />
                  <YAxis domain={[lo * 0.998, hi * 1.002]} hide />
                  <ReferenceLine y={p.target} stroke="#22c55e" strokeDasharray="4 3" label={{ value: 'Target', fill: '#22c55e', fontSize: 10, position: 'right' }} />
                  <ReferenceLine y={p.stop} stroke="#f43f5e" strokeDasharray="4 3" label={{ value: 'Stop', fill: '#f43f5e', fontSize: 10, position: 'right' }} />
                  <Tooltip contentStyle={{ background: '#151a23', border: '1px solid #1f2733', borderRadius: 8, fontSize: 12 }} formatter={(v: Any) => [rs(v), 'Price']} />
                  <Line dataKey="price" dot={false} stroke="#e7ebf2" strokeWidth={1.6} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <div className="text-[11.5px] text-dim">{d.market.note} Yahoo's NSE prices can lag a few minutes.</div>
          </div>
          <div className="space-y-3">
            {s ? <>
              <div className="flex items-end gap-3">
                <div className="num text-[34px] font-bold leading-none text-up">{Math.round(s.p_target * 100)}%</div>
                <div className="text-[12px] text-mute pb-1">chance it reaches {rs(p.target)} before {rs(p.stop)}<br />in the next 2 weeks</div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Stat label="Stop first" value={`${Math.round(s.p_stop * 100)}%`} valueClass="text-down" />
                <Stat label="Avg result" value={signedRs(s.ev)} valueClass={tone(s.ev)} tip="Average over 1,000,000 fresh scenarios from the current price, after charges." />
                <Stat label="Shares" value={d.qty_now} sub={rs(d.qty_now * d.price, 0)} />
                <Stat label="Paths" value="1M" sub={`re-run every ${EVERY / 1000}s`} />
              </div>
            </> : <div className="text-[13px] text-mute">{d.now_note}</div>}
          </div>
          <div>
            <div className="label">Chance of target, this session</div>
            <div className="h-[150px] mt-1">
              {hist.length > 1 ? (
                <ResponsiveContainer>
                  <LineChart data={hist} margin={{ top: 6, right: 4, left: -18, bottom: 0 }}>
                    <XAxis dataKey="t" tick={{ fill: '#5b6576', fontSize: 10 }} axisLine={false} tickLine={false} minTickGap={50} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#5b6576', fontSize: 10 }} axisLine={false} tickLine={false} unit="%" />
                    <Tooltip contentStyle={{ background: '#151a23', border: '1px solid #1f2733', borderRadius: 8, fontSize: 12 }} formatter={(v: Any, k: Any) => [k === 'p' ? v + '%' : rs(v), k === 'p' ? 'Chance' : 'Price']} />
                    <Line dataKey="p" dot={false} stroke="#22c55e" strokeWidth={2} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              ) : <div className="flex h-full items-center justify-center text-[12px] text-dim text-center px-4">Builds up as the price updates (every {EVERY / 1000}s). Update #{tick + 1}.</div>}
            </div>
          </div>
        </div>
      )}
    </Card>
  )
}
