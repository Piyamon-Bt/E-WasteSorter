import { describe, expect, it } from 'vitest'
import type { Measure } from '../types/api'
import { measureLevel, measureProblem } from './levels'

const battery: Measure = {
  id: 'battery_health_pct', label: 'Battery maximum capacity', unit: '%', higher_is_better: true, how_to: {},
  min_value: 1, max_value: 100, integer: false,
  bands: [
    { at_least: 85, at_most: null, level: 0 }, { at_least: 80, at_most: null, level: 1 },
    { at_least: 70, at_most: null, level: 2 }, { at_least: 60, at_most: null, level: 3 }, { at_least: 0, at_most: null, level: 4 },
  ],
}
const pixels: Measure = { ...battery, id: 'dead_pixels', unit: 'dots', min_value: 0, max_value: 10000, integer: true, bands: [] }

describe('measurement input', () => {
  it('rejects impossible values', () => {
    expect(measureProblem(battery, '120')).toMatch(/1 to 100/)
    expect(measureProblem(battery, '0')).toMatch(/1 to 100/)
    expect(measureProblem(pixels, '2.5')).toMatch(/whole number/)
    expect(measureProblem(battery, 'abc')).toMatch(/number/)
    expect(measureProblem(pixels, 'ctrl')).toMatch(/number/)
    expect(measureProblem(battery, '1e2')).toMatch(/number/)
    expect(measureProblem(battery, '-5')).toMatch(/number/)
  })

  it('accepts empty and valid values', () => {
    expect(measureProblem(battery, '')).toBeNull()
    expect(measureProblem(battery, '100')).toBeNull()
    expect(measureProblem(battery, '76.5')).toBeNull()
    expect(measureLevel(battery, 76)).toBe(2)
  })
})
