import { adviceLabels, formatMoney, gradeTone, levelTone } from '../../content/labels'
import { toneClasses } from '../../lib/tones'
import type { GradeResult, RepairAdvice } from '../../types/api'
import { StatusPill } from '../ui/StatusPill'

const priorityLabels = { 1: 'Safety', 2: 'Function', 3: 'Appearance' } as const

/** Device grade A–D and why: the most severe issue decides, as buyback shops do. */
export function GradeCard({ grade }: { grade: GradeResult }) {
  const tone = toneClasses[gradeTone[grade.grade]]
  return (
    <div className={`flex flex-wrap items-start gap-4 rounded-lg p-5 ${tone.tile}`}>
      <span className={`flex size-14 shrink-0 items-center justify-center rounded-full text-[28px] font-semibold text-white ${tone.dot}`}>
        {grade.grade}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[17px] font-semibold text-ink">
          Device grade {grade.grade}
          {grade.provisional && <span className="ml-2 align-middle"><StatusPill tone="warn">Provisional</StatusPill></span>}
        </p>
        <p className="mt-1 text-[15px] text-ink">{grade.reasons.join(' ')}</p>
        <p className="mt-1 text-[14px] text-muted">{grade.meaning}</p>
        {grade.provisional && (
          <p className="mt-1 text-[14px] text-muted">May change because: {grade.provisional_reasons.join(' ')}</p>
        )}
      </div>
    </div>
  )
}

/** One card per issue, most important first: whether to repair, the options, and what it changes. */
export function RepairAdviceList({ advice }: { advice: RepairAdvice[] }) {
  if (!advice.length) return <p className="text-[15px] text-muted">No issues that need repair advice were recorded.</p>
  return (
    <ol className="space-y-3">
      {advice.map((a) => {
        const label = adviceLabels[a.advice]
        return (
          <li key={a.issue_id} className={`rounded-lg border border-line border-l-4 p-4 ${toneClasses[label.tone].border}`}>
            <p className="flex flex-wrap items-center gap-2">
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
                    <dd className="font-medium text-ink">{formatMoney(a.repair_cost)}</dd>
                  </>
                )}
                {a.grade_after && a.grade_after !== a.grade_now && (
                  <>
                    <dt className="text-muted">Grade after repair</dt>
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
