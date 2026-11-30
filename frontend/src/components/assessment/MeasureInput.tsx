import { ChevronDown } from 'lucide-react'
import { useState } from 'react'
import { levelNames, levelTone } from '../../content/labels'
import { measureLevel, measureProblem } from '../../lib/levels'
import type { DeviceType, Measure } from '../../types/api'
import { StatusPill } from '../ui/StatusPill'

interface MeasureInputProps {
  measure: Measure
  value: number | undefined
  onChange(value: number | null): void
  deviceType?: DeviceType | null
}

const PLATFORMS: Record<DeviceType, string[]> = {
  mobile: ['iPhone', 'Samsung', 'Other Android'],
  laptop: ['MacBook', 'Windows'],
}

/** Platform whose steps open first: guessed from this browser, else the first one listed. */
function defaultPlatform(platforms: string[]) {
  const ua = navigator.userAgent
  const guess = /iPhone|iPad/.test(ua) ? 'iPhone' : /Android/.test(ua) ? 'Other Android' : /Mac/.test(ua) ? 'MacBook' : /Windows/.test(ua) ? 'Windows' : ''
  return platforms.includes(guess) ? guess : platforms[0]
}

/** A number the user reads from the device, with numbered steps showing where to find it. */
export function MeasureInput({ measure, value, onChange, deviceType }: MeasureInputProps) {
  // Only the steps for this kind of device; "Any device" steps always show.
  const all = Object.keys(measure.how_to)
  const forDevice = deviceType ? all.filter((p) => PLATFORMS[deviceType].includes(p)) : []
  const platforms = forDevice.length ? forDevice : all
  const [open, setOpen] = useState(false)
  const [platform, setPlatform] = useState(() => defaultPlatform(platforms))
  // The typed text is kept so an invalid entry stays visible with its error; only valid numbers are saved.
  const [text, setText] = useState(value === undefined ? '' : String(value))
  const problem = measureProblem(measure, text)
  const level = value === undefined ? null : measureLevel(measure, value)
  const errorId = `${measure.id}-error`
  const steps = measure.how_to[platform] ?? []

  return (
    <div className="rounded-lg border border-line bg-white p-4">
      <label className="block text-[14px] font-medium text-ink">
        {measure.label} <span className="font-normal text-muted">· optional</span>
        <span className="mt-2 flex flex-wrap items-center gap-2">
          <input
            type="number"
            inputMode={measure.integer ? 'numeric' : 'decimal'}
            min={measure.min_value}
            max={measure.max_value}
            step={measure.integer ? 1 : 'any'}
            value={text}
            aria-invalid={problem ? true : undefined}
            aria-describedby={problem ? errorId : undefined}
            onKeyDown={(e) => ['e', 'E', '+', '-'].includes(e.key) && e.preventDefault()}
            onChange={(e) => {
              setText(e.target.value)
              const invalid = measureProblem(measure, e.target.value)
              onChange(e.target.value === '' || invalid ? null : Number(e.target.value))
            }}
            className={`min-h-11 w-28 rounded-md border px-3 text-[16px] font-normal text-ink ${problem ? 'border-danger' : 'border-line'}`}
          />
          <span className="text-[14px] font-normal text-muted">{measure.unit}</span>
          {level !== null && !problem && (
            <StatusPill tone={levelTone(level)}>
              Level {level} · {levelNames[level]}
            </StatusPill>
          )}
        </span>
      </label>
      {problem && (
        <p id={errorId} role="alert" className="mt-1 text-[14px] text-danger">
          {problem}
        </p>
      )}

      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="mt-2 -ml-1 flex min-h-10 items-center gap-1 rounded px-1 text-[14px] text-accent"
      >
        How do I find this? <ChevronDown aria-hidden className={`size-4 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>

      {open && (
        <div className="mt-2 space-y-3">
          {platforms.length > 1 && (
            <div role="tablist" aria-label="Your device" className="flex flex-wrap gap-1.5">
              {platforms.map((p) => (
                <button
                  key={p}
                  type="button"
                  role="tab"
                  aria-selected={p === platform}
                  onClick={() => setPlatform(p)}
                  className={`min-h-9 rounded-full border px-3 text-[13px] transition-colors ${
                    p === platform ? 'border-ink bg-ink text-white' : 'border-line bg-white text-ink hover:border-neutral-400'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
          )}
          <ol className="relative space-y-2 pl-1" aria-label={`Steps for ${platform}`}>
            {steps.map((step, i) => (
              <li key={step} className="relative flex gap-3">
                {i < steps.length - 1 && <span aria-hidden className="absolute top-6 bottom-[-8px] left-[11px] w-px bg-line" />}
                <span
                  className={`relative flex size-6 shrink-0 items-center justify-center rounded-full text-[12px] font-medium ${
                    i === steps.length - 1 ? 'bg-accent text-white' : 'bg-faint text-ink'
                  }`}
                >
                  {i + 1}
                </span>
                <span className="pt-0.5 text-[14px] text-ink">{step}</span>
              </li>
            ))}
          </ol>
          <p className="text-[13px] text-muted">Can’t find it? Leave the box empty — the level you choose is used instead.</p>
        </div>
      )}
    </div>
  )
}
