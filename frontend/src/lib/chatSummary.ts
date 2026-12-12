import type { CheckSummary } from '../types/api'

/** True when a check chat's summary is already part of the recorded answer for that check. */
export function summaryApplied(summary: CheckSummary | null | undefined, answer: { details?: string[]; level?: number | null } | undefined) {
  return !!summary && answer?.details === summary.details && (summary.suggested_level === null || answer?.level === summary.suggested_level)
}
