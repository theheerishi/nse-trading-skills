import { Info } from 'lucide-react'
import type { ReactNode } from 'react'

export function Card({ title, right, children, className = '', pad = true, code, src }: { title?: ReactNode; right?: ReactNode; children: ReactNode; className?: string; pad?: boolean; code?: string; src?: { source?: string; delay?: string } | string }) {
  const s = typeof src === 'string' ? src : src ? [src.source, src.delay].filter(Boolean).join(' · ') : ''
  return (
    <section className={`card fade-in flex flex-col ${className}`}>
      {(title || right) && (
        <header className="flex items-center justify-between gap-3 border-b border-line px-3.5 py-2">
          <h3 className="term-h flex items-center gap-1.5 [&_svg]:text-amber">{code && <span className="code">{code}</span>}{title}</h3>
          {right}
        </header>
      )}
      <div className={`flex-1 ${pad ? 'px-3.5 py-3' : ''}`}>{children}</div>
      {s && <footer className="src border-t border-line/70 px-3.5 py-1.5">SRC {s}</footer>}
    </section>
  )
}

export function Tip({ text }: { text: string }) {
  return (
    <span className="relative group inline-flex">
      <Info size={13} className="text-dim hover:text-mute cursor-help" />
      <span className="pointer-events-none absolute left-1/2 -translate-x-1/2 bottom-5 z-50 w-60 rounded-lg border border-line bg-panel2 p-2.5 text-[12px] leading-snug text-ink/90 font-normal normal-case tracking-normal opacity-0 shadow-xl transition group-hover:opacity-100">
        {text}
      </span>
    </span>
  )
}

export function Stat({ label, value, sub, tip, valueClass = '' }: { label: string; value: ReactNode; sub?: ReactNode; tip?: string; valueClass?: string }) {
  return (
    <div className="min-w-0">
      <div className="label flex items-center gap-1">{label}{tip && <Tip text={tip} />}</div>
      <div className={`num mt-1 text-[20px] font-semibold leading-tight truncate ${valueClass}`}>{value}</div>
      {sub && <div className="mt-0.5 text-[12px] text-mute truncate">{sub}</div>}
    </div>
  )
}

const TONES: Record<string, string> = {
  green: 'bg-up/12 text-up ring-up/30',
  orange: 'bg-warn/12 text-warn ring-warn/30',
  red: 'bg-down/12 text-down ring-down/30',
  blue: 'bg-brand/12 text-brand ring-brand/30',
  gray: 'bg-white/5 text-mute ring-white/10',
}
export function Badge({ tone = 'gray', children, className = '' }: { tone?: string; children: ReactNode; className?: string }) {
  return <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11.5px] font-semibold ring-1 ring-inset ${TONES[tone] || TONES.gray} ${className}`}>{children}</span>
}

export function Segmented<T extends string>({ value, options, onChange }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="inline-flex rounded-lg bg-white/[.04] p-0.5 ring-1 ring-line">
      {options.map((o) => (
        <button key={o.value} onClick={() => onChange(o.value)}
          className={`px-2.5 py-1 text-[12px] font-medium rounded-md transition ${value === o.value ? 'bg-white/10 text-ink' : 'text-mute hover:text-ink'}`}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Spark({ data, w = 120, h = 36, color }: { data: number[]; w?: number; h?: number; color?: string }) {
  if (!data || data.length < 2) return <svg width={w} height={h} />
  const min = Math.min(...data), max = Math.max(...data), span = max - min || 1
  const pts = data.map((v, i) => [(i / (data.length - 1)) * w, h - 2 - ((v - min) / span) * (h - 4)])
  const up = data[data.length - 1] >= data[0]
  const c = color || (up ? '#22c55e' : '#f43f5e')
  const d = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ')
  const id = 'g' + Math.round(Math.random() * 1e9)
  return (
    <svg width={w} height={h} className="overflow-visible">
      <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={c} stopOpacity=".28" /><stop offset="1" stopColor={c} stopOpacity="0" /></linearGradient></defs>
      <path d={`${d} L ${w} ${h} L 0 ${h} Z`} fill={`url(#${id})`} />
      <path d={d} fill="none" stroke={c} strokeWidth="1.6" strokeLinejoin="round" />
    </svg>
  )
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`shimmer ${className}`} />
}

export function Meter({ value, max = 100, color = '#22c55e' }: { value: number; max?: number; color?: string }) {
  const w = Math.max(0, Math.min(100, (value / max) * 100))
  return <div className="h-1.5 w-full rounded-full bg-white/[.06] overflow-hidden"><div className="h-full rounded-full transition-all" style={{ width: `${w}%`, background: color }} /></div>
}

export function Empty({ icon, title, children }: { icon?: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-10 px-6">
      {icon && <div className="mb-3 text-dim">{icon}</div>}
      <div className="text-[14px] font-semibold">{title}</div>
      {children && <div className="mt-1 max-w-md text-[13px] text-mute">{children}</div>}
    </div>
  )
}
