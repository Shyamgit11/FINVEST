import type { Filters, RangeField } from '@/types/api'

/** scale converts what people type (15 for 15%, 10 for $10bn) into what the API stores. */
export const RANGE_FIELDS: { key: RangeField; label: string; unit: string; scale: number }[] = [
  { key: 'market_cap', label: 'Market cap', unit: '$bn', scale: 1e9 },
  { key: 'pe', label: 'Price to earnings', unit: 'x', scale: 1 },
  { key: 'revenue_growth', label: 'Revenue growth', unit: '%', scale: 0.01 },
  { key: 'roe', label: 'Return on equity', unit: '%', scale: 0.01 },
  { key: 'debt_to_equity', label: 'Debt to equity', unit: 'x', scale: 1 },
  { key: 'operating_margin', label: 'Operating margin', unit: '%', scale: 0.01 },
  { key: 'net_margin', label: 'Net margin', unit: '%', scale: 0.01 },
  { key: 'dividend_yield', label: 'Dividend yield', unit: '%', scale: 0.01 },
]

export type RangeText = Partial<Record<RangeField, { min: string; max: string }>>

const parse = (text: string, scale: number) => (text.trim() === '' || !Number.isFinite(Number(text)) ? null : Number(text) * scale)
const show = (value: number | null | undefined, scale: number) => (value === null || value === undefined ? '' : String(Number((value / scale).toPrecision(8))))

export function toFilters(search: string, sectors: string[], ranges: RangeText): Filters {
  const filters: Filters = { search, sectors }
  for (const f of RANGE_FIELDS) {
    const text = ranges[f.key]
    if (!text) continue
    const range = { min: parse(text.min, f.scale), max: parse(text.max, f.scale) }
    if (range.min !== null || range.max !== null) filters[f.key] = range
  }
  return filters
}

export function toRangeText(filters: Filters): RangeText {
  const ranges: RangeText = {}
  for (const f of RANGE_FIELDS) {
    const range = filters[f.key]
    if (range && (range.min !== null || range.max !== null)) ranges[f.key] = { min: show(range.min, f.scale), max: show(range.max, f.scale) }
  }
  return ranges
}

export const isReversed = (r?: { min: string; max: string }) => !!r && r.min.trim() !== '' && r.max.trim() !== '' && Number(r.min) > Number(r.max)
