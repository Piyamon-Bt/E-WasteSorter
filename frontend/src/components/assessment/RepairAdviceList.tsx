import { priorityIcons } from '../../content/icons'
import { adviceLabels, formatMoney, gradeNames, gradeTone, levelTone } from '../../content/labels'
import { toneClasses } from '../../lib/tones'
import type { Grade, GradeResult, RepairAdvice } from '../../types/api'
import { InfoTip } from '../ui/InfoTip'
import { StatusPill } from '../ui/StatusPill'

const priorityLabels = { 1: 'Safety', 2: 'Function', 3: 'Appearance' } as const

/** Device grade A–D in shop terms, with the problem that decided it. */
export function GradeCard({ grade }: { grade: GradeResult }) {
  return (
    <div className="rounded-lg border border-line p-5">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-4">
        <div className="min-w-0 flex-1">
          <p className="flex items-center gap-1 text-[13px] tracking-[0.06em] text-muted uppercase">
            Condition grade <InfoTip term="grade" label="Condition grade" />
          </p>
          <p className="mt-1 text-[22px] font-semibold text-ink">
            {grade.grade} · {gradeNames[grade.grade]}
            {grade.provisional && <span className="ml-2 align-middle"><StatusPill tone="warn">May change</StatusPill></span>}
          </p>
          <p className="mt-1 text-[15px] text-muted">Set by: {grade.reasons.join(' ')}</p>
        </div>
        <ol className="flex gap-1.5" aria-label="Grade scale, best to worst">
          {GRADES.map((g) => {
            const current = g === grade.grade
            return (
              <li
                key={g}
                aria-current={current ? 'true' : undefined}
                className={`flex w-16 flex-col items-center rounded-md border py-2 ${
                  current ? `border-transparent ${toneClasses[gradeTone[g]].dot} text-white` : 'border-line text-muted'
                }`}
              >
                <span className="text-[17px] leading-none font-semibold">{g}</span>
                <span className="mt-1 text-center text-[11px] leading-tight">{gradeNames[g]}</span>
              </li>
            )
          })}
        </ol>
      </div>
      {grade.provisional && (
        <p className="mt-3 text-[14px] text-muted">May change because: {grade.provisional_reasons.join(' ')}</p>
      )}
    </div>
  )
}

const GRADES: Grade[] = ['A', 'B', 'C', 'D']

/** One card per issue, most important first: whether to repair, the options, and what it changes. */
export function RepairAdviceList({ advice }: { advice: RepairAdvice[] }) {
  if (!advice.length) return <p className="text-[15px] text-muted">No issues that need repair advice were recorded.</p>
  return (
    <ol className="space-y-3">
      {advice.map((a) => {
        const label = adviceLabels[a.advice]
        const PIcon = priorityIcons[a.priority]
        return (
          <li key={a.issue_id} className={`rounded-lg border border-line border-l-4 p-4 ${toneClasses[label.tone].border}`}>
            <p className="flex flex-wrap items-center gap-2">
              <PIcon aria-hidden className="size-4 text-muted" />
              <span className="text-[12px] tracking-[0.06em] text-muted uppercase">{priorityLabels[a.priority]}</span>
              <span className="text-[16px] font-semibold text-ink">{a.target}</span>
              <StatusPill tone={label.tone}>{label.label}</StatusPill>
              {a.level !== null && <StatusPill tone={levelTone(a.level)}>Level {a.level}</StatusPill>}
            </p>
            <p className="mt-1 text-[14px] text-muted">{a.level_text}</p>
            <p className="mt-2 text-[15px] text-ink">{a.reason}</p>
            {(a.repair_cost || (a.grade_after && a.grade_after !== a.grade_now)) && (
              <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[14px]">
                {a.repair_cost && (
                  <>
                    <dt className="text-muted">Repair cost</dt>
                    <dd className="font-medium text-danger">{formatMoney(a.repair_cost)}</dd>
                  </>
                )}
                {a.grade_after && a.grade_after !== a.grade_now && (
                  <>
                    <dt className="text-muted">Grade if the repair fixes it</dt>
                    <dd className="text-ink">
                      {a.grade_now} → {a.grade_after}
                      {a.value_gain && <> · sale value about {formatMoney(a.value_gain)} higher</>}
                    </dd>
                  </>
                )}
              </dl>
            )}
            {a.repair_options.length > 0 && (
              <details className="mt-2 text-[14px]">
                <summary className="min-h-9 cursor-pointer text-accent">Repair options and price notes</summary>
                <ul className="mt-1 space-y-1 text-muted">
                  {a.repair_options.map((o) => (
                    <li key={o}>{o}</li>
                  ))}
                </ul>
              </details>
            )}
          </li>
        )
      })}
    </ol>
  )
}
