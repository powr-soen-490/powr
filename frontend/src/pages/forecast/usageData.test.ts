// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { addDays, dailyHistory, formatAmount, percentChange, summarize, trend } from './usageData'
import { OVERVIEW } from './usageFixture'

const [feta, , , lamb] = OVERVIEW.ingredients
const ends = { trainingEnd: '2026-12-09', historyEnd: '2026-12-09' }

describe('formatAmount', () => {
  it('rounds kg and L to one decimal, small amounts to two, and counts to whole', () => {
    expect(formatAmount(12.345, 'kg')).toBe('12.3 kg')
    expect(formatAmount(8, 'L')).toBe('8 L')
    expect(formatAmount(0.04, 'kg')).toBe('0.04 kg')
    expect(formatAmount(1234.5, 'kg')).toBe('1,234.5 kg')
    expect(formatAmount(80.6, 'each')).toBe('81 each')
  })
})

describe('addDays', () => {
  it('moves across months and years without time zone surprises', () => {
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01')
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28')
  })
})

describe('percentChange and trend', () => {
  it('is null (new, going up) when nothing was used before', () => {
    expect(percentChange(5, 0)).toBeNull()
    expect(percentChange(0, 0)).toBe(0)
    expect(trend(null)).toBe('up')
  })

  it('calls small moves steady', () => {
    expect(trend(percentChange(8, 7))).toBe('up')
    expect(trend(percentChange(160, 161))).toBe('steady')
    expect(trend(percentChange(4, 4.2))).toBe('down')
  })
})

describe('summarize', () => {
  it('adds the forecast days after training and compares them with the same days before', () => {
    const week = summarize(feta, ends, 7)
    expect(week.days.map((day) => day.date)).toEqual([
      '2026-12-10',
      '2026-12-11',
      '2026-12-12',
      '2026-12-13',
      '2026-12-14',
      '2026-12-15',
      '2026-12-16',
    ])
    expect(week.days.filter((day) => day.busy).map((day) => day.date)).toEqual(['2026-12-13'])
    expect([week.unit, week.needed, week.last, week.change]).toEqual(['kg', 8, 7, 14])
    expect(summarize(feta, ends, 14).needed).toBe(15)
  })

  it('counts days the forecast leaves out as zero and has no history when none was imported', () => {
    const short = { ...feta, forecast: feta.forecast.slice(0, 2) }
    expect(summarize(short, ends, 7).needed).toBe(2)
    expect(summarize(lamb, { ...ends, historyEnd: null }, 7).last).toBe(0)
  })
})

describe('dailyHistory', () => {
  it('gives the 30 days up to the last import, with zero on days without usage', () => {
    const sparse = { ...feta, history: [{ business_date: '2026-12-08', quantity: '1500' }] }
    const days = dailyHistory(sparse, '2026-12-09')
    expect(days).toHaveLength(30)
    expect([days[0].date, days[29].date]).toEqual(['2026-11-10', '2026-12-09'])
    expect(days.slice(27).map((day) => day.value)).toEqual([0, 1.5, 0])
  })
})
