import { AlertTriangle, Loader2, ShieldCheck } from 'lucide-react'
import { checkStatusLabels, levelNames, levelTone } from '../../content/labels'
import { useAssessment } from '../../state/AssessmentContext'
import { useNavigation } from '../../state/Navigation'
import type { Tone } from '../../lib/tones'
import type { CheckStatus } from '../../types/api'
import { Button } from '../ui/Button'
import { Notice } from '../ui/Notice'
import { StatusPill } from '../ui/StatusPill'
import { CheckFollowUpPanel } from './CheckFollowUpPanel'
import { CheckCard } from './CheckCard'

const statusTone: Partial<Record<CheckStatus, Tone>> = { pass: 'good', fail: 'bad', unsure: 'warn', unable: 'neutral' }

export function FunctionalityForm() {
  const { state, actions } = useAssessment()
  const { goToSection } = useNavigation()
  const { plan, functional } = state

  if (plan.status === 'processing') {
    return (
      <p className="flex items-center gap-3 text-[16px]">
        <Loader2 aria-hidden className="size-4 animate-spin motion-reduce:animate-none" /> Preparing checks…
      </p>
    )
  }
  if (plan.status !== 'complete' || !plan.data) {
    return (
      <div className="space-y-5">
        <Notice>Functional checks open after you finish reviewing the observations.</Notice>
        <Button variant="secondary" onClick={() => goToSection('review')}>
          Go to Review
        </Button>
      </div>
    )
  }

  const { safety, checks, guidance } = plan.data
  if (safety.blocked) {
    return (
      <div className="space-y-6">
        <div role="alert" className="rounded-lg border border-danger p-5">
          <p className="flex items-center gap-2 text-[17px] font-medium text-danger">
            <AlertTriangle aria-hidden className="size-5" /> Do not power on or charge this device
          </p>
          <ul className="mt-3 space-y-1 text-[15px] text-ink">
            {safety.risks.map((r) => (
              <li key={r.observation_id}>
                {r.part}: {r.explanation}
              </li>
            ))}
          </ul>
          <ul className="mt-4 space-y-1 text-[15px] text-ink">
            {safety.guidance.map((g) => (
              <li key={g} className="flex gap-2">
                <span aria-hidden>–</span>
                {g}
              </li>
            ))}
          </ul>
        </div>
        <p className="text-[15px] text-muted">
          Functional checks are skipped. The assessment continues with physical findings and professional-inspection
          guidance.
        </p>
        <Button onClick={() => goToSection('identity')} disabled={functional.status !== 'complete'}>
          Continue to model
        </Button>
      </div>
    )
  }

  const powerFailed = state.checkAnswers.power_on?.answer === 'fail'

  return (
    <div className="space-y-10">
      <ul className="grid gap-2 rounded-lg bg-faint p-4 text-[14px] text-ink sm:grid-cols-3">
        {guidance.map((g) => (
          <li key={g} className="flex gap-2">
            <ShieldCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-accent" />
            {g}
          </li>
        ))}
      </ul>

      <ul className="grid gap-3 xl:grid-cols-2 xl:items-start" aria-label="Checks">
        {checks.map((c) => (
          <CheckCard key={c.id} check={c} unavailable={c.depends_on_power && powerFailed} />
        ))}
      </ul>

      {!powerFailed && <CheckFollowUpPanel checks={checks} />}

      <div className="space-y-3">
        <Button onClick={actions.submitChecks} disabled={functional.status === 'processing'}>
          {functional.status === 'complete' ? 'Update results' : 'Save check results'}
        </Button>
        <p className="text-[14px] text-muted">You can save with unanswered checks; the results stay conditional.</p>
        {functional.status === 'failed' && (
          <p role="alert" className="text-[15px] text-danger">
            {functional.error}
          </p>
        )}
      </div>

      {functional.status === 'complete' && functional.data && (
        <div className="space-y-4">
          <h3 className="text-[17px] font-medium text-ink">Recorded results (user-reported)</h3>
          <ul className="grid gap-2 sm:grid-cols-2">
            {functional.data.outcomes.map((o) => (
              <li key={o.check_id} className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-faint px-3 py-2 text-[14px]">
                <span className="text-ink">{o.label}</span>
                <span className="flex flex-wrap items-center gap-1.5">
                  <StatusPill tone={statusTone[o.status] ?? 'neutral'}>{checkStatusLabels[o.status]}</StatusPill>
                  {o.level !== null && o.level > 0 && (
                    <StatusPill tone={levelTone(o.level)}>
                      Level {o.level} · {levelNames[o.level]}
                    </StatusPill>
                  )}
                </span>
                {o.level_note && <span className="w-full text-[13px] text-muted">{o.level_note}</span>}
              </li>
            ))}
          </ul>
          {functional.data.clarifications.length > 0 && (
            <div role="alert" className="rounded-md border border-line p-4">
              <p className="text-[15px] font-medium text-ink">Please clarify</p>
              <ul className="mt-2 space-y-1 text-[15px] text-ink">
                {functional.data.clarifications.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            </div>
          )}
          {functional.data.conditional_findings.length > 0 && (
            <ul className="space-y-1 text-[15px] text-muted">
              {functional.data.conditional_findings.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          )}
          <p className="text-[14px] text-muted">{functional.data.disclaimer}</p>
          <Button onClick={() => goToSection('identity')}>Continue to model</Button>
        </div>
      )}
    </div>
  )
}
