// One thin icon per concept, used the same way everywhere so it is recognised at a glance.
import {
  Banknote,
  CircleMinus,
  Cog,
  Cpu,
  HandCoins,
  Receipt,
  Recycle,
  Repeat2,
  ShieldAlert,
  Sparkles,
  Store,
  Tag,
  Wrench,
  type LucideIcon,
} from 'lucide-react'
import type { Action, PriceType } from '../types/api'

export const actionIcons: Record<Action, LucideIcon> = {
  reuse: Repeat2,
  resell_as_is: Banknote,
  repair_then_reuse: Wrench,
  repair_then_resell: HandCoins,
  recycle: Recycle,
}

export const priceTypeIcons: Record<PriceType, LucideIcon> = {
  asking_price: Tag,
  completed_sale: Receipt,
  buyback_offer: Store,
  part_price: Cpu,
  repair_labor: Wrench,
  repair_quote: Wrench,
  deduction: CircleMinus,
}

/** Repair advice priority: 1 safety, 2 function, 3 appearance. */
export const priorityIcons: Record<1 | 2 | 3, LucideIcon> = { 1: ShieldAlert, 2: Cog, 3: Sparkles }
