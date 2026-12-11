import { useState, type ReactNode } from 'react'
import { useAssessment } from '../../state/AssessmentContext'
import type { DeviceExtras, PartName, ThreeURow } from '../../types/api'

const field = 'mt-1 min-h-11 w-full rounded-md border border-line bg-white px-3 text-[15px] text-ink'

const PARTS: { id: PartName; label: string }[] = [
  { id: 'display', label: 'Display' },
  { id: 'battery', label: 'Battery' },
  { id: 'camera', label: 'Camera' },
  { id: 'logic_board', label: 'Logic board' },
]

// 3uTools cannot read the screen's serial number, so there is no screen row.
const THREE_U_ROWS: { id: ThreeURow; label: string }[] = [
  { id: 'battery', label: 'Battery serial number' },
  { id: 'rear_camera', label: 'Rear camera' },
  { id: 'front_camera', label: 'Front camera' },
  { id: 'biometric', label: 'Touch ID / Face ID' },
  { id: 'mainboard', label: 'Main (mainboard) serial number' },
  { id: 'storage', label: 'Hard disk capacity' },
  { id: 'colour', label: 'Device colour' },
]

function Select<T extends string>({
  label,
  value,
  options,
  onChange,
  hint,
}: {
  label: string
  value: T | null | undefined
  options: { value: T; label: string }[]
  onChange: (v: T | null) => void
  hint?: ReactNode
}) {
  return (
    <label className="block text-[14px] text-muted">
      {label}
      <select value={value ?? ''} onChange={(e) => onChange((e.target.value || null) as T | null)} className={field}>
        <option value="">Not answered</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      {hint && <span className="mt-1 block text-[13px]">{hint}</span>}
    </label>
  )
}

/**
 * Optional details that make the buyback estimate more exact: sales region, genuine parts, a 3uTools
 * report and update support. Everything is read by the user from the device; nothing is verified.
 */
export function DeviceDetailsForm({ isIphone }: { isIphone: boolean }) {
  const { state, actions } = useAssessment()
  const x = state.extras
  const set = (patch: DeviceExtras) => actions.setExtras(patch)
  const laptop = state.deviceType === 'laptop'
  // Typed text is kept here so a half-typed year is not wiped; only a valid year is stored.
  const [year, setYear] = useState(x.release_year ? String(x.release_year) : '')

  return (
    <fieldset className="space-y-6 rounded-lg border border-line p-5">
      <legend className="px-2 text-[16px] font-medium text-ink">More details (optional)</legend>
      <p className="text-[14px] text-muted">
        Each answer makes the shop price estimate more exact. Skip anything you cannot check.
      </p>

      {isIphone && (
        <>
          <label className="block text-[14px] text-muted">
            Model number (shows the country it was sold in)
            <input
              value={x.model_number ?? ''}
              maxLength={20}
              placeholder="e.g. MTP03TH/A"
              onChange={(e) => set({ model_number: e.target.value.toUpperCase() || null })}
              className={`${field} uppercase tabular-nums`}
            />
            <span className="mt-1 block text-[13px]">
              Settings → General → About → Model Number. Use the one that ends in “/A” (tap the number if it starts with A). The
              letters just before “/A” are the country, for example <span className="text-ink">TH</span> in MTP03
              <span className="text-ink">TH</span>/A.
            </span>
          </label>

          <div className="space-y-3">
            <Select
              label="Parts and Service History"
              value={x.parts_history}
              onChange={(v) => set({ parts_history: v, parts: v === 'has_issue' ? x.parts : {} })}
              options={[
                { value: 'not_shown', label: 'The page is not shown' },
                { value: 'all_genuine', label: 'Every part says Genuine Apple Part' },
                { value: 'has_issue', label: 'A part says Unknown Part or Used' },
              ]}
              hint="Settings → General → About. The section only appears if a part was replaced, or on recent iOS versions."
            />
            {x.parts_history === 'has_issue' && (
              <div className="grid gap-3 sm:grid-cols-2">
                {PARTS.map((p) => (
                  <Select
                    key={p.id}
                    label={p.label}
                    value={x.parts?.[p.id]}
                    onChange={(v) => {
                      const parts = { ...x.parts }
                      if (v) parts[p.id] = v
                      else delete parts[p.id]
                      set({ parts })
                    }}
                    options={[
                      { value: 'unknown', label: 'Unknown Part' },
                      { value: 'used', label: 'Used (genuine, from another iPhone)' },
                    ]}
                  />
                ))}
              </div>
            )}
          </div>

          <Select
            label="True Tone"
            value={x.true_tone}
            onChange={(v) => set({ true_tone: v })}
            options={[
              { value: 'works', label: 'The True Tone switch is there' },
              { value: 'missing', label: 'There is no True Tone switch' },
              { value: 'not_available', label: 'This model never had True Tone (before iPhone 8)' },
            ]}
            hint="Open Control Centre, press and hold the brightness slider. A missing True Tone switch can mean the screen is not genuine."
          />

          <details className="rounded-md border border-line p-4">
            <summary className="cursor-pointer text-[15px] font-medium text-ink">I ran 3uTools on a computer</summary>
            <p className="mt-3 text-[14px] text-muted">
              In 3uTools open iDevice → View Verification Report, then copy what each row shows. 3uTools is not made by Apple
              and cannot check the screen, so Apple’s own Parts and Service History is used first when both are filled in.
            </p>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              {THREE_U_ROWS.map((r) => (
                <Select
                  key={r.id}
                  label={r.label}
                  value={x.three_u?.[r.id]}
                  onChange={(v) => {
                    const rows = { ...x.three_u }
                    if (v) rows[r.id] = v
                    else delete rows[r.id]
                    set({ three_u: rows })
                  }}
                  options={[
                    { value: 'normal', label: 'Normal' },
                    { value: 'not_normal', label: 'Not Normal (Changed, Abnormal…)' },
                    { value: 'na', label: 'N/A or not shown' },
                  ]}
                />
              ))}
              <Select
                label="Sales model"
                value={x.three_u_sales_model}
                onChange={(v) => set({ three_u_sales_model: v })}
                options={[
                  { value: 'retail', label: 'Normal retail device' },
                  { value: 'refurbished', label: 'Apple Refurbished Device' },
                  { value: 'replaced', label: 'Apple Replaced Device' },
                  { value: 'demo', label: 'Demo Device' },
                ]}
              />
            </div>
          </details>
        </>
      )}

      <Select
        label="Does it still get system updates?"
        value={x.os_supported}
        onChange={(v) => set({ os_supported: v })}
        options={[
          { value: 'yes', label: 'Yes' },
          { value: 'no', label: 'No, updates have ended' },
          { value: 'unknown', label: 'Not sure' },
        ]}
        hint={
          laptop
            ? 'Windows: can it run Windows 11? (Windows 10 support ended in October 2025.) Mac: can it install the newest macOS? Leave empty to let the app look it up from the model.'
            : 'Settings → Software update. Leave empty to let the app look it up from the model.'
        }
      />

      {laptop && (
        <Select
          label="Can the RAM or SSD be upgraded?"
          value={x.upgradeable}
          onChange={(v) => set({ upgradeable: v })}
          options={[
            { value: 'yes', label: 'Yes' },
            { value: 'no', label: 'No, they are soldered' },
            { value: 'unknown', label: 'Not sure' },
          ]}
          hint="For your information only. It does not change the price estimate."
        />
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-[14px] text-muted">
          Price when new (local currency)
          <input
            inputMode="decimal"
            value={x.launch_price ?? ''}
            placeholder="e.g. 32900"
            onChange={(e) => {
              const n = Number(e.target.value.replace(/,/g, ''))
              set({ launch_price: n > 0 ? n : null })
            }}
            className={`${field} tabular-nums`}
          />
        </label>
        <label className="block text-[14px] text-muted">
          Year it was released
          <input
            inputMode="numeric"
            value={year}
            maxLength={4}
            placeholder="e.g. 2023"
            onChange={(e) => {
              setYear(e.target.value)
              const n = Number(e.target.value)
              const valid = Number.isInteger(n) && n >= 2005 && n <= 2100
              if (valid || x.release_year) set({ release_year: valid ? n : null })
            }}
            className={`${field} tabular-nums`}
          />
        </label>
        <p className="text-[13px] text-muted sm:col-span-2">Optional. Leave empty in most cases. The app only uses these if it finds no second-hand price for this model: it then estimates the price from the price when new and the age.</p>
      </div>
    </fieldset>
  )
}
