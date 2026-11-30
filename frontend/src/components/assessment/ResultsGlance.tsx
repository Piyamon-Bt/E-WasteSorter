import { AlertTriangle, CheckCircle2, CircleHelp, Leaf, Wallet, type LucideIcon } from 'lucide-react'
import { actionLabels, formatMoney } from '../../content/labels'
import { useAssessment } from '../../state/AssessmentContext'
import { selectEffectiveObservations } from '../../state/selectors'
import type { ActionOption, CheckStatus } from '../../types/api'
import { toneClasses, type Tone } from '../../lib/tones'
import { StatusPill } from '../ui/StatusPill'

interface Tile {
  label: string
  value: string
  detail: string
  tone: Tone
}

const icons: Record<Tone, LucideIcon> = { good: CheckCircle2, warn: CircleHelp, bad: AlertTriangle, neutral: CircleHelp }

function countStatuses(statuses: CheckStatus[]) {
  const pass = statuses.filter((s) => s === 'pass').length
  const fail = statuses.filter((s) => s === 'fail').length
  return { pass, fail, unknown: statuses.length - pass - fail }
}

/** Value shown for an option in the "best option" cards: cash for sales, avoided cost for reuse. */
function optionValue(o: ActionOption | undefined) {
  if (!o) return null
  if (o.net_proceeds) return { amount: formatMoney(o.net_proceeds), label: 'Estimated net proceeds' }
  if (o.avoided_cost) return { amount: formatMoney(o.avoided_cost), label: 'Avoided cost (not cash)' }
  return null
}

/** One-glance summary at the top of the results: four status tiles and the two leading options. */
export function ResultsGlance() {
  const { state } = useAssessment()
  const { functional, research } = state
  const recommendation = research.recommendation
  const observations = selectEffectiveObservations(state).filter((o) => !o.withdrawn)

  const riskOpen = observations.some((o) => o.openRisk) || !!functional.data?.blocked_by_safety
  const damage = observations.filter((o) => o.current.kind === 'physical_damage').length
  const wear = observations.filter((o) => o.current.kind === 'cosmetic_wear').length
  const checks = countStatuses(functional.data?.outcomes.map((o) => o.status) ?? [])

  const tiles: Tile[] = [
    riskOpen
      ? { label: 'Safety', value: 'Suspected risk', detail: 'Do not power on or charge', tone: 'bad' }
      : { label: 'Safety', value: 'No open risk', detail: 'From photos and your review', tone: 'good' },
    {
      label: 'Visible condition',
      value: damage ? `${damage} damage${wear ? ` · ${wear} wear` : ''}` : wear ? `${wear} cosmetic wear` : 'No visible damage',
      detail: damage ? 'Physical damage found' : wear ? 'Wear only, no repair needed' : 'From external photos only',
      tone: damage ? 'bad' : wear ? 'warn' : 'good',
    },
    functional.data?.blocked_by_safety || !functional.data
      ? { label: 'Function', value: 'Not tested', detail: riskOpen ? 'Stopped for safety' : 'Checks not recorded', tone: 'neutral' }
      : {
          label: 'Function',
          value: [checks.pass && `${checks.pass} pass`, checks.fail && `${checks.fail} fail`, checks.unknown && `${checks.unknown} unknown`]
            .filter(Boolean)
            .join(' · '),
          detail: 'User-reported checks',
          tone: checks.fail ? 'bad' : checks.unknown ? 'warn' : 'good',
        },
    !recommendation
      ? { label: 'Price evidence', value: 'Pending', detail: 'Still searching', tone: 'neutral' }
      : recommendation.financial_ranking.complete
        ? { label: 'Price evidence', value: 'Complete', detail: 'Ranking is definitive', tone: 'good' }
        : recommendation.financial_ranking.conditional.length || recommendation.financial_ranking.order.length
          ? { label: 'Price evidence', value: 'Conditional', detail: 'Some inputs are incomplete', tone: 'warn' }
          : { label: 'Price evidence', value: 'Insufficient', detail: 'Not enough local prices', tone: 'neutral' },
  ]

  const byAction = (a: string | undefined) => recommendation?.options.find((o) => o.action === a)
  const fin = recommendation && (recommendation.financial_ranking.order[0] ?? recommendation.financial_ranking.conditional[0])
  const finConditional = !!recommendation && !recommendation.financial_ranking.order.length && !!fin
  const res = recommendation?.resource_ranking.order[0]

  return (
    <section aria-label="Summary at a glance" className="space-y-4">
      <ul className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {tiles.map((t) => {
          const Icon = icons[t.tone]
          return (
            <li key={t.label} className={`rounded-lg p-4 ${toneClasses[t.tone].tile}`}>
              <p className="flex items-center gap-1.5 text-[12px] font-medium tracking-[0.04em] text-muted uppercase">
                <Icon aria-hidden className={`size-3.5 ${toneClasses[t.tone].text}`} />
                {t.label}
              </p>
              <p className="mt-1 text-[17px] leading-snug font-semibold text-ink">{t.value}</p>
              <p className="mt-0.5 text-[13px] text-muted">{t.detail}</p>
            </li>
          )
        })}
      </ul>

      {recommendation && (
        <div className="grid gap-3 sm:grid-cols-2">
          {[
            { key: 'fin', icon: Wallet, title: 'Best for money', action: fin, conditional: finConditional },
            { key: 'res', icon: Leaf, title: 'Longest device life', action: res, conditional: false },
          ].map(({ key, icon: Icon, title, action, conditional }) => {
            const value = key === 'fin' ? optionValue(byAction(action ?? undefined)) : null
            return (
              <div key={key} className="rounded-lg border border-line bg-white p-4">
                <p className="flex items-center gap-1.5 text-[12px] font-medium tracking-[0.04em] text-muted uppercase">
                  <Icon aria-hidden className="size-3.5 text-accent" /> {title}
                </p>
                {action ? (
                  <>
                    <p className="mt-1 flex flex-wrap items-center gap-2 text-[19px] font-semibold text-ink">
                      {actionLabels[action]}
                      {conditional && <StatusPill tone="warn">Conditional</StatusPill>}
                    </p>
                    {value && (
                      <p className="mt-1 text-[15px] text-ink">
                        <span className="font-semibold">{value.amount}</span>{' '}
                        <span className="text-[13px] text-muted">{value.label}</span>
                      </p>
                    )}
                    {key === 'res' && <p className="mt-1 text-[13px] text-muted">Keeps the device in use the longest</p>}
                  </>
                ) : (
                  <p className="mt-1 text-[15px] text-muted">Not enough price evidence to rank</p>
                )}
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
