import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { Globe2, LineChart, Sparkles, NotebookPen, GraduationCap, X, Plus, ChevronRight, Wallet } from 'lucide-react'
import { api, type Any } from '../lib/api'
import { FUNCS, parseCommand } from '../lib/commands'
import { useLocal } from '../lib/store'
import { Spark } from './ui'

const NAV = [
  { to: '/market', label: 'Market', code: 'MKT', icon: Globe2 },
  { to: '/stock', label: 'Security', code: 'GP', icon: LineChart },
  { to: '/picks', label: 'Picks', code: 'MOST', icon: Sparkles },
  { to: '/trades', label: 'My trades', code: 'PORT', icon: NotebookPen },
  { to: '/learn', label: 'Learn', code: 'HELP', icon: GraduationCap },
]

function istNow() {
  const d = new Date(Date.now() + (330 + new Date().getTimezoneOffset()) * 60000)
  const mins = d.getHours() * 60 + d.getMinutes()
  const open = d.getDay() >= 1 && d.getDay() <= 5 && mins >= 555 && mins < 930
  return { t: d.toLocaleTimeString('en-GB'), open, day: d.toLocaleDateString('en-GB', { weekday: 'short', day: '2-digit', month: 'short' }) }
}

function Tape({ items }: { items: Any[] }) {
  if (!items.length) return null
  const row = items.map((i) => (
    <span key={i.ticker} className="inline-flex items-center gap-1.5 px-4 whitespace-nowrap">
      <span className="text-mute">{i.name}</span>
      <span className="num text-ink">{i.last?.toLocaleString('en-IN', { maximumFractionDigits: 2 })}</span>
      <span className={`num ${i.chg_pct >= 0 ? 'text-up' : 'text-down'}`}>{i.chg_pct >= 0 ? '▲' : '▼'}{Math.abs(i.chg_pct).toFixed(2)}%</span>
    </span>
  ))
  return <div className="overflow-hidden flex-1 min-w-0 text-[11.5px] font-mono"><div className="tape inline-flex">{row}{row}</div></div>
}

export default function Shell({ children, budget, setBudget, demo }: { children: ReactNode; budget: number; setBudget: (n: number) => void; demo: boolean }) {
  const nav = useNavigate()
  const loc = useLocation()
  const [cmd, setCmd] = useState('')
  const [cmdErr, setCmdErr] = useState('')
  const [focus, setFocus] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const [b, setB] = useState(String(budget))
  const commit = () => { const n = Math.max(100, Math.round(+b) || 2000); setB(String(n)); if (n !== budget) setBudget(n) }
  const [clock, setClock] = useState(istNow())
  const [tape, setTape] = useState<Any[]>([])
  const [wl, setWl] = useLocal<string[]>('watchlist', ['BANKINDIA', 'KOTAKBANK', 'BEL', 'HAL', 'RELIANCE', 'HDFCBANK', 'INFY', 'TCS'])
  const [quotes, setQuotes] = useState<Record<string, Any>>({})
  const [add, setAdd] = useState('')
  const current = decodeURIComponent(loc.pathname.match(/^\/stock\/([^/]+)/)?.[1] || '')

  useEffect(() => { const id = setInterval(() => setClock(istNow()), 1000); return () => clearInterval(id) }, [])
  useEffect(() => {
    const load = () => api.overview().then((o) => setTape(o.indices || [])).catch(() => {})
    load(); const id = setInterval(load, 300_000); return () => clearInterval(id)
  }, [])
  useEffect(() => {
    if (!wl.length) return
    const load = () => api.quotes(wl).then((q: Any[]) => setQuotes(Object.fromEntries(q.map((x) => [x.symbol, x])))).catch(() => {})
    load(); const id = setInterval(load, 60_000); return () => clearInterval(id)
  }, [wl.join(',')])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.tagName === 'INPUT' || (e.target as HTMLElement)?.tagName === 'TEXTAREA'
      if ((e.key === '/' && !typing) || (e.key.toLowerCase() === 'k' && (e.metaKey || e.ctrlKey))) { e.preventDefault(); input.current?.focus() }
      if (e.altKey && /^[1-7]$/.test(e.key) && current) { e.preventDefault(); nav(`/stock/${current}/${FUNCS[+e.key - 1].code}`) }
      if (e.key === 'Escape') input.current?.blur()
    }
    window.addEventListener('keydown', onKey); return () => window.removeEventListener('keydown', onKey)
  }, [current])

  const hints = useMemo(() => {
    const q = cmd.trim().toUpperCase()
    const [a, bb] = q.split(/\s+/)
    if (!q) return []
    const fns = FUNCS.filter((f) => !bb || f.code.startsWith(bb)).slice(0, 7)
    if (bb !== undefined || FUNCS.some((f) => f.code === a)) return fns.map((f) => ({ k: `${FUNCS.some((x) => x.code === a) ? current || '…' : a} ${f.code}`, d: f.desc }))
    return [{ k: `${a} GP`, d: 'Chart, plan and odds' }, ...FUNCS.slice(1, 5).map((f) => ({ k: `${a} ${f.code}`, d: f.desc }))]
  }, [cmd, current])

  const run = (text = cmd) => {
    const r = parseCommand(text, current)
    if (!r) { setCmdErr('Unknown command. Try BEL GP, HAL FA, MKT, PICKS.'); return }
    setCmd(''); setCmdErr(''); input.current?.blur(); nav(r)
  }

  return (
    <div className="flex min-h-full flex-col">
      <header className="sticky top-0 z-40 border-b border-line bg-[#07080b]/95 backdrop-blur">
        <div className="flex h-11 items-center gap-3 px-3">
          <div className="flex items-center gap-2 pr-2 border-r border-line h-full">
            <img src="/favicon.svg" className="h-5 w-5" /><span className="font-mono text-[12.5px] font-bold tracking-wider text-amber">NSE·TERM</span>
          </div>
          <div className="relative w-[360px]">
            <div className={`flex items-center gap-2 rounded bg-black px-2.5 h-8 ring-1 ${focus ? 'ring-amber/70' : 'ring-line'}`}>
              <ChevronRight size={14} className="text-amber" />
              <input ref={input} value={cmd} onChange={(e) => { setCmd(e.target.value); setCmdErr('') }} onFocus={() => setFocus(true)} onBlur={() => setTimeout(() => setFocus(false), 150)}
                onKeyDown={(e) => e.key === 'Enter' && run()} placeholder="BEL GP · HAL FA · MKT · PICKS" spellCheck={false}
                className="flex-1 bg-transparent font-mono text-[12.5px] uppercase outline-none placeholder:normal-case placeholder:text-dim" />
              <kbd className="text-[10px] text-dim border border-line rounded px-1">/</kbd>
            </div>
            {focus && (hints.length > 0 || cmdErr) && (
              <div className="absolute left-0 right-0 top-9 rounded-md border border-line bg-panel2 py-1 shadow-2xl">
                {cmdErr && <div className="px-3 py-1.5 text-[12px] text-down">{cmdErr}</div>}
                {hints.map((h) => (
                  <button key={h.k} onMouseDown={() => run(h.k)} className="flex w-full items-center gap-3 px-3 py-1.5 text-left hover:bg-white/5">
                    <span className="font-mono text-[12px] text-amber w-28">{h.k} &lt;GO&gt;</span><span className="text-[12px] text-mute">{h.d}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
          <Tape items={tape} />
          <div className="flex items-center gap-2 rounded bg-black px-2.5 h-8 ring-1 ring-line">
            <Wallet size={13} className="text-dim" /><span className="text-[11px] text-mute">₹</span>
            <input type="number" min={100} step={500} value={b} onChange={(e) => setB(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === 'Enter' && commit()} className="num w-16 bg-transparent font-mono text-[12.5px] outline-none" />
          </div>
          <div className="flex items-center gap-2 pl-2 border-l border-line h-full font-mono text-[11.5px]">
            <span className={`h-2 w-2 rounded-full ${clock.open ? 'bg-up animate-pulse' : 'bg-down'}`} />
            <span className="text-mute">{clock.day}</span><span className="text-ink">{clock.t} IST</span>
            <span className={clock.open ? 'text-up' : 'text-mute'}>{clock.open ? 'OPEN' : 'CLOSED'}</span>
          </div>
        </div>
      </header>

      <div className="flex flex-1 min-h-0">
        <aside className="hidden lg:flex w-[230px] shrink-0 flex-col border-r border-line bg-[#07080b] sticky top-11 h-[calc(100vh-44px)]">
          <nav className="p-2 space-y-0.5 border-b border-line">
            {NAV.map(({ to, label, code, icon: I }) => (
              <NavLink key={to} to={to} className={({ isActive }) => `flex items-center gap-2 rounded px-2 py-1.5 text-[12.5px] ${isActive || (to === '/stock' && current) ? 'bg-amber/10 text-amber' : 'text-mute hover:bg-white/[.04] hover:text-ink'}`}>
                <I size={14} /><span className="flex-1">{label}</span><span className="font-mono text-[10px] opacity-70">{code}</span>
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center justify-between px-3 pt-2.5 pb-1"><span className="term-h">Watchlist</span><span className="src">60s · Yahoo</span></div>
          <div className="flex-1 overflow-y-auto">
            {wl.map((s) => {
              const q = quotes[s]
              return (
                <div key={s} onClick={() => nav(`/stock/${s}/GP`)} className={`group flex cursor-pointer items-center gap-2 px-3 py-1.5 border-l-2 ${current === s ? 'border-amber bg-white/[.04]' : 'border-transparent hover:bg-white/[.025]'}`}>
                  <div className="min-w-0 flex-1">
                    <div className="font-mono text-[12px] font-semibold truncate">{s}</div>
                    <div className="num font-mono text-[11px] text-mute">{q?.last ? q.last.toFixed(2) : '…'}</div>
                  </div>
                  {q?.spark && <Spark data={q.spark.slice(-30)} w={48} h={20} />}
                  <div className={`num w-14 text-right font-mono text-[11.5px] ${q?.chg_pct >= 0 ? 'text-up' : 'text-down'}`}>{q?.chg_pct != null ? (q.chg_pct >= 0 ? '+' : '') + q.chg_pct.toFixed(2) + '%' : ''}</div>
                  <button onClick={(e) => { e.stopPropagation(); setWl(wl.filter((x) => x !== s)) }} className="hidden group-hover:block text-dim hover:text-down"><X size={12} /></button>
                </div>
              )
            })}
          </div>
          <form onSubmit={(e) => { e.preventDefault(); const s = add.trim().toUpperCase(); if (s && !wl.includes(s)) setWl([...wl, s]); setAdd('') }} className="flex items-center gap-1 border-t border-line p-2">
            <Plus size={13} className="text-dim" /><input value={add} onChange={(e) => setAdd(e.target.value)} placeholder="Add symbol" className="flex-1 bg-transparent font-mono text-[12px] uppercase outline-none placeholder:normal-case placeholder:text-dim" />
          </form>
          <div className="border-t border-line p-3 text-[10.5px] leading-snug text-dim">Analysis only, no orders. Prices: Yahoo Finance, ~15 min delayed. {demo && <span className="text-warn font-semibold">DEMO DATA</span>}</div>
        </aside>
        <main className="flex-1 min-w-0 px-3 md:px-4 py-3 max-w-[1700px]">{children}</main>
      </div>
    </div>
  )
}
