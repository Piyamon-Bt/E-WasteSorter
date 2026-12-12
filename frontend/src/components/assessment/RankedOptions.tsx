import { ArrowRight, Leaf, MapPin, Recycle, TriangleAlert } from 'lucide-react'
import { Caret } from '../ui/Caret'
import { actionIcons, priceTypeIcons } from '../../content/icons'
import { actionLabels, formatMoney, gradeNames, priceTypeLabels } from '../../content/labels'
import { useAssessment } from '../../state/AssessmentContext'
import { useNavigation } from '../../state/Navigation'
import { selectEffectiveObservations } from '../../state/selectors'
import type { ActionOption, LocalService, RankedOption, RecommendationResult, RepairBreakdown } from '../../types/api'
import { StatusPill } from '../ui/StatusPill'

function siteName(url: string, title = '') {
  try {
    const host = new URL(url).hostname.replace(/^www\./, '')
    // A Thai (or other non-Latin) web address is stored in an unreadable "xn--" form.
    return host.includes('xn--') ? (title && title !== url ? (title.length > 40 ? `${title.slice(0, 40)}…` : title) : 'source page') : host
  } catch {
    return url
  }
}

function Sources({ sources }: { sources: { title: string; url: string }[] }) {
  if (!sources.length) return null
  return (
    <span className="text-muted">
      {' · '}
      {sources.map((s, i) => (
        <span key={s.url}>
          {i > 0 && ', '}
          <a href={s.url} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-2">
            {siteName(s.url, s.title)}
          </a>
        </span>
      ))}
    </span>
  )
}

/** The one number on a card: costs and losses are red, and a loss is written as a positive amount. */
function Amount({ r, large = false }: { r: RankedOption; large?: boolean }) {
  if (!r.amount_label) return null
  const out = r.amount_kind === 'cost' || r.amount_kind === 'loss'
  return (
    <p className="flex flex-wrap items-baseline gap-x-2 text-[15px]">
      <span className="text-muted">{r.amount_label}</span>
      {r.amount && (
        <span className={`font-semibold whitespace-nowrap tabular-nums ${large ? 'text-[22px]' : 'text-[18px]'} ${out ? 'text-danger' : 'text-ink'}`}>
          {r.amount_rough && <span className="font-normal">about </span>}
          {formatMoney(r.amount)}
        </span>
      )}
    </p>
  )
}

const needFor: Partial<Record<RankedOption['action'], LocalService['category']>> = {
  resell_as_is: 'buyback',
  repair_then_reuse: 'repair',
  repair_then_resell: 'repair',
}
const placeWord = { buyback: 'buyback shop', repair: 'repair shop', recycling: 'recycling point' } as const

/** Up to two nearby places for one need. A place is only called a shop of that kind when something supports it. */
function NearbyLinks({ services, category }: { services: LocalService[]; category: LocalService['category'] }) {
  const all = services.filter((s) => s.category === category)
  const shown = [...all.filter((s) => s.evidence), ...all.filter((s) => !s.evidence)].slice(0, 2)
  if (!shown.length) return null
  return (
    <ul className="mt-3 flex flex-wrap gap-2 text-[13px]" aria-label={`Nearby ${placeWord[category]}s`}>
      {shown.map((s, i) => {
        const body = (
          <>
            <MapPin aria-hidden className="size-3.5 shrink-0" />
            <span>
              {s.name}
              <span className="text-muted">
                {' · '}
                {s.evidence ? placeWord[category] : `possible ${placeWord[category]}, not confirmed`}
                {s.distance_km != null && ` · ${s.distance_km} km`}
              </span>
            </span>
          </>
        )
        const cls = 'inline-flex min-h-9 items-center gap-1.5 rounded-full border border-line px-3 text-ink'
        return (
          <li key={s.place_id ?? i}>
            {s.maps_url ? (
              <a href={s.maps_url} target="_blank" rel="noopener noreferrer" className={`${cls} hover:border-neutral-400`}>
                {body}
              </a>
            ) : (
              <span className={cls}>{body}</span>
            )}
          </li>
        )
      })}
    </ul>
  )
}

/** The calculation, sources and first step for one option: everything behind the single number on its card. */
function OptionDetails({ option }: { option: ActionOption }) {
  const isSale = option.action === 'resell_as_is' || option.action === 'repair_then_resell'
  return (
    <div className="space-y-3 pt-2 text-[13px]">
      {isSale && option.gross_sale && option.action === 'repair_then_resell' && (
        <p className="text-ink tabular-nums">
          Resale estimate {formatMoney(option.gross_sale)}
          <span className="text-danger">
            {' − '}estimated repair {formatMoney(option.repair_cost)}
            {option.repair_cost && !option.repair_cost_complete && ' (priced scenarios only)'}
          </span>
        </p>
      )}
      {isSale && option.price_basis && (
        <div>
          <p className="text-muted">Where the sale price comes from</p>
          <p className="mt-1 text-ink">
            {option.price_basis}
            <Sources sources={option.price_sources} />
          </p>
        </div>
      )}
      {option.sale_channels.length > 0 && (
        <div>
          <p className="text-muted">Prices found</p>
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
                </li>
              )
            })}
          </ul>
        </div>
      )}
      {option.prerequisites.length > 0 && (
        <ul className="space-y-1 text-[14px] text-ink">
          {option.prerequisites.map((p, i) => (
            <li key={p} className="flex gap-2">
              <ArrowRight aria-hidden className="mt-0.5 size-4 shrink-0 text-accent" />
              <span>
                {i === 0 && <span className="text-muted">Before you do this: </span>}
                {p}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** One shared explanation of the repair estimate, built from the scenarios the calculation actually evaluated. */
export function RepairBreakdownCard({ breakdown }: { breakdown: RepairBreakdown }) {
  return (
    <details id="repair-breakdown" className="group/rb rounded-lg border border-line">
      <summary className="flex min-h-12 cursor-pointer items-center gap-2 px-4 py-2 text-[15px] font-medium text-ink sm:px-5">
        <Caret className="group-open/rb:rotate-90" />
        <span className="flex flex-wrap gap-x-2">
          How the repair cost was worked out
          <span className="font-normal text-muted tabular-nums">
            · {breakdown.total ? formatMoney(breakdown.total) : 'cannot be estimated yet'}
            {breakdown.total && !breakdown.complete && ' (not complete)'}
          </span>
        </span>
      </summary>
      <div className="space-y-4 border-t border-line p-4 text-[14px] sm:p-5">
        {breakdown.caveat && <p className="text-ink">{breakdown.caveat}</p>}
        <div>
          <p className="text-muted">
            {breakdown.scenarios.length > 1 ? 'Scenarios compared: only one of these applies' : 'What the total covers'}
          </p>
          <ul className="mt-2 space-y-2">
            {breakdown.scenarios.map((sc) => (
              <li key={sc.condition + sc.work.join()} className="rounded-md bg-faint px-3 py-2">
                <p className="text-ink">{sc.condition}</p>
                <p className="mt-0.5 flex flex-wrap items-baseline justify-between gap-x-4 text-ink">
                  <span className="text-muted">{sc.work.join(' + ')}</span>
                  <span className={`font-medium tabular-nums ${sc.subtotal ? 'text-danger' : 'text-muted'}`}>
                    {sc.subtotal ? formatMoney(sc.subtotal) : 'no subtotal'}
                  </span>
                </p>
                {sc.unpriced.length > 0 && <p className="mt-0.5 text-[13px] text-muted">No price found for: {sc.unpriced.join(', ')}. Not counted as zero.</p>}
                {sc.partial.length > 0 && <p className="mt-0.5 text-[13px] text-muted">Labour not included for: {sc.partial.join(', ')}.</p>}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="text-muted">Each repair and the prices behind it</p>
          <ul className="mt-2 space-y-2 text-ink">
            {breakdown.parts.map((p) => (
              <li key={p.title}>
                <span className="font-medium">{p.title}</span>
                {p.alternative && <span className="text-muted"> (a possible repair, not confirmed)</span>}:{' '}
                <span className={`tabular-nums ${p.cost ? 'text-danger' : ''}`}>{p.cost ? formatMoney(p.cost) : 'no price found'}</span>
                {p.cost && <span className="text-muted"> · {p.basis}</span>}
                <Sources sources={p.sources} />
                <span className="block text-[13px] text-muted">
                  For: {p.possible_for.join('; ')}. {p.evidence}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </details>
  )
}

const statusText = { unsuitable: 'Not suitable', not_evaluated: 'Cannot be judged yet' } as const

/** What RESpark recommends, why, and what could still change it. Counts come from the same check results as the list below. */
export function ResultsHeadline({ recommendation }: { recommendation: RecommendationResult }) {
  const { state } = useAssessment()
  const { goToSection } = useNavigation()
  const { functional, identity } = state
  const top = recommendation.ranked.find((r) => r.rank === 1)
  const grade = recommendation.grade
  const outcomes = functional.data?.outcomes ?? []
  const pass = outcomes.filter((o) => o.status === 'pass').length
  const fail = outcomes.filter((o) => o.status === 'fail').length
  // Checks that cannot be done because the device does not power on are not pending: there is nothing to finish.
  const noPower = outcomes.filter((o) => o.status === 'unavailable_power_failed')
  const pending = outcomes.filter((o) => o.status !== 'pass' && o.status !== 'fail' && o.status !== 'unavailable_power_failed')
  const unrated = outcomes.filter((o) => o.status === 'fail' && o.level === null)
  const observations = selectEffectiveObservations(state).filter((o) => !o.withdrawn)
  const damage = observations.filter((o) => o.current.kind === 'physical_damage').length
  const wear = observations.filter((o) => o.current.kind === 'cosmetic_wear').length
  const model =
    identity && identity.status !== 'unknown' ? [identity.brand, identity.model, identity.storage].filter(Boolean).join(' ') : 'Unknown model'
  const Icon = top ? actionIcons[top.action] : null
  const stopped = !!functional.data?.blocked_by_safety

  return (
    <section aria-label="Recommendation" className="rounded-lg border border-line bg-white p-5 sm:p-6">
      <p className="text-[12px] font-medium tracking-[0.04em] text-muted uppercase">Result for {model}</p>
      {top ? (
        <>
          <h3 className="mt-2 flex flex-wrap items-center gap-2 text-[24px] leading-tight font-semibold text-ink">
            {Icon && <Icon aria-hidden className="size-6 text-accent" />}
            <span className="text-[15px] font-normal text-muted">We recommend</span> {actionLabels[top.action]}
          </h3>
          <p className="mt-2 text-[16px] text-ink">{top.reason}</p>
          <div className="mt-2">
            <Amount r={top} />
          </div>
          {top.next_step && (
            <p className="mt-3 flex gap-2 text-[15px] text-ink">
              <ArrowRight aria-hidden className="mt-1 size-4 shrink-0 text-accent" />
              <span>
                <span className="text-muted">Next: </span>
                {top.next_step}
              </span>
            </p>
          )}
        </>
      ) : (
        <h3 className="mt-2 text-[20px] leading-snug font-semibold text-ink">{recommendation.headline_note}</h3>
      )}

      <dl className="mt-5 grid gap-x-6 gap-y-3 border-t border-line pt-4 text-[14px] sm:grid-cols-3">
        <div>
          <dt className="text-muted">Condition grade</dt>
          <dd className="mt-0.5 font-medium text-ink">
            {grade ? `${grade.grade} · ${gradeNames[grade.grade]}` : 'Not graded'}
            {grade?.provisional && <span className="font-normal text-warning"> (could change)</span>}
          </dd>
          {grade?.reasons[0] && <dd className="mt-0.5 text-[13px] text-muted">Decided by: {grade.reasons[0]}</dd>}
        </div>
        <div>
          <dt className="text-muted">Your checks</dt>
          <dd className="mt-0.5 font-medium text-ink">
            {stopped
              ? 'Stopped for safety'
              : outcomes.length
                ? [
                    `${pass} passed`,
                    `${fail} failed`,
                    (pending.length > 0 || noPower.length === 0) && `${pending.length} not tested`,
                    noPower.length > 0 && `${noPower.length} not possible`,
                  ]
                    .filter(Boolean)
                    .join(' · ')
                : 'Not recorded'}
          </dd>
          {!stopped && outcomes.length > 0 && (
            <dd className="mt-0.5 text-[13px] text-muted">
              {fail
                ? `Your checks identified ${fail} functional issue${fail === 1 ? '' : 's'}: ${outcomes
                    .filter((o) => o.status === 'fail')
                    .map((o) => o.label)
                    .join(', ')}.`
                : 'Your checks identified no functional issue.'}
            </dd>
          )}
        </div>
        <div>
          <dt className="text-muted">Photos</dt>
          <dd className="mt-0.5 font-medium text-ink">
            {damage || wear ? [damage && `${damage} damage`, wear && `${wear} cosmetic wear`].filter(Boolean).join(' · ') : 'No visible damage'}
          </dd>
          <dd className="mt-0.5 text-[13px] text-muted">
            {damage
              ? 'Photos showed physical damage. This is separate from how the device works.'
              : wear
                ? 'Photos showed cosmetic wear only.'
                : 'Photos showed no damage. They cannot show how the device works.'}
          </dd>
        </div>
      </dl>

      {!stopped && outcomes.length > 0 && pending.length === 0 && unrated.length === 0 && (
        <p className="mt-3 text-[13px] text-muted">
          {noPower.length > 0
            ? `${noPower.length} checks could not be done because the device does not power on. Nothing else is left to answer.`
            : `All ${outcomes.length} checks are answered.`}
        </p>
      )}
      {!stopped && (pending.length > 0 || unrated.length > 0 || !outcomes.length) && (
        <div role="note" className="mt-4 flex flex-wrap items-start justify-between gap-3 rounded-md border border-yellow-400 bg-yellow-100 px-4 py-3 text-[14px] text-ink">
          <p className="flex min-w-0 flex-1 gap-2">
            <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
            <span>
              <span className="font-medium">Needs confirmation. </span>
              {!outcomes.length && 'No functional checks are recorded. '}
              {pending.length > 0 && (
                <>
                  {pending.length} of {outcomes.length} checks still pending: {pending.map((o) => o.label).join(', ')}.{' '}
                </>
              )}
              {unrated.length > 0 && <>How badly it fails is not confirmed for: {unrated.map((o) => o.label).join(', ')}. </>}
              This could change the grade, the prices and the recommendation.
            </span>
          </p>
          <button type="button" onClick={() => goToSection('functionality')} className="min-h-9 shrink-0 rounded-full border border-ink px-3 text-[13px] font-medium text-ink">
            Go to the checks
          </button>
        </div>
      )}
    </section>
  )
}

/** The four options in recommendation order, each with one reason, one labelled number and its details folded away. */
export function RankedOptions({ recommendation, services }: { recommendation: RecommendationResult; services: LocalService[] }) {
  const byAction = (a: string) => recommendation.options.find((o) => o.action === a)
  return (
    <section aria-label="Your options" className="space-y-4">
      <h3 className="text-[19px] font-medium text-ink">Your options, best first</h3>
      <ol className="space-y-3">
        {recommendation.ranked.map((r) => {
          const Icon = actionIcons[r.action]
          const option = byAction(r.action)
          const need = needFor[r.action]
          const off = r.status !== 'ranked'
          return (
            <li key={r.action} className={`rounded-lg border border-line p-4 sm:p-5 print-break-avoid ${off ? 'bg-faint' : 'bg-white'}`}>
              <div className="flex flex-wrap items-start gap-x-3 gap-y-2">
                {r.rank !== null ? (
                  <span
                    aria-label={`Rank ${r.rank}`}
                    className={`flex size-8 shrink-0 items-center justify-center rounded-full text-[14px] font-semibold tabular-nums ${
                      r.rank === 1 ? 'bg-accent text-white' : 'bg-faint text-muted'
                    }`}
                  >
                    {r.rank}
                  </span>
                ) : (
                  <StatusPill tone={r.status === 'unsuitable' ? 'neutral' : 'warn'}>{statusText[r.status as 'unsuitable' | 'not_evaluated']}</StatusPill>
                )}
                <h4 className={`flex min-w-0 flex-1 items-center gap-2 text-[17px] font-semibold ${off ? 'text-muted' : 'text-ink'}`}>
                  <Icon aria-hidden className="size-5 shrink-0 text-muted" />
                  {actionLabels[r.action]}
                </h4>
                <div className="flex flex-wrap gap-1.5">
                  {r.best_for_money && <span className="rounded-full bg-ink px-2.5 py-0.5 text-[12px] font-medium text-white">Best for money</span>}
                  {r.keeps_in_use && (
                    <span className="flex items-center gap-1 rounded-full bg-success px-2.5 py-0.5 text-[12px] font-medium text-white">
                      <Leaf aria-hidden className="size-3.5" /> Keeps your device in use longer
                    </span>
                  )}
                </div>
              </div>
              <p className={`mt-2 text-[15px] ${off ? 'text-muted' : 'text-ink'}`}>{r.reason}</p>
              {!off && (
                <div className="mt-2">
                  <Amount r={r} />
                  {r.amount_note && <p className="mt-0.5 text-[13px] text-muted">{r.amount_note}</p>}
                </div>
              )}
              {r.next_step && (
                <p className="mt-2 flex gap-2 text-[14px] text-ink">
                  <ArrowRight aria-hidden className="mt-0.5 size-4 shrink-0 text-accent" />
                  <span>
                    <span className="text-muted">Next: </span>
                    {r.next_step}
                  </span>
                </p>
              )}
              {recommendation.repair_breakdown && (r.action === 'repair_then_reuse' || r.action === 'repair_then_resell') && r.status !== 'unsuitable' && (
                <button
                  type="button"
                  className="mt-2 min-h-9 text-[14px] text-accent underline underline-offset-2"
                  onClick={() => {
                    // The breakdown sits at the top of "Assessment and price details": open both, then light up that section.
                    const el = document.getElementById('result-details') as HTMLDetailsElement | null
                    const breakdown = document.getElementById('repair-breakdown') as HTMLDetailsElement | null
                    if (!el) return
                    el.open = true
                    if (breakdown) breakdown.open = true
                    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
                    // Light it up so the eye lands on it after the scroll; restart the effect on a second click.
                    el.classList.remove('spotlight')
                    void el.offsetWidth
                    el.classList.add('spotlight')
                    window.setTimeout(() => el.classList.remove('spotlight'), 3200)
                  }}
                >
                  See how the repair cost was worked out
                </button>
              )}
              {need && r.status !== 'unsuitable' && <NearbyLinks services={services} category={need} />}
              {option && !off && (option.price_basis || option.sale_channels.length > 0 || option.prerequisites.length > 0) && (
                <details className="mt-2 text-[14px]">
                  <summary className="min-h-9 cursor-pointer py-1 text-accent">Price sources and other steps</summary>
                  <OptionDetails option={option} />
                </details>
              )}
            </li>
          )
        })}
      </ol>

      {recommendation.recycling && (
        <div className={`rounded-lg border p-4 sm:p-5 ${recommendation.recycling.recommended ? 'border-ink' : 'border-line'}`}>
          <p className="flex items-center gap-2 text-[15px] font-medium text-ink">
            <Recycle aria-hidden className="size-4 shrink-0 text-muted" />
            {recommendation.recycling.recommended ? 'Recycling is recommended' : 'Recycling'}
          </p>
          <p className="mt-1 text-[14px] text-ink">{recommendation.recycling.reason}</p>
          {recommendation.recycling.recommended && (
            <p className="mt-2 flex gap-2 text-[14px] text-ink">
              <ArrowRight aria-hidden className="mt-0.5 size-4 shrink-0 text-accent" />
              <span>
                <span className="text-muted">Next: </span>
                {recommendation.recycling.action}
              </span>
            </p>
          )}
          <NearbyLinks services={services} category="recycling" />
          {recommendation.disposal_guidance.length > 0 && (
            <details className="mt-2 text-[14px]">
              <summary className="min-h-9 cursor-pointer py-1 text-accent">How to recycle it safely</summary>
              <ul className="mt-1 space-y-1.5 text-ink">
                {recommendation.disposal_guidance.map((g) => (
                  <li key={g} className="flex gap-2">
                    <ArrowRight aria-hidden className="mt-0.5 size-4 shrink-0 text-muted" />
                    {g}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}
    </section>
  )
}
