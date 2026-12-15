import { useEffect, useState } from 'react'
import { Bar, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis, Scatter } from 'recharts'
import { ShieldCheck, Loader2, CheckCircle2, XCircle, MinusCircle, AlertTriangle } from 'lucide-react'
import { api, type Any } from '../lib/api'
import { rs } from '../lib/format'
import { Card, Meter, Tip } from './ui'

const GRADE: Record<string, string> = { A: '#22c55e', B: '#84cc16', C: '#f59e0b', D: '#f43f5e' }

export default function AccuracyCard({ sym }: { sym: string }) {
  const [d, setD] = useState<Any>(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    let live = true
    setD(null); setErr('')
    api.accuracy(sym).then((x) => live && setD(x)).catch((e) => live && setErr(e.message))
    return () => { live = false }
  }, [sym])

  if (err) return <Card title="How accurate are the simulations?"><div className="text-[13px] text-mute">{err}</div></Card>
  if (!d) return (
    <Card title={<><ShieldCheck size={15} className="text-brand" />How accurate are the simulations on {sym}?</>}>
      <div className="flex h-[200px] items-center justify-center gap-2 text-mute text-[13px]"><Loader2 className="animate-spin" size={16} />Replaying the past year: predicting at each date, then checking what really happened…</div>
    </Card>
  )
  const s = d.default
  const cal = [{ x: 0, ideal: 0 }, ...s.bins.map((b: Any) => ({ x: (b.from + b.to) / 2, predicted: b.predicted, actual: b.actual, n: b.n, ideal: (b.from + b.to) / 2 })), { x: 100, ideal: 100 }]
  const hist = d.history.slice(-10).reverse()
  return (
    <Card title={<><ShieldCheck size={15} className="text-brand" />How accurate are the simulations on {sym}?</>}
      right={<Tip text={`At ${d.tests} past dates the model saw only the prices up to that day, predicted the odds and a price range ${d.horizon} sessions ahead, and we checked what actually happened. ${(d.total_paths / 1e6).toFixed(1)} million simulated paths in total. Tests overlap in time, so treat the scores as rough.`} />}>
      <div className="grid grid-cols-1 xl:grid-cols-[220px_1fr_1fr] gap-5">
        <div>
          <div className="flex items-center gap-4">
            <div className="flex h-20 w-20 items-center justify-center rounded-2xl text-[40px] font-black" style={{ background: GRADE[s.grade] + '22', color: GRADE[s.grade], boxShadow: `inset 0 0 0 1px ${GRADE[s.grade]}55` }}>{s.grade}</div>
            <div><div className="num text-[26px] font-bold">{Math.round(s.accuracy)}<span className="text-[14px] text-mute">/100</span></div><div className="text-[12px] text-mute">accuracy score</div></div>
          </div>
          <div className="mt-4 space-y-3 text-[12.5px]">
            <div>
              <div className="flex justify-between"><span className="text-mute">It said (avg)</span><span className="num font-semibold">{s.predicted_avg}%</span></div>
              <div className="flex justify-between"><span className="text-mute">It really happened</span><span className="num font-semibold">{s.actual_rate}%</span></div>
            </div>
            <div>
              <div className="flex justify-between"><span className="text-mute">90% range caught the price</span><span className="num font-semibold">{Math.round(s.range90_hit)}%</span></div>
              <Meter value={s.range90_hit} color={Math.abs(s.range90_hit - 90) <= 6 ? '#22c55e' : '#f59e0b'} />
            </div>
            <div>
              <div className="flex justify-between"><span className="text-mute">50% range caught the price</span><span className="num font-semibold">{Math.round(s.range50_hit)}%</span></div>
              <Meter value={s.range50_hit} color={Math.abs(s.range50_hit - 50) <= 8 ? '#22c55e' : '#f59e0b'} />
            </div>
            <div className="text-[11.5px] text-dim">{d.tests} tests · {(d.total_paths / 1e6).toFixed(1)}M simulated paths</div>
          </div>
        </div>

        <div>
          <div className="label flex items-center gap-1">When it said X%, how often did it happen? <Tip text="Each bar is a group of past predictions. A perfect model's bars would sit on the dotted line: when it said 30%, the target was hit 30% of the time." /></div>
          <div className="h-[200px] mt-2">
            <ResponsiveContainer>
              <ComposedChart data={cal} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                <CartesianGrid stroke="rgba(255,255,255,.04)" vertical={false} />
                <XAxis dataKey="x" type="number" domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} unit="%" tick={{ fill: '#5b6576', fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} unit="%" tick={{ fill: '#5b6576', fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ background: '#151a23', border: '1px solid #1f2733', borderRadius: 8, fontSize: 12 }}
                  formatter={(v: Any, k: Any) => [v + '%', k === 'actual' ? 'Really happened' : k === 'predicted' ? 'It said' : 'Perfect']} labelFormatter={() => ''} />
                <Line dataKey="ideal" stroke="#5b6576" strokeDasharray="4 4" dot={false} isAnimationActive={false} />
                <Bar dataKey="actual" fill="#3b82f6" fillOpacity={0.8} barSize={18} radius={[3, 3, 0, 0]} />
                <Scatter dataKey="predicted" fill="#e7ebf2" />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <div className="flex gap-4 text-[11.5px] text-mute"><span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm bg-brand" />really happened</span><span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-full bg-ink" />it said</span><span>dotted = perfect</span></div>
        </div>

        <div>
          <div className="label">Its last 10 calls vs reality</div>
          <ul className="mt-2 divide-y divide-line/70">
            {hist.map((h: Any) => (
              <li key={h.date} className="flex items-center gap-2 py-1.5 text-[12.5px]">
                <span className="num w-[78px] text-dim">{h.date.slice(5)}</span>
                <span className="num w-[74px]">said <b>{h.said}%</b></span>
                {h.outcome === 1 ? <CheckCircle2 size={14} className="text-up" /> : h.outcome === -1 ? <XCircle size={14} className="text-down" /> : <MinusCircle size={14} className="text-mute" />}
                <span className="text-mute truncate">{h.outcome === 1 ? 'hit target' : h.outcome === -1 ? 'hit stop' : 'neither'}</span>
                <span className={`num ml-auto ${h.close_after >= h.lo90 && h.close_after <= h.hi90 ? 'text-mute' : 'text-warn'}`} title={`90% range ${rs(h.lo90)} to ${rs(h.hi90)}`}>{rs(h.close_after, 0)}{h.close_after >= h.lo90 && h.close_after <= h.hi90 ? '' : ' ⚠'}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 lg:grid-cols-2 gap-4 border-t border-line pt-4">
        <div>
          <div className="label mb-2">Where it's off on this stock</div>
          <ul className="space-y-1.5">{s.weak_spots.map((w: string) => <li key={w} className="flex gap-2 text-[12.5px] text-ink/85"><AlertTriangle size={14} className="text-warn shrink-0 mt-0.5" />{w}</li>)}</ul>
        </div>
        <div>
          <div className="label mb-2 flex items-center gap-1">Models we tested <Tip text="The app uses the top row's model everywhere. The others are shown so you can see how much the choice matters." /></div>
          <table className="w-full text-[12.5px]">
            <tbody>{d.models.map((m: Any) => (
              <tr key={m.model} className="border-b border-line/60">
                <td className="py-1.5 pr-2">{m.label}{m.model === d.default.model && <span className="ml-1.5 text-[10.5px] text-brand font-semibold">IN USE</span>}{m.model === d.best.model && <span className="ml-1.5 text-[10.5px] text-up font-semibold">BEST HERE</span>}</td>
                <td className="num py-1.5 text-right font-semibold" style={{ color: GRADE[m.grade] }}>{m.grade} {Math.round(m.accuracy)}</td>
              </tr>))}</tbody>
          </table>
        </div>
      </div>
    </Card>
  )
}
