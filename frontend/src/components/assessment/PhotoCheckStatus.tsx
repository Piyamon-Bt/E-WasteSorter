import { CheckCircle2, Lightbulb, Loader2 } from 'lucide-react'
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
  const tips = check.quality?.tips ?? []
  // Framing counts as checked only when the detector ran and found the device (edge views skip it).
  const framed = !!check.quality?.checked_with.includes('device detector') && check.quality?.device_found === true
  const tipList = tips.map((t) => (
    <li key={t} className="flex items-start gap-1.5 text-muted">
      <Lightbulb aria-hidden className="mt-0.5 size-3.5 shrink-0" /> Tip: {t}
    </li>
  ))
  if (!blocking.length && !warnings.length) {
    return (
      <ul className="mt-1 space-y-1 text-[14px]" aria-live="polite">
        <li className="flex items-center gap-1.5 text-success">
          <CheckCircle2 aria-hidden className="size-4" /> {framed ? 'Sharp and well framed' : 'Sharp'}
          {check.quality?.sharpness != null && <span className="text-muted">({Math.round(check.quality.sharpness * 100)}% sharp)</span>}
        </li>
        {tipList}
      </ul>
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
      {tipList}
    </ul>
  )
}
