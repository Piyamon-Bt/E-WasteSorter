// Response and request shapes of the local backend (backend/app/schemas).
// Keep in sync with the Pydantic models.

export type DeviceType = 'laptop' | 'mobile'
export type ResultSource = 'simulated' | 'live'

export interface ProviderIssue {
  step: string
  code: 'timeout' | 'quota' | 'auth' | 'invalid_response' | 'budget_limit' | 'not_configured' | 'provider_error'
  message: string
}

export interface Money {
  min: number
  max: number
  currency: string
}

// ---- Health ----

export interface Health {
  status: string
  mode: 'mock' | 'live'
  /** Public demo deployment: always mock, keys ignored. */
  demo?: boolean
  openai: { key_configured: boolean; model: string; connection_verified: boolean }
  google_places: { key_configured: boolean; connection_verified: boolean }
  mock_scenarios: Record<string, string>
  limits: { max_upload_mb: number; max_images_per_request: number; min_image_side_px: number }
  notes: string[]
}

// ---- Physical assessment ----

export type ObservationKind = 'cosmetic_wear' | 'physical_damage' | 'suspected_safety_risk' | 'unassessable'
export type UserResponse = 'agree' | 'disagree' | 'unsure'

export interface Observation {
  id: string
  kind: ObservationKind
  part: string
  description: string
  views: string[]
  visible_evidence: string
  uncertainty: 'low' | 'medium' | 'high'
  uncertainty_reason: string
  risk_type: string | null
  /** Shared 0–4 scale (GET /api/standards). null when the photos do not allow a rating. */
  part_category: string
  severity: number | null
  severity_reason: string
}

export interface IdentityCandidate {
  brand: string | null
  model: string | null
  evidence: string
}

export interface IdentitySuggestion {
  evidence_strength: 'none' | 'weak' | 'moderate' | 'strong'
  candidates: IdentityCandidate[]
  visible_specs: string[]
  notes: string
}

export interface PhysicalAssessment {
  source: ResultSource
  model: string | null
  device_type: DeviceType
  observations: Observation[]
  unassessable_areas: string[]
  identity: IdentitySuggestion
  summary: string
  view_check: 'slot_assignment_only'
}

export interface PhotoQuality {
  verdict: 'pass' | 'warn' | 'retake'
  reasons: string[]
  tips?: string[]
  sharpness: number | null
  blur_type: 'none' | 'defocus' | 'motion' | null
  device_found: boolean | null
  fill_ratio: number | null
  cut_off: boolean | null
  covered_ratio: number | null
  checked_with: string[]
}

export interface PhotoCheck {
  quality: PhotoQuality | null
  issues: ImageQualityIssue[]
}

export interface ImageQualityIssue {
  view: string
  filename: string
  problem: string
  blocking: boolean
}

export interface FollowUpResult {
  observation_id: string
  outcome: 'upheld' | 'revised' | 'not_supported' | 'unresolved'
  revised_observation: Observation | null
  explanation: string
  extra_images: number
  source: ResultSource
  model: string | null
}

export interface ObservationReview {
  observation_id: string
  response: UserResponse | null
  note: string
  /** Level the user chose on the shared 0–4 scale when they disagree with the AI's level. */
  user_severity?: number | null
  /** Every follow-up result for this observation, oldest first. */
  follow_ups: FollowUpResult[]
}

// ---- Functional checks ----

export type CheckAnswer = 'pass' | 'fail' | 'unsure' | 'unable'
export type CheckStatus = CheckAnswer | 'not_answered' | 'unavailable_power_failed' | 'blocked_by_safety'

export interface RiskStatus {
  observation_id: string
  part: string
  status: 'confirmed_by_user' | 'unresolved' | 'identified_in_follow_up' | 'cleared_after_follow_up'
  explanation: string
}

export interface SafetyState {
  blocked: boolean
  risks: RiskStatus[]
  guidance: string[]
}

export interface MeasureBand {
  at_least: number | null
  at_most: number | null
  level: number
}

/** A number the user reads from the device (battery health…). It sets the check's level. */
export interface Measure {
  id: string
  label: string
  unit: string
  higher_is_better: boolean
  how_to: Record<string, string[]>
  bands: MeasureBand[]
  min_value: number
  max_value: number
  integer: boolean
}

export interface CheckDefinition {
  id: string
  label: string
  instructions: string
  depends_on_power: boolean
  anchors: string[]
  measures: Measure[]
}

export interface FunctionalPlan {
  device_type: DeviceType
  safety: SafetyState
  checks: CheckDefinition[]
  guidance: string[]
}

/** Charging check only: whether the test used a charger and cable known to work. */
export type AccessoryCheck = 'known_working' | 'unverified'

export type LevelSource = 'user' | 'measurement' | 'follow_up'

export interface CheckResponse {
  check_id: string
  answer: CheckAnswer | null
  note: string
  accessory_check?: AccessoryCheck | null
  level?: number | null
  level_source?: LevelSource | null
  measurements?: Record<string, number>
  details?: string[]
}

export interface CheckOutcome {
  check_id: string
  label: string
  status: CheckStatus
  note: string
  accessory_check: AccessoryCheck | null
  level: number | null
  level_source: LevelSource | null
  level_note: string
  measurements: Record<string, number>
  details: string[]
}

export interface FunctionalEvaluation {
  outcomes: CheckOutcome[]
  clarifications: string[]
  conditional_findings: string[]
  complete: boolean
  blocked_by_safety: boolean
  disclaimer: string
}

// ---- Chat with the AI about one check ----

export interface ChatMessage {
  role: 'assistant' | 'user'
  text: string
}

export interface CheckSummary {
  suggested_level: number | null
  details: string[]
  likely_causes: string[]
  explanation: string
  confidence: 'low' | 'medium' | 'high'
}

export interface CheckChatResult {
  reply: string
  quick_replies: string[]
  done: boolean
  summary: CheckSummary | null
  turn: number
  /** Scripted questions + a local text model: no AI provider, no cost. */
  source: 'local'
  model: string | null
}

// ---- Shared standards and grade ----

export interface PartScale {
  id: string
  label: string
  core: boolean
  anchors: string[]
}

export interface Standards {
  level_names: string[]
  parts: PartScale[]
  checks: { check_id: string; core: boolean; anchors: string[]; measures: string[] }[]
  measures: Measure[]
  grades: Record<string, string>
}

export type Grade = 'A' | 'B' | 'C' | 'D'

export interface GradeResult {
  grade: Grade
  meaning: string
  reasons: string[]
  provisional: boolean
  provisional_reasons: string[]
}

export interface PriceIssue {
  id: string
  label: string
  level: number
  detail: string
}

export interface GradeResponse {
  grade: GradeResult
  issues: PriceIssue[]
}

// ---- Identity, prices, services ----

export interface ConfirmedIdentity {
  status: 'confirmed' | 'candidate_selected' | 'unknown'
  brand: string | null
  model: string | null
  variant: string | null
  storage: string | null
  ram: string | null
  evidence_verified: boolean
}

export type PriceType =
  | 'asking_price'
  | 'completed_sale'
  | 'buyback_offer'
  | 'part_price'
  | 'repair_labor'
  | 'repair_quote'
  | 'deduction'

export interface PriceRecord {
  price_type: PriceType
  item: string
  amount_min: number
  amount_max: number
  currency: string
  market: string
  device_state: string
  part_quality: string
  scenario_id: string | null
  source_url: string
  source_title: string
  retrieved_at: string
  match_level: 'exact' | 'close' | 'indicative'
  matching_conditions: string
  limitations: string
  simulated: boolean
  condition_grade: Grade | 'unspecified'
  applies_to: string | null
  /** What a buyback offer really pays. Only cash offers count as the shop buyback baseline. */
  offer_kind: 'cash' | 'trade_in_credit' | 'recycling_payout'
}

/** One repair intervention; `needs` lists every finding it might address (priced once). */
export interface RepairScenario {
  id: string
  needs: string[]
  title: string
  description: string
}

export interface PriceResearch {
  source: ResultSource
  model: string | null
  country: string
  identity_label: string
  status: 'complete' | 'partial' | 'insufficient_data' | 'skipped_unknown_identity' | 'failed'
  retrieved_at: string
  records: PriceRecord[]
  channels: { price_type: PriceType; status: 'found' | 'insufficient_data' | 'not_searched'; note: string }[]
  repair_scenarios: RepairScenario[]
  issues: ProviderIssue[]
  dropped_records: number
  notes: string[]
}

export interface LocalService {
  name: string
  category: 'repair' | 'buyback' | 'recycling'
  address: string | null
  phone: string | null
  website: string | null
  maps_url: string | null
  place_id: string | null
  business_status: string | null
  distance_km: number | null
  distance_kind: 'straight_line' | null
  relevance: string
  simulated: boolean
  /** What supports the category; null = only a search match. */
  evidence: string | null
}

export interface ServicesResult {
  source: ResultSource
  country: string
  area_label: string
  retrieved_at: string
  services: LocalService[]
  issues: ProviderIssue[]
  attribution: string
  notes: string[]
}

export interface LocationChoice {
  country: string
  area: string | null
  used_device_location: boolean
}

// ---- Recommendations ----

export type Action = 'reuse' | 'resell_as_is' | 'repair_then_reuse' | 'repair_then_resell' | 'recycle'

/** One sale channel for one device condition. Channels are never pooled. */
export interface SaleChannelEstimate {
  price_type: PriceType
  device_state: string
  range: Money
  records: number
  used_for_calculation: boolean
  note: string
}

export interface ActionOption {
  action: Action
  title: string
  summary: string
  prerequisites: string[]
  tradeoffs: string[]
  uncertainty: string[]
  sale_channels: SaleChannelEstimate[]
  sale_basis: PriceType | null
  gross_sale: Money | null
  repair_cost: Money | null
  repair_cost_complete: boolean
  repair_cost_parts: RepairCostPart[]
  /** Sale options: where the sale price comes from, and the pages behind it. */
  price_basis: string
  price_sources: { title: string; url: string }[]
  net_proceeds: Money | null
  avoided_cost: Money | null
  financial_status: 'complete' | 'conditional' | 'insufficient'
  financial_note: string
}

export interface RepairCostPart {
  title: string
  cost: Money | null
  basis: string
  sources: { title: string; url: string }[]
  possible_for: string[]
  alternative: boolean
  evidence: string
}

export interface Ranking {
  basis: 'financial_value' | 'resource_use'
  order: Action[]
  conditional: Action[]
  unranked: Action[]
  loses_money: Action[]
  explanation: string[]
  complete: boolean
}

/** One of the four things a user can do with the device, in recommendation order. */
export interface RankedOption {
  action: Action
  status: 'ranked' | 'unsuitable' | 'not_evaluated'
  rank: number | null
  reason: string
  amount_label: string
  /** Always positive; amount_kind says whether it is money in or out. */
  amount: Money | null
  amount_kind: 'gain' | 'cost' | 'loss' | 'mixed' | 'none'
  amount_note: string
  /** Thin evidence: the amount is already rounded and is shown with "about". */
  amount_rough: boolean
  best_for_money: boolean
  keeps_in_use: boolean
  next_step: string
}

/** One combination of repairs the calculation evaluated: one possible cause per finding. */
export interface RepairScenarioTotal {
  condition: string
  work: string[]
  subtotal: Money | null
  unpriced: string[]
  partial: string[]
}

export interface RepairBreakdown {
  total: Money | null
  complete: boolean
  scenarios: RepairScenarioTotal[]
  parts: RepairCostPart[]
  caveat: string
}

export interface RecyclingAdvice {
  recommended: boolean
  reason: string
  action: string
}

export interface RecommendationResult {
  ranked: RankedOption[]
  repair_breakdown: RepairBreakdown | null
  recycling: RecyclingAdvice | null
  headline_note: string
  options: ActionOption[]
  financial_ranking: Ranking
  resource_ranking: Ranking
  safety_constrained: boolean
  conditional_findings: string[]
  rankings_differ: string | null
  disclaimers: string[]
  disposal_guidance: string[]
  grade: GradeResult | null
  repair_advice: RepairAdvice[]
  buyback: BuybackEstimate | null
}

export interface BuybackLine {
  label: string
  detail: string
  /** "shop" = a deduction a source page publishes; "rule" = the app's own estimate. */
  basis: 'shop' | 'rule'
  percent: number | null
  value_after: Money
}

export interface BuybackEstimate {
  status: 'estimated' | 'not_bought' | 'no_base'
  base: Money | null
  base_source: string
  lines: BuybackLine[]
  final: Money | null
  gate_reason: string | null
  notes: string[]
}

export type PartName = 'display' | 'battery' | 'camera' | 'logic_board'
export type ThreeURow = 'battery' | 'front_camera' | 'rear_camera' | 'biometric' | 'mainboard' | 'storage' | 'colour'

/** Optional details the user reads from the device. Sent with the snapshot; all user-reported. */
export interface DeviceExtras {
  model_number?: string | null
  parts_history?: 'not_shown' | 'all_genuine' | 'has_issue' | null
  parts?: Partial<Record<PartName, 'unknown' | 'used'>>
  true_tone?: 'works' | 'missing' | 'not_available' | null
  three_u?: Partial<Record<ThreeURow, 'normal' | 'not_normal' | 'na'>>
  three_u_sales_model?: 'retail' | 'refurbished' | 'replaced' | 'demo' | null
  os_supported?: 'yes' | 'no' | 'unknown' | null
  upgradeable?: 'yes' | 'no' | 'unknown' | null
  launch_price?: number | null
  release_year?: number | null
}

export type AdviceKind =
  | 'inspect_first'
  | 'unlock_first'
  | 'repair'
  | 'worth_for_resale'
  | 'depends_on_option'
  | 'not_worth_for_resale'
  | 'optional'
  | 'not_needed'
  | 'get_quote'

export interface RepairAdvice {
  issue_id: string
  target: string
  kind: 'safety' | 'function' | 'physical'
  level: number | null
  level_text: string
  priority: 1 | 2 | 3
  advice: AdviceKind
  reason: string
  repair_cost: Money | null
  repair_options: string[]
  grade_now: Grade | null
  grade_after: Grade | null
  value_now: Money | null
  value_after: Money | null
  value_gain: Money | null
}

export interface AssessmentSnapshot {
  device_type: DeviceType
  physical: PhysicalAssessment
  reviews: ObservationReview[]
  functional: FunctionalEvaluation | null
  identity: ConfirmedIdentity
  location: LocationChoice | null
  prices: PriceResearch | null
  services: ServicesResult | null
  extras?: DeviceExtras | null
}
