import { parseCommand } from '@/utils/commands'
import { toCsv } from '@/utils/download'
import { isReversed, toFilters, toRangeText } from '@/utils/filters'
import { rebase } from '@/utils/series'

it('converts typed limits to API units and back', () => {
  const text = { roe: { min: '15', max: '' }, market_cap: { min: '', max: '10' } }
  const filters = toFilters('x', [], text)
  expect(filters.roe).toEqual({ min: 0.15, max: null })
  expect(filters.market_cap?.max).toBe(10e9)
  expect(filters.pe).toBeUndefined()
  expect(toRangeText(filters)).toEqual(text)
})

it('spots reversed ranges only when both ends are set', () => {
  expect(isReversed({ min: '9', max: '10' })).toBe(false)
  expect(isReversed({ min: '10', max: '9' })).toBe(true)
  expect(isReversed({ min: '10', max: '' })).toBe(false)
})

it('reads terminal-style commands', () => {
  expect(parseCommand('hldn fs')).toMatchObject({ term: 'hldn', view: { code: 'FS' } })
  expect(parseCommand('financial ai')).toMatchObject({ term: 'financial', view: { code: 'AI' } })
  expect(parseCommand('fs').view).toBeUndefined()
})

it('starts the visible window at zero', () => {
  const point = (r: number) => ({ date: `d${r}`, value: 0, invested: 0, return: r, benchmark: r / 2, drawdown: 0 })
  const all = [point(0), point(0.1), point(0.21)]
  expect(rebase(all, 1)).toHaveLength(2)
  expect(rebase(all, 1)[0].portfolio).toBe(0)
  expect(rebase(all, 1)[1].portfolio).toBeCloseTo(0.1)
  expect(rebase(all, 99)[2].portfolio).toBeCloseTo(0.21)
})

it('escapes CSV and defuses formulas', () => {
  expect(toCsv([['a "b"', 1, null], ['=HYPERLINK(1)', -2, '']])).toBe('"a ""b""",1,\r\n"\'=HYPERLINK(1)",-2,""')
})
