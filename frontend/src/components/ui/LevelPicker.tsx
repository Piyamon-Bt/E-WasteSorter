import { useId } from 'react'
import { levelNames, levelTone } from '../../content/labels'
import { toneClasses } from '../../lib/tones'

interface LevelPickerProps {
  legend: string
  hint?: string
  /** Five anchor texts, level 0 to 4. */
  anchors: string[]
  /** Levels the user may pick (e.g. 1–4 for a failed check). */
  levels?: number[]
  value: number | null
  onChange(level: number): void
  /** Level suggested by the AI, marked in the list. */
  suggested?: number | null
}

/** Radio list of the shared 0–4 anchors, so people and the AI rate with the same words. */
export function LevelPicker({ legend, hint, anchors, levels = [0, 1, 2, 3, 4], value, onChange, suggested }: LevelPickerProps) {
  const name = useId()
  return (
    <fieldset className="min-w-0">
      <legend className="mb-1 text-[15px] font-medium text-ink">{legend}</legend>
      {hint && <p className="mb-2 text-[14px] text-muted">{hint}</p>}
      <div className="space-y-1.5">
        {levels.map((level) => {
          const checked = value === level
          const tone = toneClasses[levelTone(level)]
          return (
            <label
              key={level}
              className={`flex min-h-11 cursor-pointer items-start gap-3 rounded-md border px-3 py-2 text-[14px] transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent ${
                checked ? 'border-ink bg-faint' : 'border-line hover:border-neutral-400'
              }`}
            >
              <input type="radio" name={name} checked={checked} onChange={() => onChange(level)} className="mt-1 accent-ink" />
              <span className="min-w-0">
                <span className="flex flex-wrap items-center gap-2 font-medium text-ink">
                  <span className={`inline-flex size-5 items-center justify-center rounded-full text-[12px] text-white ${tone.dot}`}>
                    {level}
                  </span>
                  {levelNames[level]}
                  {suggested === level && <span className="text-[12px] font-normal text-muted">(AI suggestion)</span>}
                </span>
                <span className="block text-muted">{anchors[level]}</span>
              </span>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
