import { useEffect, useRef } from 'react'
import {
  createChart, CandlestickSeries, HistogramSeries, LineSeries, LineStyle, createSeriesMarkers,
  type IChartApi, type UTCTimestamp, type SeriesMarker, type Time,
} from 'lightweight-charts'
import type { Any } from '../lib/api'

const ts = (d: string) => (Date.parse(d + 'T00:00:00Z') / 1000) as UTCTimestamp

export default function PriceChart({ data, range, showAvg, showPlan, showTrades, height = 440 }: {
  data: Any; range: string; showAvg: boolean; showPlan: boolean; showTrades: boolean; height?: number
}) {
  const el = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)

  useEffect(() => {
    if (!el.current) return
    const chart = createChart(el.current, {
      height,
      layout: { background: { color: 'transparent' }, textColor: '#8a94a6', fontFamily: 'Inter, system-ui', fontSize: 11, attributionLogo: false },
      grid: { vertLines: { color: 'rgba(255,255,255,0.035)' }, horzLines: { color: 'rgba(255,255,255,0.035)' } },
      rightPriceScale: { borderColor: '#1f2733', scaleMargins: { top: 0.08, bottom: 0.22 } },
      timeScale: { borderColor: '#1f2733', rightOffset: 6, barSpacing: 7 },
      crosshair: { mode: 0, vertLine: { color: '#3b4556', labelBackgroundColor: '#1f2733' }, horzLine: { color: '#3b4556', labelBackgroundColor: '#1f2733' } },
      autoSize: true,
    })
    chartRef.current = chart
    const candles = data.candles as Any[]
    const cs = chart.addSeries(CandlestickSeries, {
      upColor: '#22c55e', downColor: '#f43f5e', borderVisible: false, wickUpColor: '#22c55e', wickDownColor: '#f43f5e',
      priceFormat: { type: 'price', precision: 2, minMove: 0.05 },
    })
    cs.setData(candles.map((c) => ({ time: ts(c.date), open: c.open, high: c.high, low: c.low, close: c.close })))

    const vol = chart.addSeries(HistogramSeries, { priceScaleId: 'vol', priceFormat: { type: 'volume' }, lastValueVisible: false, priceLineVisible: false })
    chart.priceScale('vol').applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } })
    vol.setData(candles.map((c) => ({ time: ts(c.date), value: c.volume || 0, color: c.close >= c.open ? 'rgba(34,197,94,0.28)' : 'rgba(244,63,94,0.28)' })))

    if (showAvg) {
      // compute SMAs over the full candle set
      const closes = candles.map((c) => c.close)
      const sma = (n: number) => closes.map((_, i) => (i + 1 >= n ? closes.slice(i + 1 - n, i + 1).reduce((a, b) => a + b, 0) / n : null))
      for (const [n, color] of [[50, '#60a5fa'], [200, '#f59e0b']] as const) {
        const s = chart.addSeries(LineSeries, { color, lineWidth: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false })
        const v = sma(n)
        s.setData(candles.map((c, i) => (v[i] == null ? null : { time: ts(c.date), value: v[i] as number })).filter(Boolean) as Any)
      }
    }
    if (showPlan) {
      const p = data.plan
      const line = (price: number, color: string, title: string, style = LineStyle.Solid, w: 1 | 2 = 2) =>
        cs.createPriceLine({ price, color, lineWidth: w, lineStyle: style, axisLabelVisible: true, title })
      line(p.target, '#22c55e', 'Target')
      line(p.entry, '#3b82f6', 'Buy')
      line(p.stop, '#f43f5e', 'Stop')
      line(p.zone[0], 'rgba(59,130,246,.45)', 'Zone', LineStyle.Dashed, 1)
    }
    if (showTrades && data.backtest?.trades?.length) {
      const m: SeriesMarker<Time>[] = []
      for (const t of data.backtest.trades as Any[]) {
        m.push({ time: ts(t.buy_date), position: 'belowBar', color: '#3b82f6', shape: 'arrowUp', text: 'B' })
        m.push({ time: ts(t.sell_date), position: 'aboveBar', color: t.pnl > 0 ? '#22c55e' : '#f43f5e', shape: 'arrowDown', text: (t.pnl > 0 ? '+' : '') + Math.round(t.pnl) })
      }
      m.sort((a, b) => (a.time as number) - (b.time as number))
      createSeriesMarkers(cs, m)
    }
    const days = { '3M': 66, '6M': 130, '1Y': 252, '2Y': 504 }[range] || 252
    const n = candles.length
    chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, n - days), to: n + 4 })
    return () => { chart.remove(); chartRef.current = null }
  }, [data, range, showAvg, showPlan, showTrades, height])

  return <div ref={el} style={{ height }} className="w-full" />
}
