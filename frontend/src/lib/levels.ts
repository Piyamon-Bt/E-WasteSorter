import type { Measure } from '../types/api'

/** Level a standard measurement maps to, using the same bands as the backend. */
export function measureLevel(m: Measure, value: number): number | null {
  for (const b of m.bands) {
    if (b.at_least !== null && value >= b.at_least) return b.level
    if (b.at_most !== null && value <= b.at_most) return b.level
  }
  return null
}
