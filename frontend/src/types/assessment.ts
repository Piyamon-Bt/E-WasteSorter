// Browser-side assessment types. Assessment data lives only in memory.

export type SectionId = 'device' | 'analyze' | 'review' | 'functionality' | 'identity' | 'location' | 'results'

import type { ImageQualityIssue, PhotoQuality } from './api'

export type { DeviceType } from './api'

export type AsyncStatus = 'idle' | 'processing' | 'complete' | 'failed'

/** A device photo assigned to a view slot. Never mixed with editorial assets. */
export interface SlotPhoto {
  id: string
  file: File
  /** Temporary object URL — revoked when the photo is removed or replaced. */
  url: string
  /** Required view id (e.g. "front") or "detail" for extra close-ups. */
  slot: string
  width: number
  height: number
  /** False when this browser cannot display the file (e.g. HEIC outside Safari). The backend still checks it. */
  preview: boolean
  /** Result of the local sharpness/framing check, filled in shortly after the photo is added. */
  check?: { status: 'checking' | 'done' | 'unavailable'; quality: PhotoQuality | null; issues: ImageQualityIssue[] }
}

export interface ReviewDraft {
  response: 'agree' | 'disagree' | 'unsure' | null
  note: string
  extraPhotos: SlotPhoto[]
  followUpStatus: AsyncStatus
  followUpError: string | null
  /** Increases with every re-check request; only the latest request's response is applied. */
  followUpSeq: number
  /** The user's own level (0–4) when they disagree with the AI's level. */
  userSeverity: number | null
}
