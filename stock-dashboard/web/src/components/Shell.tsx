import { useState, type ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { LineChart, Sparkles, NotebookPen, GraduationCap, Search, Wallet } from 'lucide-react'

const NAV = [
  { to: '/stock', label: 'Stock', icon: LineChart },
  { to: '/picks', label: 'Picks', icon: Sparkles },
  { to: '/trades', label: 'My trades', icon: NotebookPen },
  { to: '/learn', label: 'Learn', icon: GraduationCap },
]

export default function Shell({ children, budget, setBudget, demo }: { children: ReactNode; budget: number; setBudget: (n: number) => void; demo: boolean }) {
  const nav = useNavigate()
  const [q, setQ] = useState('')
  const [b, setB] = useState(String(budget))
  const commit = () => { const n = Math.max(100, Math.round(+b) || 2000); setB(String(n)); if (n !== budget) setBudget(n) }
  const go = () => { const s = q.trim().toUpperCase(); if (s) { nav(`/stock/${encodeURIComponent(s)}`); setQ('') } }
  return (
    <div className="flex min-h-full">
      <aside className="hidden md:flex w-[212px] shrink-0 flex-col border-r border-line bg-[#0b0f15] px-3 py-4 sticky top-0 h-screen">
        <div className="flex items-center gap-2 px-2 pb-6">
          <img src="/favicon.svg" className="h-7 w-7" />
          <div className="leading-tight"><div className="text-[14px] font-bold">Stock Planner</div><div className="text-[11px] text-mute">NSE · analysis only</div></div>
        </div>
        <nav className="space-y-0.5">
          {NAV.map(({ to, label, icon: I }) => (
            <NavLink key={to} to={to} className={({ isActive }) => `flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13.5px] font-medium transition ${isActive ? 'bg-white/[.07] text-ink' : 'text-mute hover:bg-white/[.04] hover:text-ink'}`}>
              <I size={17} />{label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto rounded-xl bg-white/[.03] p-3 ring-1 ring-line text-[11.5px] leading-snug text-mute">
          Ideas, not advice. Nothing here places orders. Prices from Yahoo Finance (delayed).
          {demo && <div className="mt-2 font-semibold text-warn">Demo mode: synthetic prices</div>}
        </div>
      </aside>
      <div className="flex-1 min-w-0">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-bg/85 backdrop-blur px-4 md:px-6 h-14">
          <div className="flex flex-1 max-w-md items-center gap-2 rounded-lg bg-white/[.04] px-3 ring-1 ring-line focus-within:ring-brand/60">
            <Search size={15} className="text-dim" />
            <input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && go()}
              placeholder="Search any NSE symbol… e.g. RELIANCE, BEL, M&M" className="h-9 flex-1 bg-transparent text-[13.5px] outline-none placeholder:text-dim" />
            <kbd className="hidden sm:block text-[10px] text-dim border border-line rounded px-1.5">Enter</kbd>
          </div>
          <div className="ml-auto flex items-center gap-2 rounded-lg bg-white/[.04] px-3 h-9 ring-1 ring-line">
            <Wallet size={15} className="text-dim" /><span className="hidden sm:inline text-[12px] text-mute">Budget</span><span className="text-[12px] text-mute">₹</span>
            <input type="number" min={100} step={500} value={b} onChange={(e) => setB(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === 'Enter' && commit()}
              className="num w-16 sm:w-20 bg-transparent text-[13.5px] font-semibold outline-none" />
          </div>
        </header>
        <nav className="md:hidden flex gap-1 border-b border-line px-3 py-2 overflow-x-auto">
          {NAV.map(({ to, label }) => <NavLink key={to} to={to} className={({ isActive }) => `rounded-md px-3 py-1.5 text-[13px] ${isActive ? 'bg-white/10' : 'text-mute'}`}>{label}</NavLink>)}
        </nav>
        <main className="px-4 md:px-6 py-5 max-w-[1500px]">{children}</main>
      </div>
    </div>
  )
}
