import {
  AreaSeries, CandlestickSeries, ColorType, createChart, HistogramSeries, type IChartApi, type MouseEventParams,
} from 'lightweight-charts'
import { useEffect, useRef, useState } from 'react'
import type { Bar } from '@/types/api'
import { byUnit, day, decimal, percent, tone } from '@/utils/format'

/** Daily prices drawn with TradingView Lightweight Charts, with the hovered day's values above. */
export function PriceChart({ bars, type, height = 340, label }: { bars: Bar[]; type: 'candles' | 'line'; height?: number; label: string }) {
  const container = useRef<HTMLDivElement>(null)
  const [hovered, setHovered] = useState<Bar | null>(null)

  useEffect(() => {
    if (!container.current || !bars.length) return
    const chart: IChartApi = createChart(container.current, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: '#101a2b' }, textColor: '#8f9db5', fontFamily: 'Archivo Variable, sans-serif', fontSize: 12 },
      grid: { vertLines: { visible: false }, horzLines: { color: '#1d2a42' } },
      rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.06, bottom: 0.22 } },
      timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true },
      crosshair: { vertLine: { color: '#5b6d8f', labelBackgroundColor: '#22304a' }, horzLine: { color: '#5b6d8f', labelBackgroundColor: '#22304a' } },
      handleScroll: { mouseWheel: false, vertTouchDrag: false }, // the page must stay scrollable
      handleScale: { mouseWheel: false },
    })
    if (type === 'candles') {
      chart.addSeries(CandlestickSeries, { upColor: '#2bb985', downColor: '#f0646a', wickUpColor: '#2bb985', wickDownColor: '#f0646a', borderVisible: false })
        .setData(bars.map((b) => ({ time: b.date, open: b.open, high: b.high, low: b.low, close: b.close })))
    } else {
      chart.addSeries(AreaSeries, { lineColor: '#338ced', lineWidth: 2, topColor: 'rgba(51,140,237,.18)', bottomColor: 'rgba(51,140,237,0)' })
        .setData(bars.map((b) => ({ time: b.date, value: b.close })))
    }
    const volume = chart.addSeries(HistogramSeries, { priceScaleId: 'volume', priceFormat: { type: 'volume' }, color: '#2b3d5e', lastValueVisible: false, priceLineVisible: false })
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } })
    volume.setData(bars.map((b) => ({ time: b.date, value: b.volume })))
    chart.timeScale().fitContent()

    const byDate = new Map(bars.map((b) => [b.date, b]))
    const onMove = (p: MouseEventParams) => setHovered(p.time ? (byDate.get(String(p.time)) ?? null) : null)
    chart.subscribeCrosshairMove(onMove)
    return () => { chart.unsubscribeCrosshairMove(onMove); chart.remove(); setHovered(null) }
  }, [bars, type])

  const shown = hovered ?? bars.at(-1)
  const index = shown ? bars.indexOf(shown) : -1
  const previous = index > 0 ? bars[index - 1] : null
  const change = shown && previous ? shown.close / previous.close - 1 : null
  return (
    <div>
      {shown && (
        <p className="num mb-2 flex min-h-5 flex-wrap gap-x-4 text-[13px] text-muted">
          <span>{day(shown.date)}</span>
          {(['open', 'high', 'low', 'close'] as const).map((k) => <span key={k}>{k[0].toUpperCase() + k.slice(1)} <span className="text-ink">{decimal(shown[k])}</span></span>)}
          <span>Volume <span className="text-ink">{byUnit(shown.volume, 'count')}</span></span>
          {change !== null && <span className={tone(change)}>{percent(change, 2, true)}</span>}
        </p>
      )}
      <div ref={container} style={{ height }} role="img" aria-label={label} />
    </div>
  )
}
