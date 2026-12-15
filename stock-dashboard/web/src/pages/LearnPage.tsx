import { BookOpen, Receipt, Shield, Target, TrendingUp, Dice5 } from 'lucide-react'
import type { Any } from '../lib/api'
import { Card } from '../components/ui'

const STEPS = [
  [TrendingUp, 'Is the trend up?', 'Buy stocks already going up: price above its 50-day average, and the 50-day above the 200-day.'],
  [Target, 'Wait for the buy zone', 'Buy near support, where the price bounced before. That keeps the stop-loss close.'],
  [Shield, 'Always set a stop-loss', 'Decide where you are wrong before you buy. Put it in Groww as a GTT stop-loss right away.'],
  [Dice5, 'Check the odds', 'The simulation shows how often the target comes before the stop. Under 35% is a long shot.'],
]
// approx. Groww charges for a ₹2,000 delivery round trip
const CH = [['Brokerage (2 × ₹5)', 10], ['DP charge on sell', 20], ['STT 0.1% × 2', 4], ['GST 18%', 5.4], ['Exchange + stamp + SEBI', 0.5]] as const

export default function LearnPage({ glossary }: { glossary: Any[] }) {
  const total = CH.reduce((s, c) => s + c[1], 0)
  return (
    <div className="space-y-5">
      <div><h1 className="text-[26px] font-bold tracking-tight">Learn the basics</h1><p className="text-[13.5px] text-mute">Four habits behind every plan in this app.</p></div>
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {STEPS.map(([I, t, s]: Any, i) => (
          <Card key={t}><div className="pt-0.5"><div className="flex items-center gap-2"><span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand/15 text-brand"><I size={16} /></span><span className="num text-[11px] text-dim">STEP {i + 1}</span></div>
            <div className="mt-3 text-[15px] font-semibold">{t}</div><p className="mt-1 text-[13px] text-mute leading-snug">{s}</p></div></Card>
        ))}
      </div>
      <Card title={<><Receipt size={15} className="text-brand" />Why small trades are hard: charges on ₹2,000</>}>
        <div className="flex h-8 overflow-hidden rounded-lg">
          {CH.map(([k, v], i) => <div key={k} title={`${k}: ₹${v}`} style={{ width: `${(v / total) * 100}%`, background: ['#3b82f6', '#f43f5e', '#f59e0b', '#a855f7', '#64748b'][i] }} />)}
        </div>
        <div className="mt-3 grid grid-cols-2 md:grid-cols-5 gap-2 text-[12.5px]">
          {CH.map(([k, v], i) => <div key={k} className="flex items-center gap-2"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: ['#3b82f6', '#f43f5e', '#f59e0b', '#a855f7', '#64748b'][i] }} /><span className="text-mute">{k}</span><span className="num ml-auto font-semibold">₹{v}</span></div>)}
        </div>
        <p className="mt-3 text-[13px] text-ink/80">About <b>₹{Math.round(total)}</b> per buy-and-sell, roughly <b>2%</b> of ₹2,000. The stock has to rise 2% just for you to break even, which is why the app only suggests trades whose target is far enough away.</p>
      </Card>
      <Card title={<><BookOpen size={15} className="text-brand" />Glossary</>}>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
          {glossary.map(([t, d]: Any) => <div key={t} className="rounded-lg bg-white/[.03] p-3 ring-1 ring-line"><div className="text-[13.5px] font-semibold">{t}</div><div className="mt-0.5 text-[12.5px] text-mute leading-snug">{d}</div></div>)}
        </div>
      </Card>
    </div>
  )
}
