// Functional English labels shared across components.

import type { Tone } from '../lib/tones'
import type { Action, AdviceKind, CheckAnswer, CheckStatus, Grade, ObservationKind, PriceType, UserResponse } from '../types/api'

export const kindLabels: Record<ObservationKind, string> = {
  suspected_safety_risk: 'Suspected safety risk',
  physical_damage: 'Physical damage',
  cosmetic_wear: 'Cosmetic wear',
  unassessable: 'Not assessable',
}

export const kindOrder: ObservationKind[] = ['suspected_safety_risk', 'physical_damage', 'cosmetic_wear', 'unassessable']

export const responseLabels: Record<UserResponse, string> = {
  agree: 'Agree',
  disagree: 'Disagree',
  unsure: 'Unsure',
}

export const answerLabels: Record<CheckAnswer, string> = {
  pass: 'Pass',
  fail: 'Fail',
  unsure: 'Unsure',
  unable: 'Unable to test',
}

export const checkStatusLabels: Record<CheckStatus, string> = {
  ...answerLabels,
  not_answered: 'Not answered',
  unavailable_power_failed: 'Unavailable (did not power on)',
  blocked_by_safety: 'Stopped for safety',
}

export const priceTypeLabels: Record<PriceType, string> = {
  asking_price: 'Asking price (active listing)',
  completed_sale: 'Completed sale',
  buyback_offer: 'Buyback offer',
  part_price: 'Part price',
  repair_labor: 'Repair labor',
  repair_quote: 'Repair quote (part + labor)',
  deduction: 'Shop deduction for a defect',
}

export const actionLabels: Record<Action, string> = {
  reuse: 'Keep using it (reuse)',
  resell_as_is: 'Resell as-is',
  repair_then_reuse: 'Repair, then keep using',
  repair_then_resell: 'Repair, then resell',
  recycle: 'Recycle',
}

export const serviceCategoryLabels = {
  repair: 'Repair',
  buyback: 'Buyback',
  recycling: 'Recycling',
} as const

/** Countries offered in the picker. Any ISO 3166-1 alpha-2 code can also be typed. */
export const countries: { code: string; name: string }[] = [
  { code: 'TH', name: 'Thailand' },
  { code: 'MY', name: 'Malaysia' },
  { code: 'SG', name: 'Singapore' },
  { code: 'VN', name: 'Vietnam' },
  { code: 'ID', name: 'Indonesia' },
  { code: 'PH', name: 'Philippines' },
  { code: 'JP', name: 'Japan' },
  { code: 'KR', name: 'South Korea' },
  { code: 'IN', name: 'India' },
  { code: 'AU', name: 'Australia' },
  { code: 'GB', name: 'United Kingdom' },
  { code: 'DE', name: 'Germany' },
  { code: 'US', name: 'United States' },
  { code: 'CA', name: 'Canada' },
]

export function formatMoney(m: { min: number; max: number; currency: string } | null): string {
  if (!m) return 'Insufficient data'
  const f = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 0 })
  return m.min === m.max ? `${m.currency} ${f(m.min)}` : `${m.currency} ${f(m.min)} – ${f(m.max)}`
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })
}

/** Shared 0–4 severity scale; the anchors per part and per check come from the backend. */
export const levelNames = ['None', 'Minor', 'Moderate', 'Major', 'Severe']

export function levelTone(level: number | null | undefined): Tone {
  if (level === null || level === undefined) return 'neutral'
  return level <= 1 ? 'good' : level === 2 ? 'warn' : 'bad'
}

export const adviceLabels: Record<AdviceKind, { label: string; tone: Tone }> = {
  inspect_first: { label: 'Inspect first', tone: 'bad' },
  repair: { label: 'Repair to keep using', tone: 'warn' },
  worth_for_resale: { label: 'Worth repairing before selling', tone: 'good' },
  depends_on_option: { label: 'Depends on the repair option', tone: 'warn' },
  not_worth_for_resale: { label: 'Not worth repairing to sell', tone: 'neutral' },
  optional: { label: 'Optional', tone: 'neutral' },
  not_needed: { label: 'No repair needed', tone: 'good' },
  get_quote: { label: 'Get a quote first', tone: 'neutral' },
}

export const gradeTone: Record<Grade, Tone> = { A: 'good', B: 'good', C: 'warn', D: 'bad' }
