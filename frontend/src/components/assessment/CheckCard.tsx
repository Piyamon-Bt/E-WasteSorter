import {
  Ban,
  Battery,
  BatteryCharging,
  Camera,
  Check,
  CircleHelp,
  Keyboard,
  LockKeyhole,
  Monitor,
  MousePointer2,
  Pointer,
  Power,
  Usb,
  Volume2,
  X,
  type LucideIcon,
} from 'lucide-react'
import { answerLabels } from '../../content/labels'
import { toneClasses, type Tone } from '../../lib/tones'
import { useAssessment } from '../../state/AssessmentContext'
import type { AccessoryCheck, CheckAnswer, CheckDefinition } from '../../types/api'
import { ChoiceGroup } from '../ui/ChoiceGroup'
import { LevelPicker } from '../ui/LevelPicker'
import { MeasureInput } from './MeasureInput'

const checkIcons: Record<string, LucideIcon> = {
  power_on: Power,
  account_lock: LockKeyhole,
  charging: BatteryCharging,
  battery: Battery,
  display: Monitor,
  touch: Pointer,
  keyboard: Keyboard,
  touchpad: MousePointer2,
  sound: Volume2,
  microphone_camera: Camera,
  ports: Usb,
}

const answers: { value: CheckAnswer; icon: LucideIcon; tone: Tone }[] = [
  { value: 'pass', icon: Check, tone: 'good' },
  { value: 'fail', icon: X, tone: 'bad' },
  { value: 'unsure', icon: CircleHelp, tone: 'warn' },
  { value: 'unable', icon: Ban, tone: 'neutral' },
]

const accessoryOptions: { value: AccessoryCheck; label: string }[] = [
  { value: 'known_working', label: 'One I know works' },
  { value: 'unverified', label: 'Only the original / not sure' },
]

/** One functional check: icon, short instruction, four answer buttons, then level and measurements when needed. */
export function CheckCard({ check, unavailable }: { check: CheckDefinition; unavailable: boolean }) {
  const { state, actions } = useAssessment()
  const answer = state.checkAnswers[check.id]
  const Icon = checkIcons[check.id] ?? CircleHelp
  const selected = answers.find((a) => a.value === answer?.answer)

  return (
    <li
      className={`rounded-lg border border-line border-l-4 bg-white p-4 sm:p-5 ${
        selected ? toneClasses[selected.tone].border : 'border-l-line'
      } ${unavailable ? 'opacity-50' : ''}`}
    >
      <div className="flex items-start gap-3">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-faint text-ink">
          <Icon aria-hidden className="size-5" />
        </span>
        <div className="min-w-0">
          <h4 className="text-[16px] font-medium text-ink">{check.label}</h4>
          <p className="text-[14px] text-muted">
            {unavailable ? 'Unavailable: the device did not power on.' : check.instructions}
          </p>
        </div>
      </div>

      {!unavailable && (
        <div className="mt-4 space-y-4">
          <fieldset>
            <legend className="sr-only">{check.label}: result</legend>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {answers.map(({ value, icon: AIcon, tone }) => {
                const checked = answer?.answer === value
                return (
                  <label key={value} className="relative">
                    <input
                      type="radio"
                      name={`check-${check.id}`}
                      value={value}
                      checked={checked}
                      onChange={() => actions.answerCheck(check.id, value)}
                      className="peer sr-only"
                    />
                    <span
                      className={`flex min-h-11 cursor-pointer items-center justify-center gap-1.5 rounded-md border px-2 text-[14px] transition-colors peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent ${
                        checked ? `border-transparent ${toneClasses[tone].pill} font-medium` : 'border-line text-ink hover:border-neutral-400'
                      }`}
                    >
                      <AIcon aria-hidden className="size-4" />
                      {answerLabels[value]}
                    </span>
                  </label>
                )
              })}
            </div>
          </fieldset>

          {answer?.answer === 'fail' && check.anchors.length === 5 && (
            <LevelPicker
              legend="How bad is it?"
              anchors={check.anchors}
              levels={[1, 2, 3, 4]}
              value={answer.level ?? null}
              onChange={(level) => actions.setCheckLevel(check.id, level)}
            />
          )}

          {check.id === 'charging' && answer?.answer === 'fail' && (
            <ChoiceGroup
              legend="Which charger and cable did you test with?"
              hint="A charger you know works rules out the charger. Otherwise, try one before buying anything."
              name="charging-accessory"
              value={answer.accessory_check ?? null}
              options={accessoryOptions}
              onChange={(v) => actions.setAccessoryCheck(check.id, v)}
            />
          )}

          {check.measures.length > 0 && (
            <div className="grid gap-3 md:grid-cols-2">
              {check.measures.map((m) => (
                <MeasureInput
                  key={m.id}
                  measure={m}
                  value={answer?.measurements?.[m.id]}
                  onChange={(v) => actions.setMeasurement(check.id, m.id, v)}
                  deviceType={state.deviceType}
                />
              ))}
            </div>
          )}

          {(answer?.answer === 'fail' || answer?.answer === 'unsure') && (
            <label className="block text-[14px] text-muted">
              What happened? (optional)
              <input
                value={answer.note}
                maxLength={500}
                onChange={(e) => actions.setCheckNote(check.id, e.target.value)}
                className="mt-1 min-h-11 w-full rounded-md border border-line px-3 text-[15px] text-ink"
              />
            </label>
          )}
        </div>
      )}
    </li>
  )
}
