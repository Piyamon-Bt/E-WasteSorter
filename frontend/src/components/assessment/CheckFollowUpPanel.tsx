import { Loader2, MessageCircleQuestion } from 'lucide-react'
import { useState } from 'react'
import { levelNames, levelTone } from '../../content/labels'
import { useAssessment } from '../../state/AssessmentContext'
import type { CheckDefinition } from '../../types/api'
import { Button } from '../ui/Button'
import { StatusPill } from '../ui/StatusPill'

const OTHER = '__other__'

/** AI follow-up questions for checks answered Fail, Unsure or Unable, and the levels they suggest. */
export function CheckFollowUpPanel({ checks }: { checks: CheckDefinition[] }) {
  const { state, actions } = useAssessment()
  const f = state.checkFollowUp
  const [other, setOther] = useState<Record<string, string>>({})
  const byId = Object.fromEntries(checks.map((c) => [c.id, c]))
  const targets = checks.filter((c) => ['fail', 'unsure', 'unable'].includes(state.checkAnswers[c.id]?.answer ?? ''))
  if (!targets.length) return null

  const answered = f.questions.filter((q) => f.answers[q.id]).length
  const busy = f.status === 'processing'

  return (
    <section aria-labelledby="follow-up-heading" className="space-y-5 rounded-lg border border-line p-5">
      <div>
        <h3 id="follow-up-heading" className="flex items-center gap-2 text-[17px] font-medium text-ink">
          <MessageCircleQuestion aria-hidden className="size-5 text-accent" /> Follow-up questions
        </h3>
        <p className="mt-1 text-[15px] text-muted">
          For {targets.map((t) => t.label).join(', ')}: a few quick questions help rate how bad it is, so the price and
          repair advice are more precise. Each round is one AI request; at most two rounds.
          {f.source === 'simulated' && ' Demo mode: the questions are simulated.'}
        </p>
      </div>

      {f.questions.length > 0 && (
        <div className="space-y-5">
          {f.questions.map((q) => {
            const value = f.answers[q.id]
            const isOther = value !== undefined && !q.options.includes(value)
            return (
              <fieldset key={q.id} className="min-w-0">
                <legend className="text-[15px] font-medium text-ink">
                  <span className="text-muted">{byId[q.check_id]?.label ?? q.check_id}: </span>
                  {q.question}
                </legend>
                <div className="mt-2 space-y-1">
                  {[...q.options, ...(q.allow_other ? [OTHER] : [])].map((opt) => (
                    <label key={opt} className="flex min-h-10 cursor-pointer items-center gap-3 text-[15px] text-ink">
                      <input
                        type="radio"
                        name={`fq-${q.id}`}
                        checked={opt === OTHER ? isOther : value === opt}
                        onChange={() => actions.answerFollowUp(q.id, opt === OTHER ? other[q.id] || 'Other' : opt)}
                        className="accent-ink"
                      />
                      {opt === OTHER ? 'Other' : opt}
                    </label>
                  ))}
                  {isOther && (
                    <input
                      aria-label="Describe it"
                      maxLength={200}
                      value={other[q.id] ?? ''}
                      onChange={(e) => {
                        setOther({ ...other, [q.id]: e.target.value })
                        actions.answerFollowUp(q.id, e.target.value || 'Other')
                      }}
                      className="ml-7 min-h-11 w-[calc(100%-1.75rem)] rounded-md border border-line px-3 text-[15px]"
                      placeholder="Describe it"
                    />
                  )}
                </div>
              </fieldset>
            )
          })}
        </div>
      )}

      {f.conclusions.length > 0 && (
        <ul className="space-y-3">
          {f.conclusions.map((c) => {
            const check = byId[c.check_id]
            const current = state.checkAnswers[c.check_id]
            const applied = current?.level_source === 'follow_up' && current.level === c.suggested_level
            return (
              <li key={c.check_id} className="rounded-md bg-faint p-4 text-[15px]">
                <p className="flex flex-wrap items-center gap-2 font-medium text-ink">
                  {check?.label ?? c.check_id}
                  {c.suggested_level !== null ? (
                    <StatusPill tone={levelTone(c.suggested_level)}>
                      Suggested level {c.suggested_level} · {levelNames[c.suggested_level]}
                    </StatusPill>
                  ) : (
                    <StatusPill tone="neutral">Level still unknown</StatusPill>
                  )}
                  <span className="text-[13px] font-normal text-muted">confidence {c.confidence}</span>
                </p>
                {c.suggested_level !== null && check && <p className="mt-1 text-muted">{check.anchors[c.suggested_level]}</p>}
                <p className="mt-2 text-ink">{c.explanation}</p>
                {c.likely_causes.length > 0 && (
                  <p className="mt-1 text-muted">Possible causes (not a diagnosis): {c.likely_causes.join('; ')}</p>
                )}
                {c.suggested_level !== null && (
                  <Button
                    variant="secondary"
                    className="mt-3"
                    disabled={applied}
                    onClick={() => actions.applyConclusion(c.check_id, c.suggested_level as number)}
                  >
                    {applied ? 'Level applied' : `Use level ${c.suggested_level}`}
                  </Button>
                )}
              </li>
            )
          })}
        </ul>
      )}

      <div className="flex flex-wrap items-center gap-3">
        {!f.done && (
          <Button onClick={actions.requestCheckFollowUp} disabled={busy || (f.questions.length > 0 && answered === 0)}>
            {busy && <Loader2 aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />}
            {f.questions.length ? 'Send answers' : f.rounds.length ? 'Continue' : 'Ask follow-up questions'}
          </Button>
        )}
        {f.done && f.status === 'complete' && (
          <p className="text-[14px] text-muted">No more questions. Accept a suggested level, or set the level yourself above.</p>
        )}
        {f.status === 'failed' && (
          <p role="alert" className="text-[15px] text-danger">
            {f.error}
          </p>
        )}
      </div>
    </section>
  )
}
