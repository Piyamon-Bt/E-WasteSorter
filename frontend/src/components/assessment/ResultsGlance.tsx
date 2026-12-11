import { AlertTriangle, ArrowRight, CheckCircle2, CircleHelp, Leaf, Wallet, type LucideIcon } from 'lucide-react'
import { actionIcons } from '../../content/icons'
import { InfoTip } from '../ui/InfoTip'
import { actionLabels, formatMoney } from '../../content/labels'
import { useAssessment } from '../../state/AssessmentContext'
import { selectEffectiveObservations } from '../../state/selectors'
import type { ActionOption, CheckStatus } from '../../types/api'
import { toneClasses, type Tone } from '../../lib/tones'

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
  if (o.net_proceeds) return { amount: formatMoney(o.net_proceeds), label: 'You get about' }
  if (o.avoided_cost) return { amount: formatMoney(o.avoided_cost), label: 'You save (not cash) about' }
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

  const byAction = (a: string | undefined) => recommendation?.options.find((o) => o.action === a)
  const fin = recommendation && (recommendation.financial_ranking.order[0] ?? recommendation.financial_ranking.conditional[0])
  // The price tile and the wallet card describe the same estimate: the recommended option's own status.
  const bestStatus = byAction(fin ?? undefined)?.financial_status ?? 'insufficient'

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
          detail: 'From your checks',
          tone: checks.fail ? 'bad' : checks.unknown ? 'warn' : 'good',
        },
    !recommendation
      ? { label: 'Prices', value: 'Searching…', detail: 'Looking for local prices', tone: 'neutral' }
      : bestStatus === 'complete'
        ? { label: 'Prices', value: 'Solid', detail: 'Based on real local offers', tone: 'good' }
        : bestStatus === 'conditional'
          ? { label: 'Prices', value: 'Rough', detail: 'Some information is missing', tone: 'warn' }
          : { label: 'Prices', value: 'Not enough', detail: 'Few local prices found', tone: 'neutral' },
  ]

  const finConditional = byAction(fin ?? undefined)?.financial_status !== 'complete'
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
            { key: 'fin', icon: Wallet, title: 'Best for your wallet', action: fin, conditional: finConditional },
            { key: 'res', icon: Leaf, title: 'Best for the planet', action: res, conditional: false },
          ].map(({ key, icon: Icon, title, action, conditional }) => {
            const option = byAction(action ?? undefined)
            const value = key === 'fin' ? optionValue(option) : null
            const ActionIcon = action ? actionIcons[action] : null
            const next = option?.prerequisites[0]
            return (
              <div key={key} className="rounded-lg border border-line bg-white p-5">
                <p className="flex items-center gap-1.5 text-[12px] font-medium tracking-[0.04em] text-muted uppercase">
                  <Icon aria-hidden className="size-3.5 text-accent" /> {title}
                </p>
                {action ? (
                  <>
                    <p className="mt-2 flex flex-wrap items-center gap-2 text-[19px] font-semibold text-ink">
                      {ActionIcon && <ActionIcon aria-hidden className="size-5" />}
                      {actionLabels[action]}
                    </p>
                    {value && (
                      <p className="mt-2 text-[15px] text-ink">
                        <span className="text-muted">{value.label} </span>
                        <span className="text-[18px] font-semibold">{value.amount}</span>
                      </p>
                    )}
                    {key === 'fin' && (
                      <p className="mt-1 flex items-center gap-1 text-[13px] text-muted">
                        {conditional ? 'Rough estimate' : 'Solid estimate'} <InfoTip term="estimate" label="estimate" />
                      </p>
                    )}
                    {key === 'res' && <p className="mt-2 text-[14px] text-muted">Keeps the device in use the longest, so less e-waste.</p>}
                    {next && (
                      <p className="mt-3 flex gap-2 border-t border-line pt-3 text-[14px] text-ink">
                        <ArrowRight aria-hidden className="mt-0.5 size-4 shrink-0 text-accent" />
                        <span>
                          <span className="text-muted">First: </span>
                          {next}
                        </span>
                      </p>
                    )}
                  </>
                ) : key === 'fin' && recommendation.financial_ranking.loses_money.length > 0 ? (
                  <p className="mt-2 text-[15px] text-ink">
                    No option earns money.{' '}
                    <span className="text-muted">
                      {recommendation.financial_ranking.loses_money.map((a) => actionLabels[a]).join(', ')} would cost more than the
                      sale brings in.
                    </span>
                  </p>
                ) : (
                  <p className="mt-2 text-[15px] text-muted">Not enough local prices to say.</p>
                )}
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
