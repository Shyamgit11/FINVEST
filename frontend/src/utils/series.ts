import type { PerformancePoint } from '@/types/api'

/** Rebases cumulative returns so that the visible window starts at zero. */
export function rebase(series: PerformancePoint[], count: number) {
  const start = series.length > count ? series.length - count - 1 : -1
  const base = start >= 0 ? series[start] : { return: 0, benchmark: 0 }
  return series.slice(Math.max(start, 0)).map((p) => ({
    x: p.date, portfolio: (1 + p.return) / (1 + base.return) - 1, benchmark: (1 + p.benchmark) / (1 + base.benchmark) - 1,
  }))
}
