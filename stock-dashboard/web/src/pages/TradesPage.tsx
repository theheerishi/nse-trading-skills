import { useEffect, useState } from 'react'
import { Plus, Trash2, CheckCheck, NotebookPen, Wallet, Trophy, Receipt } from 'lucide-react'
import { api, type Any } from '../lib/api'
import { rs, signedRs, tone, today, pct } from '../lib/format'
import { Badge, Card, Empty, Stat } from '../components/ui'

const blank = { symbol: '', buy_date: today(), buy_price: '', qty: '', stop: '', target: '', notes: '' }

function Progress({ t }: { t: Any }) {
  if (!t.stop || !t.target || t.price == null) return <span className="text-dim text-[12px]">–</span>
  const p = Math.max(0, Math.min(100, ((t.price - t.stop) / (t.target - t.stop)) * 100))
  const b = Math.max(0, Math.min(100, ((t.buy_price - t.stop) / (t.target - t.stop)) * 100))
  return (
    <div className="w-44">
      <div className="relative h-2 rounded-full bg-gradient-to-r from-down/60 via-white/10 to-up/60">
        <div className="absolute -top-0.5 h-3 w-0.5 bg-brand" style={{ left: `${b}%` }} />
        <div className="absolute -top-1 h-4 w-4 -ml-2 rounded-full border-2 border-bg bg-ink" style={{ left: `${p}%` }} />
      </div>
      <div className="mt-1 flex justify-between text-[10.5px] text-dim num"><span>{rs(t.stop, 1)}</span><span>{rs(t.target, 1)}</span></div>
    </div>
  )
}

export default function TradesPage() {
  const [rows, setRows] = useState<Any[]>([])
  const [form, setForm] = useState<Any>(() => {
    const p = sessionStorage.getItem('prefill'); sessionStorage.removeItem('prefill')
    return p ? { ...blank, ...JSON.parse(p) } : blank
  })
  const [open, setOpen] = useState(!!form.symbol)
  const [closing, setClosing] = useState<Any>(null)
  const load = () => api.trades().then(setRows).catch(() => setRows([]))
  useEffect(() => { load() }, [])

  const openT = rows.filter((r) => !r.closed), closed = rows.filter((r) => r.closed)
  const sum = (a: Any[]) => a.reduce((s, r) => s + (r.pnl || 0), 0)
  const wins = closed.filter((r) => r.pnl > 0).length
  const fees = rows.reduce((s, r) => s + (r.fees || 0), 0)

  const save = async () => {
    if (!form.symbol || !form.buy_price || !form.qty) return
    await api.addTrade({ ...form, symbol: form.symbol.toUpperCase(), buy_price: +form.buy_price, qty: +form.qty, stop: form.stop ? +form.stop : null, target: form.target ? +form.target : null })
    setForm(blank); setOpen(false); load()
  }
  const f = (k: string, label: string, type = 'text', w = '') => (
    <label className={`block ${w}`}><span className="label">{label}</span>
      <input type={type} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} className="num mt-1 h-9 w-full rounded-lg bg-white/[.04] px-3 text-[13.5px] ring-1 ring-line outline-none focus:ring-brand/60" /></label>
  )

  return (
    <div className="space-y-4">
      <div className="flex items-end gap-4">
        <div><h1 className="text-[26px] font-bold tracking-tight">My trades</h1><p className="text-[13.5px] text-mute">Log what you buy in Groww and see profit after charges, live against your stop and target.</p></div>
        <button onClick={() => setOpen(!open)} className="ml-auto flex items-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-[13.5px] font-semibold text-white"><Plus size={16} />Add trade</button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Card><div className="pt-0.5 flex gap-3"><Wallet className="text-brand" size={20} /><Stat label="Open P&L" value={signedRs(sum(openT))} valueClass={tone(sum(openT))} sub={`${openT.length} open`} /></div></Card>
        <Card><div className="pt-0.5 flex gap-3"><CheckCheck className="text-up" size={20} /><Stat label="Booked P&L" value={signedRs(sum(closed))} valueClass={tone(sum(closed))} sub={`${closed.length} closed`} /></div></Card>
        <Card><div className="pt-0.5 flex gap-3"><Trophy className="text-warn" size={20} /><Stat label="Win rate" value={closed.length ? Math.round((wins / closed.length) * 100) + '%' : '–'} sub={`${wins} of ${closed.length}`} /></div></Card>
        <Card><div className="pt-0.5 flex gap-3"><Receipt className="text-mute" size={20} /><Stat label="Charges paid" value={rs(fees, 0)} sub="brokerage, taxes, DP" /></div></Card>
      </div>

      {open && (
        <Card title="New trade">
          <div className="grid grid-cols-2 md:grid-cols-7 gap-3 items-end">
            {f('symbol', 'Symbol')}{f('buy_date', 'Buy date', 'date')}{f('buy_price', 'Buy price', 'number')}{f('qty', 'Shares', 'number')}{f('stop', 'Stop-loss', 'number')}{f('target', 'Target', 'number')}
            <button onClick={save} className="h-9 rounded-lg bg-up/90 text-[13.5px] font-semibold text-bg">Save</button>
          </div>
        </Card>
      )}

      <Card title="Open positions" pad={false}>
        {!openT.length ? <Empty icon={<NotebookPen size={26} />} title="No open trades">Open a stock and press “Track this trade”, or add one by hand.</Empty> : (
          <table className="w-full text-[13px]">
            <thead><tr className="border-b border-line">{['Stock', 'Bought', 'Now', 'Stop → target', 'P&L after charges', 'Status', ''].map((h) => <th key={h} className="label px-4 py-2 text-left">{h}</th>)}</tr></thead>
            <tbody>{openT.map((t) => (
              <tr key={t.id} className="border-b border-line/60">
                <td className="px-4 py-3 font-semibold">{t.symbol}<div className="text-[11.5px] font-normal text-dim">{t.qty} sh · {t.buy_date}</div></td>
                <td className="num px-4">{rs(t.buy_price)}</td>
                <td className="num px-4">{rs(t.price)}</td>
                <td className="px-4"><Progress t={t} /></td>
                <td className={`num px-4 font-semibold ${tone(t.pnl)}`}>{signedRs(t.pnl, 2)} <span className="text-[11.5px] font-normal">{pct(t.pnl_pct)}</span></td>
                <td className="px-4"><Badge tone={/below your stop|Close to your stop/.test(t.status) ? 'red' : /Target/.test(t.status) ? 'green' : 'gray'}>{t.status}</Badge></td>
                <td className="px-4 text-right whitespace-nowrap">
                  {closing?.id === t.id ? (
                    <span className="inline-flex gap-1.5 items-center">
                      <input type="number" placeholder="Sell price" value={closing.price} onChange={(e) => setClosing({ ...closing, price: e.target.value })} className="num h-8 w-24 rounded-md bg-white/[.05] px-2 ring-1 ring-line outline-none" />
                      <button onClick={async () => { await api.closeTrade(t.id, today(), +closing.price); setClosing(null); load() }} className="h-8 rounded-md bg-up/90 px-2.5 text-[12px] font-semibold text-bg">Close</button>
                    </span>
                  ) : <button onClick={() => setClosing({ id: t.id, price: t.price ?? '' })} className="rounded-md px-2.5 py-1 text-[12px] ring-1 ring-line hover:bg-white/5">Sold it</button>}
                  <button onClick={async () => { await api.deleteTrade(t.id); load() }} className="ml-1 p-1.5 text-dim hover:text-down"><Trash2 size={14} /></button>
                </td>
              </tr>))}</tbody>
          </table>
        )}
      </Card>

      {!!closed.length && (
        <Card title="Closed trades" pad={false}>
          <table className="w-full text-[13px]">
            <thead><tr className="border-b border-line">{['Stock', 'Bought', 'Sold', 'P&L after charges', ''].map((h) => <th key={h} className="label px-4 py-2 text-left">{h}</th>)}</tr></thead>
            <tbody>{closed.map((t) => (
              <tr key={t.id} className="border-b border-line/60">
                <td className="px-4 py-2.5 font-semibold">{t.symbol}</td>
                <td className="num px-4">{rs(t.buy_price)} <span className="text-dim">{t.buy_date}</span></td>
                <td className="num px-4">{rs(t.sell_price)} <span className="text-dim">{t.sell_date}</span></td>
                <td className={`num px-4 font-semibold ${tone(t.pnl)}`}>{signedRs(t.pnl, 2)}</td>
                <td className="px-4 text-right"><button onClick={async () => { await api.deleteTrade(t.id); load() }} className="p-1.5 text-dim hover:text-down"><Trash2 size={14} /></button></td>
              </tr>))}</tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
