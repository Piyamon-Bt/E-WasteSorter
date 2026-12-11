import { ArrowRight, Check, Download, Leaf, Loader2, Printer, Recycle } from 'lucide-react'
import { useState } from 'react'
import { viewLabel } from '../../content/devices'
import {
  actionLabels,
  checkStatusLabels,
  formatDate,
  formatMoney,
  kindLabels,
  kindOrder,
  priceTypeLabels,
} from '../../content/labels'
import { effectiveObservation, hasOpenRisk, isWithdrawn } from '../../lib/observations'
import { useAssessment } from '../../state/AssessmentContext'
import { useNavigation } from '../../state/Navigation'
import type { ActionOption, ProviderIssue, Ranking } from '../../types/api'
import { Button } from '../ui/Button'
import { toneClasses, type Tone } from '../../lib/tones'
import { StatusPill } from '../ui/StatusPill'
import { BuybackCard } from './BuybackCard'
import { ResultsGlance } from './ResultsGlance'
import { PriceCards, ShopCards } from './MarketCards'
import { actionIcons, priceTypeIcons } from '../../content/icons'
import { InfoTip } from '../ui/InfoTip'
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

const financialStatus: Record<ActionOption['financial_status'], { label: string; tone: Tone }> = {
  complete: { label: 'Solid estimate', tone: 'good' },
  conditional: { label: 'Rough estimate', tone: 'warn' },
  insufficient: { label: 'Not enough data', tone: 'neutral' },
}

const kindTone: Record<string, Tone> = {
  suspected_safety_risk: 'bad',
  physical_damage: 'bad',
  cosmetic_wear: 'warn',
  unassessable: 'neutral',
}

const checkTone = (status: string): Tone =>
  status === 'pass' ? 'good' : status === 'fail' ? 'bad' : status === 'blocked_by_safety' ? 'bad' : 'warn'

function siteName(url: string, title = '') {
  try {
    const host = new URL(url).hostname.replace(/^www\./, '')
    // A Thai (or other non-Latin) web address is stored in an unreadable "xn--" form.
    return host.includes('xn--') ? (title && title !== url ? (title.length > 40 ? `${title.slice(0, 40)}…` : title) : 'source page') : host
  } catch {
    return url
  }
}

/** Plain list of the prices that are missing, so the user knows what to ask a shop for. */
/** The two ranked lists under the option cards are hidden for now; set to true to bring them back. */
const SHOW_RANKINGS: boolean = false

function missingPrices(options: ActionOption[], ranking: Ranking): string[] {
  const out = new Set<string>()
  for (const o of options) {
    for (const p of o.repair_cost_parts) {
      if (!p.cost) out.add(`A repair price for: ${p.title}`)
      else if (p.basis.startsWith('part price only')) out.add(`The labour cost for: ${p.title}`)
    }
    if (ranking.unranked.includes(o.action) && o.action !== 'recycle' && !o.gross_sale) {
      out.add(`A sale or buyback price for: ${actionLabels[o.action]}`)
    }
  }
  return [...out]
}

function OptionCard({ option, badges }: { option: ActionOption; badges: string[] }) {
  // Fix it and keep it earns no cash, so its card shows only what the repair costs.
  const fixAndKeep = option.action === 'repair_then_reuse'
  const isSale = option.action === 'resell_as_is' || option.action === 'repair_then_resell'
  // Keep using it shows no money: it says whether the device is still fit to use.
  const keep = option.action === 'reuse'
  const status = financialStatus[option.financial_status]
  const Icon = actionIcons[option.action]
  return (
    <li className={`rounded-lg border border-l-4 border-line p-5 print-break-avoid ${toneClasses[status.tone].border}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="flex items-center gap-2 text-[17px] font-semibold text-ink">
          <Icon aria-hidden className="size-5 text-muted" />
          {actionLabels[option.action]}
        </h4>
        <div className="flex flex-wrap gap-1.5">
          {badges.map((b) => (
            <span key={b} className="rounded-full bg-ink px-2.5 py-0.5 text-[12px] font-medium text-white">
              {b}
            </span>
          ))}
          {(keep || fixAndKeep) && (
            <span className="flex items-center gap-1 rounded-full bg-success px-2.5 py-0.5 text-[12px] font-medium text-white">
              <Leaf aria-hidden className="size-3.5" /> Long device life
            </span>
          )}
          {!keep && (
            <>
              <StatusPill tone={status.tone}>{status.label}</StatusPill>
              <InfoTip term="estimate" label={status.label} />
            </>
          )}
        </div>
      </div>
      <p className="mt-1 text-[15px] text-ink">{option.summary}</p>

      {keep && (
        <p className="mt-3 rounded-md bg-faint px-4 py-3 text-[15px] font-medium text-ink">
          {option.prerequisites.length === 0
            ? 'Still in good condition. You can keep using it.'
            : 'It still works, so you can keep using it, but check the problems found first.'}
        </p>
      )}
      <div className={`mt-3 flex flex-wrap items-end gap-x-6 gap-y-2 rounded-md bg-faint px-4 py-3 ${keep ? 'hidden' : ''}`}>
        <div>
          <p className="flex items-center gap-1 text-[13px] text-muted">
            {fixAndKeep ? 'Repair cost' : isSale ? 'You keep' : option.action === 'recycle' ? 'Value' : 'You save (not cash)'}
            {!fixAndKeep && <InfoTip term={isSale ? 'net' : 'avoided_cost'} label={isSale ? 'You keep' : 'You save'} />}
          </p>
          {(fixAndKeep ? option.repair_cost : isSale ? option.net_proceeds : option.avoided_cost) ? (
            <p
              className={`text-[22px] font-semibold tabular-nums ${
                fixAndKeep || (isSale && option.net_proceeds && option.net_proceeds.min < 0) ? 'text-danger' : 'text-ink'
              }`}
            >
              {formatMoney(fixAndKeep ? option.repair_cost : isSale ? option.net_proceeds : option.avoided_cost)}
              {fixAndKeep && !option.repair_cost_complete && <span className="text-[13px] font-normal text-muted"> (incomplete)</span>}
            </p>
          ) : (
            <p className="text-[15px] text-muted">Not enough price data</p>
          )}
        </div>
        {isSale && (
          <p className="pb-1 text-[13px] text-muted tabular-nums">
            {isSale && <>Sale {formatMoney(option.gross_sale)}</>}
            {option.action.startsWith('repair') && (
              <span className={option.repair_cost ? 'text-danger' : ''}>
                {isSale ? ' − ' : ''}Repair {formatMoney(option.repair_cost)}
                {option.repair_cost && !option.repair_cost_complete && ' (incomplete)'}
              </span>
            )}
          </p>
        )}
      </div>

      {isSale && option.price_basis && (
        <div className="mt-3 text-[13px]">
          <p className="text-muted">Where the sale price comes from</p>
          <p className="mt-1 text-ink">
            {option.price_basis}
            {option.price_sources.length > 0 && (
              <span className="text-muted">
                {' '}
                ·{' '}
                {option.price_sources.map((s, i) => (
                  <span key={s.url}>
                    {i > 0 && ', '}
                    <a href={s.url} target="_blank" rel="noreferrer" className="text-accent underline">
                      {siteName(s.url, s.title)}
                    </a>
                  </span>
                ))}
              </span>
            )}
          </p>
        </div>
      )}
      {option.repair_cost_parts.length > 0 && (
        <div className="mt-3 text-[13px]">
          <p className="text-muted">Where the repair cost comes from</p>
          <ul className="mt-1 space-y-1 text-ink">
            {option.repair_cost_parts.map((p) => (
              <li key={p.title}>
                <span className="font-medium">{p.title}:</span>{' '}
                <span className={`tabular-nums ${p.cost ? 'text-danger' : ''}`}>{p.cost ? formatMoney(p.cost) : 'no price found'}</span>
                {p.cost && <span className="text-muted"> · {p.basis}</span>}
                {p.sources.length > 0 && (
                  <span className="text-muted">
                    {' · '}
                    {p.sources.map((s, i) => (
                      <span key={s.url}>
                        {i > 0 && ', '}
                        <a href={s.url} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-2">
                          {siteName(s.url, s.title)}
                        </a>
                      </span>
                    ))}
                  </span>
                )}
              </li>
            ))}
          </ul>
          {!option.repair_cost_complete && (
            <p className="mt-1 text-muted">Incomplete: at least one repair above has no full price, so the real cost can be higher.</p>
          )}
        </div>
      )}

      {option.prerequisites[0] && (
        <p className="mt-3 flex gap-2 text-[14px] text-ink">
          <ArrowRight aria-hidden className="mt-0.5 size-4 shrink-0 text-accent" />
          <span>
            <span className="text-muted">First: </span>
            {option.prerequisites[0]}
          </span>
        </p>
      )}

      {option.sale_channels.length > 0 && (
      <details className="mt-2 text-[14px]">
        <summary className="min-h-9 cursor-pointer py-1 text-accent">Prices found</summary>
        <div className="space-y-3 pt-1">
          {option.sale_channels.length > 0 && (
            <div>
              <ul className="mt-1 space-y-0.5 text-ink">
                {option.sale_channels.map((c) => {
                  const PIcon = priceTypeIcons[c.price_type]
                  return (
                    <li key={c.price_type + c.device_state}>
                      <PIcon aria-hidden className="mr-1.5 inline size-3.5 align-[-2px] text-muted" />
                      {priceTypeLabels[c.price_type]} ({c.device_state.replaceAll('_', ' ')}): {formatMoney(c.range)}{' '}
                      <span className="text-muted">
                        ({c.records} record{c.records === 1 ? '' : 's'}){c.used_for_calculation ? ' · used' : ''}
                      </span>
                      {c.note && <span className="block text-[13px] text-muted">{c.note}</span>}
                    </li>
                  )
                })}
              </ul>
            </div>
          )}
        </div>
      </details>
      )}
    </li>
  )
}

function RankingList({ title, ranking, options = [] }: { title: string; ranking: Ranking; options?: ActionOption[] }) {
  const amount = (a: string) => {
    const o = options.find((x) => x.action === a)
    return o?.net_proceeds ? formatMoney(o.net_proceeds) : null
  }
  const missing = ranking.complete ? [] : missingPrices(options, ranking)
  return (
    <div className="min-w-0">
      <h4 className="text-[17px] font-medium text-ink">{title}</h4>
      {ranking.order.length ? (
        <ol className="mt-2 space-y-1.5 text-[15px] text-ink">
          {ranking.order.map((a, i) => (
            <li key={a} className="flex items-center gap-2">
              <span
                className={`flex size-6 shrink-0 items-center justify-center rounded-full text-[12px] font-medium tabular-nums ${
                  i === 0 ? 'bg-accent text-white' : 'bg-faint text-muted'
                }`}
              >
                {i + 1}
              </span>
              <span className={i === 0 ? 'font-semibold' : ''}>{actionLabels[a]}</span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="mt-2 text-[15px] text-muted">
          {ranking.conditional.length
            ? 'Some prices are missing, so this is a rough order only.'
            : (ranking.loses_money ?? []).length
              ? 'No option earns money.'
              : 'Not enough prices were found to compare the options.'}
        </p>
      )}
      {ranking.conditional.length > 0 && (
        <div className="mt-2">
          {ranking.order.length > 0 && <p className="text-[14px] text-muted">Rough estimates (some prices missing):</p>}
          <ol className="list-decimal space-y-1 pl-5 text-[15px] text-ink">
            {ranking.conditional.map((a) => (
              <li key={a}>
                {actionLabels[a]}
                {amount(a) && (
                  <span className={`tabular-nums ${(options.find((x) => x.action === a)?.net_proceeds?.min ?? 0) < 0 ? 'text-danger' : 'text-muted'}`}>
                    {' '}
                    · about {amount(a)}
                  </span>
                )}
              </li>
            ))}
          </ol>
        </div>
      )}
      {ranking.unranked.filter((a) => a !== 'recycle').length > 0 && (
        <p className="mt-2 text-[14px] text-muted">
          Could not be priced: {ranking.unranked.filter((a) => a !== 'recycle').map((a) => actionLabels[a]).join(', ')}.
        </p>
      )}
      {(ranking.loses_money ?? []).map((a) => {
        const net = options.find((x) => x.action === a)?.net_proceeds
        return (
          <p key={a} className="mt-2 text-[14px] text-danger">
            {actionLabels[a]} would lose money
            {net && (
              <span className="tabular-nums">
                {' '}
                (about {formatMoney({ min: -net.max, max: -net.min, currency: net.currency })})
              </span>
            )}
            : the repair costs more than the sale price.
          </p>
        )
      })}
      {missing.length > 0 && (
        <div className="mt-3 rounded-md bg-faint px-3 py-2.5 text-[14px]">
          <p className="font-medium text-ink">To get a firm answer, find out:</p>
          <ul className="mt-1 space-y-0.5 text-ink">
            {missing.map((m) => (
              <li key={m}>– {m}</li>
            ))}
          </ul>
          <p className="mt-1 text-muted">Ask a nearby shop from the list below, or use “Search again”.</p>
        </div>
      )}
    </div>
  )
}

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

      {recommendation?.grade && <GradeCard grade={recommendation.grade} />}
      {recommendation?.buyback && <BuybackCard buyback={recommendation.buyback} />}
      {recommendation && <ResultsGlance />}

      {recommendation && recommendation.repair_advice.length > 0 && (
        <section className="space-y-4" aria-label="Repair advice">
          <Heading>Should you fix it?</Heading>
          <p className="text-[15px] text-muted">
            Most urgent first. Repair costs and price changes come from local shop prices, not guessed by the AI.
          </p>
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

      {/* 5. Options and rankings */}
      <section className="space-y-6" aria-label="Options and rankings">
        <Heading>All your options</Heading>
        {!recommendation ? (
          research.status === 'processing' ? <Loading label="Comparing the options…" /> : <p className="text-[15px] text-muted">Not available.</p>
        ) : (
          <>
            <ul className="space-y-1 text-[15px] text-ink">
              {recommendation.conditional_findings.map((c) => (
                <li key={c}>– {c}</li>
              ))}
            </ul>
            <ul className="space-y-4">
              {recommendation.options.map((o) => (
                <OptionCard
                  key={o.action}
                  option={o}
                  badges={[
                    ...(o.action === recommendation.financial_ranking.order[0] ? ['Best for money'] : []),
                  ]}
                />
              ))}
            </ul>
            {SHOW_RANKINGS && (
              <>
                <div className="grid gap-8 sm:grid-cols-2">
                  <RankingList title="Most money" ranking={recommendation.financial_ranking} options={recommendation.options} />
                  <RankingList title="Longest device life" ranking={recommendation.resource_ranking} />
                </div>
                {recommendation.rankings_differ && <p className="text-[15px] text-ink">{recommendation.rankings_differ}</p>}
              </>
            )}
            {recommendation.disposal_guidance.length > 0 && (
              <div>
                <p className="flex items-center gap-2 text-[15px] font-medium text-ink">
                  <Recycle aria-hidden className="size-4 text-muted" />
                  {recommendation.grade?.grade === 'D' ? 'Selling it for parts, or recycling it' : 'If you later want to get rid of it'}
                </p>
                <ul className="mt-2 space-y-1.5 text-[14px] text-ink">
                  {recommendation.disposal_guidance.map((g) => (
                    <li key={g} className="flex gap-2">
                      <ArrowRight aria-hidden className="mt-0.5 size-4 shrink-0 text-muted" />
                      {g}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <ul className="space-y-1 text-[13px] text-muted">
              {recommendation.disclaimers.map((d) => (
                <li key={d}>{d}</li>
              ))}
            </ul>
          </>
        )}
      </section>

      <div data-print="hide" className="flex flex-wrap gap-3">
        <Button onClick={() => void download()} loading={downloading} disabled={research.status === 'processing'}>
          {!downloading && <Download aria-hidden className="size-4" />} {downloading ? 'Preparing report…' : 'Download report (Markdown)'}
        </Button>
        <Button variant="secondary" onClick={() => window.print()}>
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
