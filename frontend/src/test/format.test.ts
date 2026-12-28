import { byUnit, compactMoney, day, millions, money, percent, signedMoney } from '@/utils/format'

describe('formatting', () => {
  it('shows a dash for missing values, never zero', () => {
    for (const f of [money, compactMoney, percent, millions, signedMoney]) expect(f(null)).toBe('–')
    expect(byUnit(Number.NaN, 'percent')).toBe('–')
  })
  it('scales money', () => {
    expect(compactMoney(11_823_000_000)).toBe('$11.8bn')
    expect(compactMoney(-936_300_000)).toBe('-$936m')
    expect(compactMoney(950)).toBe('$950')
    expect(compactMoney(5e9, 'INR')).toContain('5.00bn')
  })
  it('signs changes and avoids negative zero', () => {
    expect(percent(0.0512, 1, true)).toBe('+5.1%')
    expect(percent(-0.00001, 1, true)).toBe('0.0%')
    expect(signedMoney(-5)).toBe('-$5.00')
  })
  it('uses accounting brackets in statements', () => expect(millions(-12_340_000)).toBe('(12.3)'))
  it('keeps calendar days fixed in any time zone', () => expect(day('2026-01-01')).toBe('1 Jan 2026'))
})
