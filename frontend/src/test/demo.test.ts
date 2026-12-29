import { screen } from '@/demo/server'
import type { ScreenResult, Snapshot } from '@/types/api'

const row = (ticker: string, roe: number | null, sector = 'Energy') => ({ ticker, name: ticker, industry: 'Solar', sector, roe }) as Snapshot
const all = { rows: [row('A', 0.1), row('B', null), row('C', 0.3, 'Health')], total: 3, universe_size: 3 } as ScreenResult
const run = (filters: object, descending = true) => screen(all, { filters: { search: '', sectors: [], ...filters }, sort: 'roe', descending }).rows.map((r) => r.ticker)

test('the demo screener follows the API: missing values sort last and never pass a limit', () => {
  expect(run({})).toEqual(['C', 'A', 'B'])
  expect(run({}, false)).toEqual(['A', 'C', 'B'])
  expect(run({ roe: { min: 0.05, max: null } })).toEqual(['C', 'A'])
  expect(run({ sectors: ['Energy'], search: 'a' })).toEqual(['A', 'B'])
})
