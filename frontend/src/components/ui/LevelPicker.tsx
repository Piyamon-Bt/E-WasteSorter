import { useId } from 'react'
import { levelNames, levelTone } from '../../content/labels'
import { toneClasses } from '../../lib/tones'
import { InfoTip } from './InfoTip'

interface LevelPickerProps {
  legend: string
  hint?: string
  /** Five anchor texts, level 0 to 4. */
  anchors: string[]
  /** Levels the user may pick (e.g. 1–4 for a failed check). */
  levels?: number[]
  value: number | null
  onChange(level: number): void
  /** Level suggested by the AI, marked in the guide. */
  suggested?: number | null
}

/**
 * A 0–4 scale where every level's meaning is visible before choosing: each row is the level,
 * its name and what it looks like. People and the AI rate with the same words.
 */
export function LevelPicker({ legend, hint, anchors, levels = [0, 1, 2, 3, 4], value, onChange, suggested }: LevelPickerProps) {
  const name = useId()
  return (
    <fieldset className="min-w-0">
      <legend className="mb-1 flex items-center gap-1 text-[15px] font-medium text-ink">
        {legend} <InfoTip term="level" label="level" />
      </legend>
      {hint && <p className="mb-2 text-[14px] text-muted">{hint}</p>}
      <div className="overflow-hidden rounded-md border border-line">
        {levels.map((level) => {
          const checked = value === level
          const tone = toneClasses[levelTone(level)]
          return (
            <label
              key={level}
              className={`flex min-h-11 cursor-pointer items-center gap-3 border-b border-line px-3 py-2 text-[14px] last:border-b-0 has-[:focus-visible]:outline-2 has-[:focus-visible]:-outline-offset-2 has-[:focus-visible]:outline-accent ${
                checked ? tone.tile : 'bg-white hover:bg-faint'
              }`}
            >
              <input type="radio" name={name} checked={checked} onChange={() => onChange(level)} className="sr-only" />
              <span
                aria-hidden
                className={`flex size-7 shrink-0 items-center justify-center rounded-full text-[13px] font-semibold ${
                  checked ? `${tone.dot} text-white` : `border ${tone.text} border-current`
                }`}
              >
                {level}
              </span>
              <span className="min-w-0 flex-1">
                <span className="font-medium text-ink">{levelNames[level]}</span>
                <span className="text-muted"> — {anchors[level]}</span>
              </span>
              {suggested === level && (
                <span className="shrink-0 rounded-full bg-faint px-2 py-0.5 text-[12px] text-muted">AI</span>
              )}
              {checked && <span className="sr-only">(selected)</span>}
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
