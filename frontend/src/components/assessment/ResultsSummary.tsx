import { Check, Download, Loader2, Printer } from 'lucide-react'
import { useState } from 'react'
import { viewLabel } from '../../content/devices'
import {
  checkStatusLabels,
  formatDate,
  kindLabels,
  kindOrder,
  priceTypeLabels,
} from '../../content/labels'
import { effectiveObservation, hasOpenRisk, isWithdrawn } from '../../lib/observations'
import { useAssessment } from '../../state/AssessmentContext'
import { useNavigation } from '../../state/Navigation'
import type { ProviderIssue } from '../../types/api'
import { Button } from '../ui/Button'
import type { Tone } from '../../lib/tones'
import { StatusPill } from '../ui/StatusPill'
import { BuybackCard } from './BuybackCard'
import { Caret } from '../ui/Caret'
import { RankedOptions, RepairBreakdownCard, ResultsHeadline } from './RankedOptions'
import { PriceCards, ShopCards } from './MarketCards'
import { GradeCard, RepairAdviceList } from './RepairAdviceList'
import { Notice } from '../ui/Notice'
import { Loading } from '../ui/Loading'

function Heading({ children }: { children: string }) {
  return <h3 className="text-[19px] font-medium text-ink">{children}</h3>
}

function Issues({ issues }: { issues: ProviderIssue[] }) {
  if (!issues.length) return null
  return (
    <ul role="alert" className="space-y-1 text-[15px] text-danger">
      {issues.map((i) => (
        <li key={i.step + i.code}>
          {i.message} <span className="text-muted">({i.code.replace('_', ' ')})</span>
        </li>
      ))}
    </ul>
  )
}

function Progress({ label, done }: { label: string; done: boolean }) {
  return (
    <li className="flex items-center gap-3 text-[16px]">
      {done ? (
        <Check aria-hidden className="size-4" />
      ) : (
        <Loader2 aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />
      )}
      <span className={done ? 'text-ink' : 'text-muted'}>{label}</span>
    </li>
  )
}

const kindTone: Record<string, Tone> = {
  suspected_safety_risk: 'bad',
  physical_damage: 'bad',
  cosmetic_wear: 'warn',
  unassessable: 'neutral',
}

const checkTone = (status: string): Tone =>
  status === 'pass' ? 'good' : status === 'fail' ? 'bad' : status === 'blocked_by_safety' ? 'bad' : 'warn'

export function ResultsSummary() {
  const { state, actions } = useAssessment()
  const { goToSection } = useNavigation()
  const [downloadError, setDownloadError] = useState<string | null>(null)
  const [downloading, setDownloading] = useState(false)
  const { research, analysis, functional, identity } = state

  if (research.status === 'idle' || !analysis.data) {
    return (
      <div className="space-y-5">
        <Notice>Results appear after you choose a market and start the search.</Notice>
        <Button variant="secondary" onClick={() => goToSection('location')}>
          Go to Location
        </Button>
      </div>
    )
  }

  const { prices, services, recommendation } = research
  const reviews = state.reviews
  const followUps = state.followUps
  const observations = [...analysis.data.observations].sort((a, b) => kindOrder.indexOf(a.kind) - kindOrder.indexOf(b.kind))
  const simulated = analysis.data.source === 'simulated' || prices?.source === 'simulated' || services?.source === 'simulated'

  async function download() {
    setDownloadError(null)
    setDownloading(true)
    try {
      await actions.downloadReport()
    } catch (err) {
      setDownloadError(err instanceof Error ? err.message : 'The report could not be created.')
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="space-y-14">
      {simulated && (
        <p className="rounded-md border border-ink px-4 py-3 text-[15px] font-medium text-ink">
          Demo mode — simulated results. Findings, prices and services below are not real evidence.
        </p>
      )}

      {research.status === 'processing' && (
        <ol className="space-y-3" aria-label="Search progress">
          <Progress label="Searching local prices" done={!!prices} />
          <Progress label="Finding nearby services" done={!!services} />
          <Progress label="Comparing options" done={false} />
        </ol>
      )}
      {research.error && (
        <p role="alert" className="text-[15px] text-danger">
          Some results could not be loaded: {research.error}
        </p>
      )}

      {recommendation && <ResultsHeadline recommendation={recommendation} />}
      {recommendation ? (
        <RankedOptions recommendation={recommendation} services={services?.services ?? []} />
      ) : (
        research.status === 'processing' && <Loading label="Comparing the options…" />
      )}

      <details id="result-details" className="group/details scroll-mt-40 rounded-lg border border-line" data-print="open">
        <summary className="flex min-h-12 cursor-pointer items-center gap-2 px-5 text-[17px] font-medium text-ink">
          <Caret className="group-open/details:rotate-90" />
          Assessment and price details
        </summary>
        <div className="space-y-12 border-t border-line p-5">
      {recommendation?.repair_breakdown && <RepairBreakdownCard breakdown={recommendation.repair_breakdown} />}
      {recommendation?.grade && <GradeCard grade={recommendation.grade} />}
      {recommendation?.buyback && <BuybackCard buyback={recommendation.buyback} />}

      {recommendation && recommendation.repair_advice.length > 0 && (
        <section className="space-y-4" aria-label="Repair advice">
          <Heading>Should you fix it?</Heading>
          <RepairAdviceList advice={recommendation.repair_advice} />
        </section>
      )}

      {/* 1. Physical findings first */}
      <section className="space-y-4" aria-label="Physical findings">
        <Heading>What we saw in the photos</Heading>
        <ul className="space-y-3">
          {observations.map((o) => {
            const history = followUps[o.id] ?? []
            const f = history[history.length - 1]
            const shown = effectiveObservation(o, history)
            const response = reviews[o.id]?.response
            return (
              <li key={o.id} className={`text-[15px] ${isWithdrawn(history) ? 'text-muted line-through' : 'text-ink'}`}>
                <StatusPill tone={isWithdrawn(history) ? 'neutral' : hasOpenRisk(o, history) ? 'bad' : kindTone[shown.kind]}>
                  {kindLabels[shown.kind]}
                </StatusPill>{' '}
                <span className="font-medium">{shown.part}</span> — {shown.description}{' '}
                <span className="text-[13px] text-muted">
                  ({shown.views.map((v) => viewLabel(state.deviceType, v)).join(', ') || 'no photo'}; uncertainty {shown.uncertainty}
                  {response ? `; you: ${response}` : ''}
                  {f ? `; latest re-check: ${f.outcome.replace('_', ' ')}` : ''}
                  {hasOpenRisk(o, history) && shown.kind !== 'suspected_safety_risk' ? '; earlier suspected risk unresolved' : ''})
                </span>
              </li>
            )
          })}
        </ul>
      </section>

      {/* 2. Functional results */}
      <section className="space-y-4" aria-label="Functional results">
        <Heading>What you tested</Heading>
        {functional.data ? (
          <>
            <ul className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 text-[15px]">
              {functional.data.outcomes.map((o) => (
                <li key={o.check_id} className="contents">
                  <span className="text-muted">{o.label}</span>
                  <span>
                    <StatusPill tone={checkTone(o.status)}>{checkStatusLabels[o.status]}</StatusPill>
                  </span>
                </li>
              ))}
            </ul>
            <p className="text-[14px] text-muted">{functional.data.disclaimer}</p>
          </>
        ) : (
          <p className="text-[15px] text-muted">Not recorded.</p>
        )}
        {identity && (
          <p className="text-[15px] text-ink">
            Model:{' '}
            {identity.status === 'unknown' ? (
              'Unknown'
            ) : (
              <>
                {[identity.brand, identity.model, identity.variant, identity.storage, identity.ram].filter(Boolean).join(' ')}{' '}
                <span className="text-muted">
                  ({identity.evidence_verified ? 'matches strong photo evidence' : 'user-confirmed, not verified from photos'})
                </span>
              </>
            )}
          </p>
        )}
      </section>

      {/* 3. Prices */}
      <section className="space-y-4" aria-label="Price evidence">
        <Heading>Prices we found</Heading>
        {!prices ? (
          research.status === 'processing' ? <Loading label="Searching…" /> : <p className="text-[15px] text-muted">Not available.</p>
        ) : (
          <>
            <p className="flex flex-wrap gap-1.5 text-[13px]">
              <span className="rounded-full bg-faint px-2.5 py-0.5 text-ink">{prices.identity_label}</span>
              <span className="rounded-full bg-faint px-2.5 py-0.5 text-ink">{prices.country}</span>
              <span className="rounded-full bg-faint px-2.5 py-0.5 text-muted">{formatDate(prices.retrieved_at)}</span>
              {prices.source === 'simulated' && <span className="rounded-full bg-faint px-2.5 py-0.5 text-muted">simulated</span>}
            </p>
            <Issues issues={prices.issues} />
            {prices.records.length > 0 ? (
              <PriceCards records={prices.records} />
            ) : (
              <p className="text-[15px] text-muted">No local prices for this model were found.</p>
            )}
            {prices.notes.length > 0 && (
              <details className="text-[14px]">
                <summary className="min-h-9 cursor-pointer py-1 text-accent">Notes from the price search ({prices.notes.length})</summary>
                <ul className="mt-1 space-y-1 text-muted">
                  {prices.notes.map((n) => (
                    <li key={n}>{n}</li>
                  ))}
                </ul>
              </details>
            )}
            {prices.channels.some((c) => c.status === 'insufficient_data') && (
              <p className="text-[13px] text-muted">
                Not found:{' '}
                {prices.channels.filter((c) => c.status === 'insufficient_data').map((c) => priceTypeLabels[c.price_type]).join(', ')}.
              </p>
            )}
            {prices.repair_scenarios.length > 0 && (
              <details className="text-[14px]">
                <summary className="min-h-9 cursor-pointer py-1 text-accent">Repairs we priced ({prices.repair_scenarios.length})</summary>
                <ul className="mt-1 space-y-1 text-ink">
                  {prices.repair_scenarios.map((s) => (
                    <li key={s.id}>
                      {s.title} <span className="text-muted">— for: {s.needs.join('; ')} (a possibility, not a diagnosis)</span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </>
        )}
      </section>

      {/* 4. Services */}
      <section className="space-y-4" aria-label="Local services">
        <Heading>Shops near you</Heading>
        {!services ? (
          research.status === 'processing' ? <Loading label="Searching…" /> : <p className="text-[15px] text-muted">Not available.</p>
        ) : (
          <>
            <Issues issues={services.issues} />
            {services.services.length === 0 && !services.issues.length && (
              <p className="text-[15px] text-muted">No matching services found in {services.area_label}.</p>
            )}
            {services.services.length > 0 && <ShopCards services={services.services} />}
            {services.notes.map((n) => (
              <p key={n} className="text-[13px] text-muted">
                {n}
              </p>
            ))}
            {services.attribution && <p className="text-[13px] text-muted">{services.attribution}</p>}
            <p className="text-[13px] text-muted">The app never contacts, books or sends photos to these businesses.</p>
          </>
        )}
      </section>

      {recommendation && (
        <section className="space-y-3" aria-label="Notes">
          <Heading>Notes on these results</Heading>
          <ul className="space-y-1 text-[14px] text-ink">
            {recommendation.conditional_findings.map((c) => (
              <li key={c}>– {c}</li>
            ))}
          </ul>
          <ul className="space-y-1 text-[13px] text-muted">
            {recommendation.disclaimers.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </section>
      )}
        </div>
      </details>

      <div data-print="hide" className="flex flex-wrap gap-3">
        <Button onClick={() => void download()} loading={downloading} disabled={research.status === 'processing'}>
          {!downloading && <Download aria-hidden className="size-4" />} {downloading ? 'Preparing report…' : 'Download report (Markdown)'}
        </Button>
        <Button
          variant="secondary"
          onClick={() => {
            // Folded details would print empty, so open them first.
            document.querySelectorAll('details').forEach((d) => (d.open = true))
            window.print()
          }}
        >
          <Printer aria-hidden className="size-4" /> Print / Save as PDF
        </Button>
        <Button variant="secondary" onClick={actions.startResearch} loading={research.status === 'processing'}>
          {research.status === 'processing' ? 'Searching…' : 'Search again'}
        </Button>
      </div>
      {downloadError && (
        <p role="alert" className="text-[15px] text-danger">
          {downloadError}
        </p>
      )}
      <p className="text-[14px] text-muted">
        Nothing is saved. Download the report before closing or refreshing this page.
      </p>
    </div>
  )
}
