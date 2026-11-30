import { ChevronDown } from 'lucide-react'
import { levelNames } from '../../content/labels'
import { measureLevel } from '../../lib/levels'
import type { Measure } from '../../types/api'

interface MeasureInputProps {
  measure: Measure
  value: number | undefined
  onChange(value: number | null): void
}

/** A number the user reads from the device, with step-by-step help on where to find it. */
export function MeasureInput({ measure, value, onChange }: MeasureInputProps) {
  const level = value === undefined ? null : measureLevel(measure, value)
  return (
    <div className="rounded-md border border-line p-3">
      <label className="block text-[14px] font-medium text-ink">
        {measure.label} <span className="font-normal text-muted">(optional)</span>
        <span className="mt-1 flex items-center gap-2">
          <input
            type="number"
            inputMode="decimal"
            min={0}
            value={value ?? ''}
            onChange={(e) => onChange(e.target.value === '' ? null : Number(e.target.value))}
            className="min-h-11 w-32 rounded-md border border-line px-3 text-[15px] font-normal text-ink"
          />
          <span className="text-[14px] font-normal text-muted">{measure.unit}</span>
          {level !== null && (
            <span className="text-[14px] font-normal text-ink">
              → level {level} ({levelNames[level]})
            </span>
          )}
        </span>
      </label>
      <details className="group mt-2 text-[14px]">
        <summary className="flex min-h-9 cursor-pointer list-none items-center gap-1 text-accent">
          How do I find this? <ChevronDown aria-hidden className="size-4 transition-transform group-open:rotate-180" />
        </summary>
        <dl className="mt-1 space-y-1.5">
          {Object.entries(measure.how_to).map(([platform, steps]) => (
            <div key={platform}>
              <dt className="font-medium text-ink">{platform}</dt>
              <dd className="text-muted">{steps}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-2 text-muted">Leave it empty if your device does not show it.</p>
      </details>
    </div>
  )
}
