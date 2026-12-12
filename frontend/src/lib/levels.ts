import type { Measure } from '../types/api'

/** Level a standard measurement maps to, using the same bands as the backend. */
export function measureLevel(m: Measure, value: number): number | null {
  for (const b of m.bands) {
    if (b.at_least !== null && value >= b.at_least) return b.level
    if (b.at_most !== null && value <= b.at_most) return b.level
  }
  return null
}

/** Why a typed value is not valid for this measurement, or null. Mirrors the backend check. */
export function measureProblem(m: Measure, raw: string): string | null {
  if (raw.trim() === '') return null
  // Digits with an optional decimal point only: rejects "ctrl", "1e3", "+5" and "-5".
  if (!/^\d+(\.\d+)?$/.test(raw.trim())) return 'Enter a number only, like 85.'
  const value = Number(raw)
  if (value < m.min_value || value > m.max_value) return `Enter ${m.min_value} to ${m.max_value} ${m.unit}.`
  if (m.integer && !Number.isInteger(value)) return `Enter a whole number of ${m.unit}.`
  return null
}
