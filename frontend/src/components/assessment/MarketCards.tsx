import { ExternalLink, Globe, MapPin, Phone, Recycle, Store, Wrench, type LucideIcon } from 'lucide-react'
import { priceTypeIcons } from '../../content/icons'
import { formatMoney, priceTypeLabels, serviceCategoryLabels } from '../../content/labels'
import { toneClasses, type Tone } from '../../lib/tones'
import type { LocalService, PriceRecord, PriceType } from '../../types/api'
import { InfoTip } from '../ui/InfoTip'
import { StatusPill } from '../ui/StatusPill'

/** Colour by what the number means for the user: money in (green), a cost (amber), money off (red), reference (grey). */
const priceTone: Record<PriceType, Tone> = {
  buyback_offer: 'good',
  completed_sale: 'good',
  asking_price: 'neutral',
  repair_quote: 'warn',
  part_price: 'warn',
  repair_labor: 'warn',
  deduction: 'bad',
}
const ORDER: PriceType[] = ['buyback_offer', 'completed_sale', 'asking_price', 'deduction', 'repair_quote', 'part_price', 'repair_labor']
const matchLabel = { exact: 'Same model', close: 'Close match', indicative: 'Similar model only' } as const
const matchTone: Record<PriceRecord['match_level'], Tone> = { exact: 'good', close: 'neutral', indicative: 'warn' }
const glossaryFor: Partial<Record<PriceType, 'buyback_offer' | 'asking_price' | 'completed_sale' | 'deduction'>> = {
  buyback_offer: 'buyback_offer',
  asking_price: 'asking_price',
  completed_sale: 'completed_sale',
  deduction: 'deduction',
}

/** Prices grouped by type, the amount large, the source one tap away, the fine print folded. */
export function PriceCards({ records }: { records: PriceRecord[] }) {
  // Trade-in credit and recycling payouts are not what a shop pays in cash, so they get their own groups.
  const special = (r: PriceRecord) => r.price_type === 'buyback_offer' && r.offer_kind !== 'cash'
  const groups = [
    ...ORDER.map((t) => ({ type: t, label: priceTypeLabels[t], muted: false, items: records.filter((r) => r.price_type === t && !special(r)) })),
    {
      type: 'buyback_offer' as PriceType,
      label: 'Trade-in credit toward a new purchase (not cash, not used in the estimate)',
      muted: true,
      items: records.filter((r) => special(r) && r.offer_kind === 'trade_in_credit'),
    },
    {
      type: 'buyback_offer' as PriceType,
      label: 'Recycling payout (not a shop buyback price, not used in the estimate)',
      muted: true,
      items: records.filter((r) => special(r) && r.offer_kind === 'recycling_payout'),
    },
  ].filter((g) => g.items.length)
  return (
    <div className="space-y-5">
      {groups.map(({ type, label, muted, items }) => {
        const Icon = priceTypeIcons[type]
        const tone = toneClasses[muted ? 'neutral' : priceTone[type]]
        const term = glossaryFor[type]
        return (
          <div key={label}>
            <p className="mb-2 flex items-center gap-2 text-[15px] font-medium text-ink">
              <span className={`flex size-7 items-center justify-center rounded-full ${tone.pill}`}>
                <Icon aria-hidden className="size-4" />
              </span>
              {label}
              <span className="text-[13px] font-normal text-muted">· {items.length}</span>
              {term && !muted && <InfoTip term={term} label={label} />}
            </p>
            <ul className="grid gap-2 sm:grid-cols-2">
              {items.map((r, i) => (
                <li key={i} className={`rounded-lg border border-line border-l-4 bg-white p-4 ${tone.border}`}>
                  <p className="text-[19px] font-semibold text-ink tabular-nums">
                    {formatMoney({ min: r.amount_min, max: r.amount_max, currency: r.currency })}
                  </p>
                  <p className="mt-0.5 text-[14px] text-ink [overflow-wrap:anywhere]">{r.item}</p>
                  <p className="mt-2 flex flex-wrap gap-1.5">
                    <StatusPill tone={matchTone[r.match_level]}>{matchLabel[r.match_level]}</StatusPill>
                    {r.condition_grade !== 'unspecified' && <StatusPill tone="neutral">Grade {r.condition_grade}</StatusPill>}
                    {r.device_state === 'working' && <StatusPill tone="neutral">Working device</StatusPill>}
                    {r.device_state === 'damaged_or_faulty' && <StatusPill tone="neutral">Damaged device</StatusPill>}
                    {r.part_quality !== 'not_applicable' && r.part_quality !== 'unknown' && (
                      <StatusPill tone="neutral">{r.part_quality} part</StatusPill>
                    )}
                  </p>
                  <a
                    href={r.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-3 inline-flex max-w-full items-center gap-1 text-[14px] text-accent underline [overflow-wrap:anywhere]"
                  >
                    {r.simulated ? 'Simulated source' : r.source_title || 'Source'} <ExternalLink aria-hidden className="size-3 shrink-0" />
                  </a>
                  {(r.matching_conditions || r.limitations) && (
                    <details className="mt-1 text-[13px]">
                      <summary className="min-h-8 cursor-pointer py-1 text-muted">Fine print</summary>
                      <p className="text-muted [overflow-wrap:anywhere]">{[r.matching_conditions, r.limitations].filter(Boolean).join(' ')}</p>
                    </details>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )
      })}
    </div>
  )
}

const categoryStyle: Record<LocalService['category'], { icon: LucideIcon; tone: Tone }> = {
  buyback: { icon: Store, tone: 'good' },
  repair: { icon: Wrench, tone: 'warn' },
  recycling: { icon: Recycle, tone: 'neutral' },
}

/** Nearby shops as cards: what kind of shop, how far, and one-tap map, call or website. */
export function ShopCards({ services }: { services: LocalService[] }) {
  return (
    <ul className="grid gap-2 sm:grid-cols-2">
      {services.map((s, i) => {
        const { icon: Icon, tone } = categoryStyle[s.category]
        return (
          <li key={s.place_id ?? i} className={`flex flex-col rounded-lg border border-line border-l-4 bg-white p-4 ${toneClasses[tone].border}`}>
            <p className="flex flex-wrap items-center gap-2">
              <StatusPill tone={tone}>
                <Icon aria-hidden className="size-3" /> {serviceCategoryLabels[s.category]}
                {!s.evidence && ' · not confirmed'}
              </StatusPill>
              {s.distance_km != null && <span className="text-[13px] text-muted">{s.distance_km} km away</span>}
              {s.simulated && <span className="text-[12px] text-muted">simulated</span>}
            </p>
            <p className="mt-2 text-[16px] font-semibold text-ink">{s.name}</p>
            {s.address && (
              <p className="mt-0.5 flex gap-1.5 text-[14px] text-muted">
                <MapPin aria-hidden className="mt-0.5 size-3.5 shrink-0" />
                {s.address}
              </p>
            )}
            <div className="mt-auto flex flex-wrap gap-2 pt-3">
              {s.maps_url && (
                <a href={s.maps_url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-9 items-center gap-1.5 rounded-full border border-line px-3 text-[13px] text-ink hover:border-neutral-400">
                  <MapPin aria-hidden className="size-3.5" /> Map
                </a>
              )}
              {s.phone && (
                <a href={`tel:${s.phone.replace(/\s/g, '')}`} className="inline-flex min-h-9 items-center gap-1.5 rounded-full border border-line px-3 text-[13px] text-ink hover:border-neutral-400">
                  <Phone aria-hidden className="size-3.5" /> {s.phone}
                </a>
              )}
              {s.website && (
                <a href={s.website} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-9 items-center gap-1.5 rounded-full border border-line px-3 text-[13px] text-ink hover:border-neutral-400">
                  <Globe aria-hidden className="size-3.5" /> Website
                </a>
              )}
            </div>
          </li>
        )
      })}
    </ul>
  )
}
