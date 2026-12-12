import { AlertTriangle, ImagePlus, Loader2, UserRoundPen } from 'lucide-react'
import { useState } from 'react'
import { viewLabel } from '../../content/devices'
import { kindLabels, kindOrder, levelNames, levelTone, responseLabels } from '../../content/labels'
import { photosDeviceType } from '../../lib/identity'
import { effectiveObservation, hasOpenRisk } from '../../lib/observations'
import { preparePhotos } from '../../lib/photos'
import { useAssessment } from '../../state/AssessmentContext'
import { emptyReview } from '../../state/assessmentReducer'
import { useNavigation } from '../../state/Navigation'
import { selectUnreviewed } from '../../state/selectors'
import { useStandards } from '../../hooks/useStandards'
import type { Observation, UserResponse } from '../../types/api'
import { Button } from '../ui/Button'
import { PhotoThumb } from '../ui/PhotoThumb'
import { ChoiceGroup } from '../ui/ChoiceGroup'
import { FilePickButton } from '../ui/FilePickButton'
import { LevelPicker } from '../ui/LevelPicker'
import { Notice } from '../ui/Notice'
import { StatusPill } from '../ui/StatusPill'
import { WrongDeviceType } from './WrongDeviceType'

const responseOptions = (Object.keys(responseLabels) as UserResponse[]).map((value) => ({ value, label: responseLabels[value] }))
const MAX_EXTRA = 4

const outcomeText = {
  upheld: 'The re-check still supports this observation.',
  revised: 'The re-check corrected this observation.',
  not_supported: 'The new photos do not show this issue. It is withdrawn.',
  unresolved: 'The evidence is still not clear enough to decide.',
}

function ObservationCard({ observation }: { observation: Observation }) {
  const { state, actions } = useAssessment()
  const [error, setError] = useState('')
  const review = state.reviews[observation.id] ?? emptyReview
  const history = state.followUps[observation.id] ?? []
  const shown = effectiveObservation(observation, history)
  const photos = state.photos.filter((p) => shown.views.includes(p.slot))
  // Highlight any risk still open in the history, not only the original kind.
  const isRisk = hasOpenRisk(observation, history)
  const priorRiskOnly = isRisk && shown.kind !== 'suspected_safety_risk'
  const canRecheck = review.response === 'disagree' || review.response === 'unsure'
  const standards = useStandards()
  const rated = shown.kind === 'cosmetic_wear' || shown.kind === 'physical_damage'
  const scale = standards?.parts.find((p) => p.id === shown.part_category) ?? standards?.parts.find((p) => p.id === 'other')

  // Which row of the level guide is selected, from the saved review.
  const chosenLevel =
    review.response === 'disagree' ? 0
    : review.response === 'agree' ? (review.userSeverity ?? shown.severity)
    : null
  function chooseLevel(level: number) {
    if (level === 0 && shown.severity !== 0) {
      actions.setUserSeverity(observation.id, null)
      actions.respond(observation.id, 'disagree') // not on my device: recorded as disputed, re-check offered
    } else {
      actions.setUserSeverity(observation.id, level === shown.severity ? null : level)
      actions.respond(observation.id, 'agree')
    }
  }
  const reviewSummary =
    review.response === 'disagree' ? 'You said it isn’t on your device. Add photos below to have it re-checked.'
    : review.response === 'unsure' ? 'Marked as not sure. Add photos below to have it re-checked.'
    : review.response === 'agree' && review.userSeverity !== null ? `You changed the AI’s level to ${review.userSeverity} (${levelNames[review.userSeverity]}).`
    : review.response === 'agree' ? 'You confirmed the AI’s level.'
    : null

  async function addExtra(files: File[]) {
    const { photos: added, errors } = await preparePhotos(files, 'followup', MAX_EXTRA - review.extraPhotos.length)
    setError(errors.join(' '))
    if (added.length) actions.addExtraPhotos(observation.id, added)
  }

  return (
    <li className={`rounded-lg border p-5 ${isRisk ? 'border-danger' : 'border-line'}`}>
      <p className={`flex items-center gap-2 text-[13px] tracking-[0.06em] uppercase ${isRisk ? 'text-danger' : 'text-muted'}`}>
        {isRisk && <AlertTriangle aria-hidden className="size-4" />}
        {kindLabels[shown.kind]}
        {isRisk && shown.kind !== observation.kind && ' (found in re-check)'}
      </p>
      {priorRiskOnly && (
        <p role="alert" className="mt-2 text-[14px] text-danger">
          An earlier re-check identified a suspected safety risk here. It stays unresolved until a re-check with new
          photos shows the issue is not present.
        </p>
      )}
      <h4 className="mt-1 text-[17px] font-medium text-ink">{shown.part}</h4>
      <p className="mt-2 text-[15px] text-ink">{shown.description}</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {rated &&
          (shown.severity !== null ? (
            <StatusPill tone={levelTone(shown.severity)}>
              AI: level {shown.severity} · {levelNames[shown.severity]}
            </StatusPill>
          ) : (
            <StatusPill tone="neutral">AI: not rated from these photos</StatusPill>
          ))}
        {rated && review.userSeverity !== null && (
          <StatusPill tone={levelTone(review.userSeverity)}>
            You: level {review.userSeverity} · {levelNames[review.userSeverity]}
          </StatusPill>
        )}
        <StatusPill tone={shown.uncertainty === 'low' ? 'good' : shown.uncertainty === 'medium' ? 'warn' : 'neutral'}>
          {shown.uncertainty === 'low' ? 'Clear in photos' : shown.uncertainty === 'medium' ? 'Fairly clear' : 'Hard to see'}
        </StatusPill>
        <span className="text-[13px] text-muted">
          {shown.views.map((v) => viewLabel(state.deviceType, v)).join(', ') || 'No photo'}
        </span>
      </div>
      <details className="group mt-2 text-[14px]">
        <summary className="min-h-9 cursor-pointer list-none py-1 text-accent">Why? Evidence and certainty</summary>
        <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
          <dt className="text-muted">Evidence</dt>
          <dd className="text-ink">{shown.visible_evidence}</dd>
          <dt className="text-muted">Certainty</dt>
          <dd className="text-ink">
            {shown.uncertainty} uncertainty — {shown.uncertainty_reason}
          </dd>
          {rated && shown.severity_reason && (
            <>
              <dt className="text-muted">Level</dt>
              <dd className="text-ink">{shown.severity_reason}</dd>
            </>
          )}
        </dl>
      </details>
      {photos.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {photos.map((p) => (
            <PhotoThumb key={p.id} photo={p} alt={`Supporting photo: ${viewLabel(state.deviceType, p.slot)}`} className="h-24 w-32 rounded-md border border-line object-cover" />
          ))}
        </div>
      )}

      {observation.kind !== 'unassessable' && (
        <div className="mt-5 space-y-4">
          {rated && scale ? (
            // Damage and wear: one tap on the level guide is the review. The AI's level = agree, another level =
            // agree with a different level, 0 = not on my device (disputed), "not sure" = unsure.
            <section aria-label="Check the AI's level" className="space-y-3 rounded-lg border border-dashed border-line p-4">
              <div className="flex items-start gap-3">
                <UserRoundPen aria-hidden className="mt-0.5 size-5 shrink-0 text-accent" />
                <div>
                  <p className="text-[15px] font-medium text-ink">How does this look on your device?</p>
                  <p className="text-[14px] text-muted">
                    {shown.severity !== null
                      ? `The AI rated this level ${shown.severity} (${levelNames[shown.severity]}). `
                      : 'The AI could not rate this from the photos. '}
                    Tap the row that matches what you see. Tap 0 if it isn’t on your device.
                  </p>
                </div>
              </div>
              <LevelPicker
                legend={`Level guide · ${scale.label}`}
                anchors={scale.anchors}
                value={chosenLevel}
                suggested={shown.severity}
                onChange={chooseLevel}
              />
              <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[14px]">
                {reviewSummary && <span className="text-ink">{reviewSummary}</span>}
                <Button
                  variant="quiet"
                  className="-ml-3"
                  aria-pressed={review.response === 'unsure'}
                  onClick={() => {
                    actions.setUserSeverity(observation.id, null)
                    actions.respond(observation.id, 'unsure')
                  }}
                >
                  I’m not sure
                </Button>
              </p>
            </section>
          ) : (
            // Safety risks have no level scale: keep an explicit answer, which the safety gate relies on.
            <ChoiceGroup
              legend="Does this match your device?"
              name={`review-${observation.id}`}
              value={review.response}
              options={responseOptions}
              onChange={(r) => actions.respond(observation.id, r)}
            />
          )}
          <label className="block text-[14px] text-muted">
            Explain (optional)
            <textarea
              value={review.note}
              maxLength={1000}
              onChange={(e) => actions.setReviewNote(observation.id, e.target.value)}
              className="mt-1 min-h-20 w-full rounded-md border border-line px-3 py-2 text-[15px] text-ink"
            />
          </label>

          {canRecheck && (
            <div className="space-y-3 rounded-md bg-faint p-4">
              <p className="text-[14px] text-ink">
                {isRisk
                  ? 'Disagreeing does not clear a safety risk. Add close-up photos of this area (including edge-on views) so it can be re-checked.'
                  : 'Add photos of this area to have it re-checked, or continue and it will be recorded as disputed.'}
              </p>
              {review.extraPhotos.length > 0 && (
                <ul className="flex flex-wrap gap-2">
                  {review.extraPhotos.map((p, i) => (
                    <li key={p.id} className="w-24">
                      <PhotoThumb photo={p} alt={`New photo ${i + 1}`} className="aspect-square w-full rounded-md border border-line object-cover" />
                      <Button variant="quiet" className="-ml-3" onClick={() => actions.removeExtraPhoto(observation.id, p.id)}>
                        Remove
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
              <div className="flex flex-wrap gap-2">
                <FilePickButton multiple disabled={review.extraPhotos.length >= MAX_EXTRA} onFiles={(f) => void addExtra(f)}>
                  <ImagePlus aria-hidden className="size-4" /> Add photos
                </FilePickButton>
                <Button
                  onClick={() => actions.requestFollowUp(observation.id)}
                  disabled={review.followUpStatus === 'processing' || review.extraPhotos.length === 0}
                >
                  {review.followUpStatus === 'processing' ? (
                    <>
                      <Loader2 aria-hidden className="size-4 animate-spin motion-reduce:animate-none" /> Re-checking…
                    </>
                  ) : (
                    'Re-check with new photos'
                  )}
                </Button>
              </div>
              {error && <p className="text-[14px] text-danger">{error}</p>}
              {review.followUpError && (
                <p role="alert" className="text-[14px] text-danger">
                  Re-check failed: {review.followUpError}
                </p>
              )}
            </div>
          )}
          {history.length > 0 && (
            <ol className="space-y-1 text-[14px] text-ink" aria-live="polite" aria-label="Re-check history">
              {history.map((f, i) => (
                <li key={i}>
                  <span className="font-medium">
                    Re-check {i + 1}
                    {f.source === 'simulated' ? ' (simulated)' : ''}:
                  </span>{' '}
                  {outcomeText[f.outcome]}
                  {f.revised_observation && ` Now: ${kindLabels[f.revised_observation.kind]} — ${f.revised_observation.part}.`}{' '}
                  {f.explanation}
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </li>
  )
}

export function ReviewPanel() {
  const { state, actions } = useAssessment()
  const { goToSection } = useNavigation()
  const result = state.analysis.data

  if (state.analysis.status !== 'complete' || !result) {
    return (
      <div className="space-y-5">
        <Notice>Observations appear here once an analysis has completed.</Notice>
        <Button variant="secondary" onClick={() => goToSection('analyze')}>
          Go to Analyze
        </Button>
      </div>
    )
  }

  const unreviewed = selectUnreviewed(state)
  const sorted = [...result.observations].sort((a, b) => kindOrder.indexOf(a.kind) - kindOrder.indexOf(b.kind))
  const anyFollowUpRunning = Object.values(state.reviews).some((r) => r.followUpStatus === 'processing')
  const actualType = photosDeviceType(state.deviceType, result.identity)

  return (
    <div className="space-y-10">
      {actualType && state.deviceType && <WrongDeviceType chosen={state.deviceType} actual={actualType} from="photos" />}
      {result.source === 'simulated' && (
        <p className="inline-block rounded-sm border border-line px-3 py-1.5 text-[14px] text-ink">
          Simulated observations — not derived from your photos.
        </p>
      )}
      <ul className="space-y-6">
        {sorted.map((o) => (
          <ObservationCard key={o.id} observation={o} />
        ))}
      </ul>

      {result.unassessable_areas.length > 0 && (
        <div>
          <h3 className="text-[17px] font-medium text-ink">Not assessable from photos</h3>
          <ul className="mt-3 space-y-1 text-[15px] text-ink">
            {result.unassessable_areas.map((u) => (
              <li key={u} className="flex gap-2">
                <span aria-hidden className="text-muted">
                  –
                </span>
                {u}
              </li>
            ))}
          </ul>
          <p className="mt-3 text-[14px] text-muted">
            “No visible damage” is about appearance only. It does not mean the device works.
          </p>
        </div>
      )}

      <div className="space-y-3">
        <Button
          onClick={() => {
            actions.confirmReview()
            goToSection('functionality')
          }}
          loading={state.plan.status === 'processing'}
          disabled={unreviewed.length > 0 || anyFollowUpRunning || !!actualType}
        >
          {state.plan.status === 'processing' ? 'Preparing checks…' : 'Continue to functional checks'}
        </Button>
        {actualType && <p className="text-[15px] text-danger">You cannot continue until the device type is corrected (see the top of this step).</p>}
        {unreviewed.length > 0 && (
          <p className="text-[15px] text-muted">Respond to every observation first ({unreviewed.length} left).</p>
        )}
        {state.plan.status === 'failed' && (
          <p role="alert" className="text-[15px] text-danger">
            {state.plan.error}
          </p>
        )}
      </div>
    </div>
  )
}
