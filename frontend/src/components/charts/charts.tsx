/** Recharts wrappers with one shared look: thin marks, quiet grid, one axis, hover values. */
import { Table2, ChartLine } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Button } from '@/components/ui/button'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { cn } from '@/utils/cn'
import { day } from '@/utils/format'
import { SERIES } from './palette'

const UP = '#2bb985'
const DOWN = '#f0646a'
const GRID = '#1d2a42'
const AXIS = { fontSize: 12, fill: '#8f9db5' }

export interface Series { key: string; label: string; color: string; dashed?: boolean }
type Datum = Record<string, string | number | null>
type Format = (value: number | null) => string

function Legend({ series }: { series: Series[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-soft">
      {series.map((s) => (
        <li key={s.key} className="flex items-center gap-1.5">
          <svg width="16" height="8" aria-hidden><line x1="0" y1="4" x2="16" y2="4" stroke={s.color} strokeWidth="2.5" strokeDasharray={s.dashed ? '4 3' : undefined} /></svg>
          {s.label}
        </li>
      ))}
    </ul>
  )
}

function Tip({ active, payload, title, series, format }: {
  active?: boolean; payload?: readonly { payload?: Datum }[]; title: (d: Datum) => ReactNode; series: Series[]; format: Format
}) {
  const datum = payload?.[0]?.payload
  if (!active || !datum) return null
  return (
    <div className="num rounded-md border border-edge bg-raised px-3 py-2 text-[13px] shadow-xl shadow-black/40">
      <p className="mb-1 text-muted">{title(datum)}</p>
      {series.map((s) => (
        <p key={s.key} className="flex items-center justify-between gap-5">
          <span className="flex items-center gap-1.5 text-soft"><span className="h-0.5 w-3" style={{ background: s.color }} />{s.label}</span>
          <span className="font-medium text-ink">{format(datum[s.key] as number | null)}</span>
        </p>
      ))}
    </div>
  )
}

/** Chart body with a legend and a switch to the same data as a table. */
export function ChartFrame({ label, series, data, xLabel, xFormat, format, height, children, tableRows = 60 }: {
  label: string; series: Series[]; data: Datum[]; xLabel: string; xFormat: (value: string) => string; format: Format
  height: number; children: ReactNode; tableRows?: number
}) {
  const [table, setTable] = useState(false)
  const step = Math.max(1, Math.ceil(data.length / tableRows))
  // Counted from the end so that the latest value is always listed.
  const rows = data.filter((_, i) => (data.length - 1 - i) % step === 0)
  return (
    <div>
      <div className="mb-2 flex min-h-8 items-center justify-between gap-3">
        {series.length > 1 ? <Legend series={series} /> : <span />}
        <Button variant="ghost" size="sm" className="no-print px-2" aria-pressed={table} onClick={() => setTable(!table)}>
          {table ? <ChartLine /> : <Table2 />}<span className="sr-only sm:not-sr-only">{table ? 'Chart' : 'Table'}</span>
        </Button>
      </div>
      {table ? (
        <div style={{ height }} className="overflow-y-auto">
          <Table label={`${label}, as a table`}>
            <thead><tr><Th>{xLabel}</Th>{series.map((s) => <Th key={s.key} right>{s.label}</Th>)}</tr></thead>
            <tbody>
              {[...rows].reverse().map((d) => (
                <Tr key={String(d.x)}><Td>{xFormat(String(d.x))}</Td>{series.map((s) => <Td key={s.key} right>{format(d[s.key] as number | null)}</Td>)}</Tr>
              ))}
            </tbody>
          </Table>
        </div>
      ) : (
        <figure role="img" aria-label={label} style={{ height }}>
          <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 600, height }}>{children as never}</ResponsiveContainer>
        </figure>
      )}
    </div>
  )
}

const margin = { top: 6, right: 6, bottom: 0, left: 0 }

/** Lines or areas over dates. data needs an ISO date in x. */
export function TimeChart({ label, data, series, format, height = 260, zero, area, axisFormat }: {
  label: string; data: Datum[]; series: Series[]; format: Format; axisFormat?: Format; height?: number; zero?: boolean; area?: boolean
}) {
  const first = String(data[0]?.x ?? '')
  const last = String(data.at(-1)?.x ?? '')
  const long = Date.parse(last) - Date.parse(first) > 200 * 86400_000
  const Chart = area ? AreaChart : LineChart
  return (
    <ChartFrame label={label} data={data} series={series} xLabel="Date" xFormat={(x) => day(x)} format={format} height={height}>
      <Chart data={data} margin={margin}>
        <CartesianGrid vertical={false} stroke={GRID} />
        <XAxis dataKey="x" tick={AXIS} tickLine={false} axisLine={false} minTickGap={48} tickFormatter={(x) => day(x, long ? 'month' : 'short')} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} width={56} tickFormatter={axisFormat ?? format} domain={['auto', 'auto']} />
        {zero && <ReferenceLine y={0} stroke="#3a4c6e" />}
        <Tooltip cursor={{ stroke: '#5b6d8f' }} isAnimationActive={false} content={(p) => <Tip active={p.active} payload={p.payload as never} series={series} format={format} title={(d) => day(String(d.x))} />} />
        {series.map((s) => area
          ? <Area key={s.key} dataKey={s.key} stroke={s.color} strokeWidth={2} fill={s.color} fillOpacity={0.14} isAnimationActive={false} dot={false} />
          : <Line key={s.key} dataKey={s.key} stroke={s.color} strokeWidth={2} strokeDasharray={s.dashed ? '5 4' : undefined} dot={false} isAnimationActive={false} connectNulls />)}
      </Chart>
    </ChartFrame>
  )
}

/** Grouped columns. With signed, one series is coloured by direction and also sits above or below zero. */
export function ColumnChart({ label, data, series, format, axisFormat, height = 260, signed, xFormat = String, xLabel = 'Period' }: {
  label: string; data: Datum[]; series: Series[]; format: Format; axisFormat?: Format; height?: number; signed?: boolean; xFormat?: (x: string) => string; xLabel?: string
}) {
  return (
    <ChartFrame label={label} data={data} series={series} xLabel={xLabel} xFormat={xFormat} format={format} height={height}>
      <BarChart data={data} margin={margin} barGap={2} barCategoryGap="24%">
        <CartesianGrid vertical={false} stroke={GRID} />
        <XAxis dataKey="x" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={xFormat} minTickGap={12} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} width={56} tickFormatter={axisFormat ?? format} />
        <ReferenceLine y={0} stroke="#3a4c6e" />
        <Tooltip cursor={{ fill: '#17233a' }} isAnimationActive={false} content={(p) => <Tip active={p.active} payload={p.payload as never} series={series} format={format} title={(d) => xFormat(String(d.x))} />} />
        {series.map((s, i) => (
          <Bar key={s.key} dataKey={s.key} fill={s.color} maxBarSize={28} radius={[2, 2, 0, 0]} isAnimationActive={false}>
            {signed && i === 0 && data.map((d) => <Cell key={String(d.x)} fill={Number(d[s.key]) >= 0 ? UP : DOWN} />)}
          </Bar>
        ))}
      </BarChart>
    </ChartFrame>
  )
}

/** Return histogram with loss thresholds marked. */
export function Histogram({ bins, markers, height = 260 }: {
  bins: { from: number; to: number; count: number }[]; markers: { value: number; label: string }[]; height?: number
}) {
  const pct = (v: number | null) => `${((v ?? 0) * 100).toFixed(1)}%`
  const worst = Math.min(...markers.map((m) => m.value))
  const threshold = Math.max(...markers.map((m) => m.value))
  const data = bins.map((b) => ({ x: (b.from + b.to) / 2, from: b.from, to: b.to, count: b.count }))
  const series = [{ key: 'count', label: 'Days', color: SERIES[0] }]
  return (
    <ChartFrame label="Distribution of daily returns" data={data} series={series} xLabel="Daily return" xFormat={(x) => pct(Number(x))} format={(v) => String(v ?? 0)} height={height}>
      <BarChart data={data} margin={{ ...margin, top: 30 }} barCategoryGap={1}>
        <CartesianGrid vertical={false} stroke={GRID} />
        <XAxis dataKey="x" type="number" domain={['dataMin', 'dataMax']} padding={{ left: 8, right: 8 }} tick={AXIS} tickLine={false} axisLine={false} tickFormatter={(v: number) => pct(v)} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} width={34} allowDecimals={false} />
        <Tooltip cursor={{ fill: '#17233a' }} isAnimationActive={false} content={(p) => <Tip active={p.active} payload={p.payload as never} series={series} format={(v) => String(v ?? 0)} title={(d) => `${pct(Number(d.from))} to ${pct(Number(d.to))}`} />} />
        <Bar dataKey="count" maxBarSize={18} isAnimationActive={false}>
          {data.map((d) => <Cell key={d.x} fill={d.x <= threshold ? DOWN : '#3f6ea5'} />)}
        </Bar>
        {markers.map((m) => (
          <ReferenceLine key={m.label} x={m.value} stroke="#e8edf6" strokeDasharray="3 3" label={{ value: m.label, position: m.value === worst ? 'insideTopRight' : 'insideTopLeft', dy: -26, fill: '#e8edf6', fontSize: 12 }} />
        ))}
      </BarChart>
    </ChartFrame>
  )
}

/** Ranked horizontal bars in plain HTML: readable labels at any width, and the value is always shown. */
export function RankedBars({ rows, format, max }: { rows: { key: string; label: ReactNode; value: number; note?: ReactNode }[]; format: (v: number) => string; max?: number }) {
  const top = max ?? Math.max(...rows.map((r) => Math.abs(r.value)), 1e-9)
  return (
    <ul className="grid gap-2.5">
      {rows.map((r) => (
        <li key={r.key}>
          <div className="flex items-baseline justify-between gap-3">
            <span className="min-w-0 truncate">{r.label}</span>
            <span className="num shrink-0">{r.note && <span className="mr-3 text-muted">{r.note}</span>}{format(r.value)}</span>
          </div>
          <div className="mt-1 h-1.5 bg-raised"><div className="h-full rounded-r-sm bg-accent" style={{ width: `${(Math.abs(r.value) / top) * 100}%` }} /></div>
        </li>
      ))}
    </ul>
  )
}

/** Gains to the right of a shared zero line, losses to the left. */
export function DivergingBars({ rows, format }: { rows: { key: string; label: ReactNode; value: number }[]; format: (v: number) => string }) {
  const top = Math.max(...rows.map((r) => Math.abs(r.value)), 1e-9)
  return (
    <ul className="grid gap-1.5">
      {rows.map((r) => (
        <li key={r.key} className="grid grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_3.75rem] items-center gap-3">
          <span className="truncate">{r.label}</span>
          <span className="relative h-3.5 border-x border-line/0">
            <span className="absolute inset-y-[-3px] left-1/2 w-px bg-edge" />
            <span className={cn('absolute inset-y-0', r.value >= 0 ? 'left-1/2 ml-px rounded-r-sm bg-up' : 'right-1/2 rounded-l-sm bg-down')} style={{ width: `${(Math.abs(r.value) / top) * 48}%` }} />
          </span>
          <span className={cn('num text-right', r.value > 0 ? 'text-up' : r.value < 0 ? 'text-down' : 'text-soft')}>{format(r.value)}</span>
        </li>
      ))}
    </ul>
  )
}

export function Sparkline({ values, width = 88, height = 26, label }: { values: number[]; width?: number; height?: number; label: string }) {
  if (values.length < 2) return null
  const low = Math.min(...values)
  const span = Math.max(...values) - low || 1
  const points = values.map((v, i) => `${((i / (values.length - 1)) * (width - 2) + 1).toFixed(1)},${(height - 2 - ((v - low) / span) * (height - 4)).toFixed(1)}`)
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label} className="shrink-0">
      <polyline points={points.join(' ')} fill="none" stroke={values.at(-1)! >= values[0] ? UP : DOWN} strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
  )
}
