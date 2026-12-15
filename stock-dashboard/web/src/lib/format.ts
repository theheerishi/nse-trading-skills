export const rs = (v: number | null | undefined, d = 2) =>
  v == null || Number.isNaN(v) ? '–' : '₹' + v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d })
export const rs0 = (v: number | null | undefined) => rs(v, 0)
export const signedRs = (v: number | null | undefined, d = 0) =>
  v == null ? '–' : (v >= 0 ? '+' : '−') + rs(Math.abs(v), d)
export const pct = (v: number | null | undefined, d = 1, sign = true) =>
  v == null || Number.isNaN(v) ? '–' : (sign && v > 0 ? '+' : '') + v.toFixed(d) + '%'
export const tone = (v: number | null | undefined) => (v == null ? 'text-mute' : v >= 0 ? 'text-up' : 'text-down')
export const today = () => new Date().toISOString().slice(0, 10)
