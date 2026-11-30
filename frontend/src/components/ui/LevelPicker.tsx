import { useId, useState } from 'react'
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
  /** Level suggested by the AI, marked on the scale. */
  suggested?: number | null
}

/**
 * A 0–4 scale as one row of colored steps. Only the description of the chosen (or hovered) level is shown,
 * so people and the AI rate with the same words without reading five paragraphs.
 */
export function LevelPicker({ legend, hint, anchors, levels = [0, 1, 2, 3, 4], value, onChange, suggested }: LevelPickerProps) {
  const name = useId()
  const [preview, setPreview] = useState<number | null>(null)
  const shown = preview ?? value
  return (
    <fieldset className="min-w-0">
      <legend className="mb-1 flex items-center gap-1 text-[15px] font-medium text-ink">
        {legend} <InfoTip term="level" label="level" />
      </legend>
      {hint && <p className="mb-2 text-[14px] text-muted">{hint}</p>}
      <div className="grid gap-1.5" style={{ gridTemplateColumns: `repeat(${levels.length}, minmax(0, 1fr))` }} onMouseLeave={() => setPreview(null)}>
        {levels.map((level) => {
          const checked = value === level
          const tone = toneClasses[levelTone(level)]
          return (
            <label key={level} className="relative" onMouseEnter={() => setPreview(level)}>
              <input
                type="radio"
                name={name}
                checked={checked}
                onChange={() => onChange(level)}
                onFocus={() => setPreview(level)}
                onBlur={() => setPreview(null)}
                className="peer sr-only"
              />
              <span
                className={`flex min-h-14 cursor-pointer flex-col items-center justify-center rounded-md border text-center transition-colors peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent ${
                  checked ? `border-transparent ${tone.dot} text-white` : `border-line bg-white text-ink hover:border-neutral-400`
                }`}
              >
                <span className="text-[17px] leading-none font-semibold">{level}</span>
                <span className={`mt-1 text-[11px] leading-none ${checked ? 'text-white/90' : 'text-muted'}`}>{levelNames[level]}</span>
              </span>
              {suggested === level && (
                <span className="mt-1 block text-center text-[11px] text-muted" aria-label="AI suggestion">
                  ▲ AI
                </span>
              )}
            </label>
          )
        })}
      </div>
      <p className={`mt-2 min-h-11 rounded-md px-3 py-2 text-[14px] ${shown !== null ? toneClasses[levelTone(shown)].tile + ' text-ink' : 'bg-faint text-muted'}`} aria-live="polite">
        {shown !== null ? (
          <>
            <span className="font-medium">Level {shown}:</span> {anchors[shown]}
          </>
        ) : (
          'Pick the level that fits best. Hover or focus a level to see what it means.'
        )}
      </p>
    </fieldset>
  )
}
