import { CheckCircle2, Loader2 } from 'lucide-react'
import type { SlotPhoto } from '../../types/assessment'

/** Result of the local sharpness and framing check shown under a photo right after it is added. */
export function PhotoCheckStatus({ photo }: { photo: SlotPhoto }) {
  const check = photo.check
  if (!check || check.status === 'unavailable') return null
  if (check.status === 'checking') {
    return (
      <p className="mt-1 flex items-center gap-2 text-[14px] text-muted" aria-live="polite">
        <Loader2 aria-hidden className="size-3.5 animate-spin motion-reduce:animate-none" /> Checking sharpness and framing…
      </p>
    )
  }
  const blocking = check.issues.filter((i) => i.blocking)
  const warnings = check.issues.filter((i) => !i.blocking)
  if (!blocking.length && !warnings.length) {
    return (
      <p className="mt-1 flex items-center gap-1.5 text-[14px] text-success" aria-live="polite">
        <CheckCircle2 aria-hidden className="size-4" /> Sharp and well framed
        {check.quality?.sharpness != null && <span className="text-muted">({Math.round(check.quality.sharpness * 100)}% sharp)</span>}
      </p>
    )
  }
  return (
    <ul className="mt-1 space-y-1 text-[14px]" aria-live="polite">
      {blocking.map((i) => (
        <li key={i.problem} className="text-danger">
          Retake this photo: {i.problem}
        </li>
      ))}
      {warnings.map((i) => (
        <li key={i.problem} className="text-warning">
          Check: {i.problem} You can keep it, but results for this view will be less certain.
        </li>
      ))}
    </ul>
  )
}
