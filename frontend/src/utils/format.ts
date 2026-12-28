/** Number and date formatting. Every function accepts null and shows a dash for a missing value. */

export type Unit = 'usd' | 'usd_per_share' | 'percent' | 'multiple' | 'count' | 'points'
type Maybe = number | null | undefined

const DASH = '–'
const missing = (v: Maybe): v is null | undefined => v === null || v === undefined || !Number.isFinite(v)

function currencyFormat(currency: string, options: Intl.NumberFormatOptions) {
  try {
    return new Intl.NumberFormat('en-US', { style: 'currency', currency, ...options })
  } catch {
    return new Intl.NumberFormat('en-US', options) // unknown currency code
  }
}

export function money(v: Maybe, digits = 2, currency = 'USD'): string {
  if (missing(v)) return DASH
  return currencyFormat(currency, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v)
}

export function compactMoney(v: Maybe, currency = 'USD'): string {
  if (missing(v)) return DASH
  const size = Math.abs(v)
  for (const [scale, suffix] of [[1e12, 'tn'], [1e9, 'bn'], [1e6, 'm'], [1e4, 'k']] as const) {
    if (size >= scale) {
      const divided = v / (scale === 1e4 ? 1e3 : scale)
      const digits = Math.abs(divided) >= 100 ? 0 : Math.abs(divided) >= 10 ? 1 : 2
      return currencyFormat(currency, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(divided) + suffix
    }
  }
  return money(v, 0, currency)
}

/** Millions, for statement tables. Negative numbers use accounting brackets. */
export function millions(v: Maybe): string {
  if (missing(v)) return DASH
  const text = new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(Math.abs(v) / 1e6)
  return v < 0 && text !== '0.0' ? `(${text})` : text
}

export function percent(v: Maybe, digits = 1, signed = false): string {
  if (missing(v)) return DASH
  const text = `${(v * 100).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })}%`
  if (Number((v * 100).toFixed(digits)) === 0) return text.replace('-', '')
  return signed && v > 0 ? `+${text}` : text
}

/** Axis labels: whole percentages, with a decimal only where rounding would mislead. */
export function axisPercent(v: Maybe): string {
  if (missing(v)) return DASH
  return percent(v, Math.abs(v * 100 - Math.round(v * 100)) < 0.01 ? 0 : 1)
}

export function signedMoney(v: Maybe, digits = 2): string {
  if (missing(v)) return DASH
  return v > 0 ? `+${money(v, digits)}` : money(v, digits)
}

export function multiple(v: Maybe): string {
  return missing(v) ? DASH : `${v.toFixed(1)}x`
}

export function decimal(v: Maybe, digits = 2): string {
  return missing(v) ? DASH : v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

export function quantity(v: Maybe): string {
  return missing(v) ? DASH : v.toLocaleString('en-US', { maximumFractionDigits: 4 })
}

export function byUnit(v: Maybe, unit: string | null, currency = 'USD'): string {
  switch (unit) {
    case 'usd': return compactMoney(v, currency)
    case 'usd_per_share': return money(v, 2, currency)
    case 'percent': return percent(v)
    case 'points': return missing(v) ? DASH : `${v > 0 ? '+' : ''}${(v * 100).toFixed(1)} pts`
    case 'multiple': return multiple(v)
    case 'count': return missing(v) ? DASH : new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 }).format(v)
    default: return decimal(v)
  }
}

/** Date-only strings are calendar days, so they must not shift with the reader's time zone. */
export function day(value: string | null | undefined, style: 'short' | 'medium' | 'month' = 'medium'): string {
  if (!value) return DASH
  const date = new Date(`${value.slice(0, 10)}T00:00:00Z`)
  const options: Intl.DateTimeFormatOptions =
    style === 'short' ? { day: 'numeric', month: 'short' }
    : style === 'month' ? { month: 'short', year: '2-digit' }
    : { day: 'numeric', month: 'short', year: 'numeric' }
  return date.toLocaleDateString('en-GB', { ...options, timeZone: 'UTC' })
}

/** The API sends UTC timestamps, some without a zone marker. */
export function moment(value: string): string {
  const iso = /(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`
  return new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

export const tone = (v: Maybe) => (missing(v) || v === 0 ? 'text-soft' : v > 0 ? 'text-up' : 'text-down')
