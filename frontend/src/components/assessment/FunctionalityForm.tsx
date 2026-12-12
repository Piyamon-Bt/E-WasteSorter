import { useState } from 'react'
import { AlertTriangle, Loader2, ShieldCheck, TriangleAlert } from 'lucide-react'
import { checkStatusLabels, levelNames, levelTone } from '../../content/labels'
import { useAssessment } from '../../state/AssessmentContext'
import { useNavigation } from '../../state/Navigation'
import type { Tone } from '../../lib/tones'
import type { CheckStatus, CheckSummary } from '../../types/api'
import { Button } from '../ui/Button'
import { Notice } from '../ui/Notice'
import { StatusPill } from '../ui/StatusPill'
import { summaryApplied } from '../../lib/chatSummary'
import { CheckCard } from './CheckCard'

const statusTone: Partial<Record<CheckStatus, Tone>> = { pass: 'good', fail: 'bad', unsure: 'warn', unable: 'neutral' }

export function FunctionalityForm() {
  const { state, actions } = useAssessment()
  const { goToSection } = useNavigation()
  const { plan, functional } = state
  // Chat summaries the user has not added to their results; null = not asking, otherwise the ticked check ids.
  const [picked, setPicked] = useState<string[] | null>(null)
  // Summaries the user chose not to add: they are not asked about again unless the chat is redone.
  const [declined, setDeclined] = useState<CheckSummary[]>([])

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
  const unused = checks.filter((c) => {
    const summary = state.checkChats[c.id]?.summary
    return !!summary && !declined.includes(summary) && !summaryApplied(summary, state.checkAnswers[c.id])
  })

  // Every check that can be done needs an answer, and a failed check needs its level. Numbers and notes stay optional.
  const open = checks.filter((c) => !(c.depends_on_power && powerFailed))
  const unanswered = open.filter((c) => !state.checkAnswers[c.id]?.answer)
  const noLevel = open.filter((c) => {
    const a = state.checkAnswers[c.id]
    return a?.answer === 'fail' && c.anchors.length === 5 && a.level == null
  })
  const incomplete = unanswered.length > 0 || noLevel.length > 0

  function finish(add: string[]) {
    const skipped = unused.filter((c) => !add.includes(c.id)).map((c) => state.checkChats[c.id]!.summary!)
    add.forEach((id) => actions.applyChatSummary(id))
    setDeclined([...declined, ...skipped])
    setPicked(null)
    actions.submitChecks()
  }

  function save() {
    if (unused.length > 0 && picked === null) {
      setPicked(unused.map((c) => c.id))
      return
    }
    setPicked(null)
    actions.submitChecks()
  }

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


      {picked !== null && unused.length > 0 && (
        <div role="alertdialog" aria-label="Chat answers not added" className="rounded-lg border border-yellow-400 bg-yellow-100 p-4 text-ink">
          <p className="flex items-center gap-2 text-[15px] font-medium">
            <TriangleAlert aria-hidden className="size-4 shrink-0" />
            You answered quick questions but did not add them to your results. Add them now?
          </p>
          <ul className="mt-3 space-y-2 text-[14px]">
            {unused.map((c) => {
              const summary = state.checkChats[c.id]?.summary
              const level = summary?.suggested_level ?? null
              return (
                <li key={c.id}>
                  <label className="flex cursor-pointer items-start gap-2">
                    <input
                      type="checkbox"
                      className="mt-1 size-4"
                      checked={picked.includes(c.id)}
                      onChange={(e) => setPicked(e.target.checked ? [...picked, c.id] : picked.filter((id) => id !== c.id))}
                    />
                    <span>
                      <span className="font-medium">{c.label}</span>
                      {level !== null ? ` · Level ${level} · ${levelNames[level]}` : ' · level not clear'}
                      {summary && summary.details.length > 0 && <span className="block text-muted">{summary.details.join(' · ')}</span>}
                    </span>
                  </label>
                </li>
              )
            })}
          </ul>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button
              disabled={picked.length === 0}
              onClick={() => finish(picked)}
            >
              Add selected and save
            </Button>
            <Button variant="secondary" onClick={() => finish([])}>
              Save without them
            </Button>
          </div>
        </div>
      )}

      <div className="space-y-3">
        <Button onClick={save} disabled={functional.status === 'processing' || incomplete}>
          {functional.status === 'complete' ? 'Update results' : 'Save check results'}
        </Button>
        {incomplete ? (
          <div role="status" className="text-[14px] text-danger">
            <p className="font-medium">Answer every check before you continue.</p>
            {unanswered.length > 0 && <p>Not answered: {unanswered.map((c) => c.label).join(', ')}.</p>}
            {noLevel.length > 0 && <p>Failed, but “How bad is it?” is not chosen: {noLevel.map((c) => c.label).join(', ')}.</p>}
            <p className="text-muted">Choose Unsure if you cannot test something. Numbers and notes are optional.</p>
          </div>
        ) : (
          <p className="text-[14px] text-muted">All checks are answered.</p>
        )}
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
