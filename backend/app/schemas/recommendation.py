from typing import Literal

from pydantic import BaseModel, Field

from .common import DeviceType, Money
from .functional import FunctionalEvaluation
from .market import ConfirmedIdentity, PriceIssue, PriceResearch, PriceType, ServicesResult
from .physical import ObservationReview, PhysicalAssessment
from .standards import Grade, GradeResult

Action = Literal["reuse", "resell_as_is", "repair_then_reuse", "repair_then_resell", "recycle"]


class LocationChoice(BaseModel):
    country: str = Field(pattern=r"^[A-Za-z]{2}$")
    area: str | None = Field(default=None, max_length=100)
    used_device_location: bool = False


PartName = Literal["display", "battery", "camera", "logic_board"]
ThreeURow = Literal["battery", "front_camera", "rear_camera", "biometric", "mainboard", "storage", "colour"]


class DeviceExtras(BaseModel):
    """Optional details the user reads from the device. All user-reported, none verified."""

    # iPhone part number from Settings > General > About, e.g. "MTP03TH/A". The letters before "/A" give the sales region.
    model_number: str | None = Field(default=None, max_length=20)
    # Apple's Parts and Service History page (iOS 15.2+).
    parts_history: Literal["not_shown", "all_genuine", "has_issue"] | None = None
    parts: dict[PartName, Literal["unknown", "used"]] = {}
    true_tone: Literal["works", "missing", "not_available"] | None = None
    # 3uTools verification report (optional, iPhone/iPad only): what each row shows.
    three_u: dict[ThreeURow, Literal["normal", "not_normal", "na"]] = {}
    three_u_sales_model: Literal["retail", "refurbished", "replaced", "demo"] | None = None
    # Whether the device still gets OS updates. None = let the app look it up from the model.
    os_supported: Literal["yes", "no", "unknown"] | None = None
    # Laptops: information only, never changes the price.
    upgradeable: Literal["yes", "no", "unknown"] | None = None
    # Only used when no market price is found.
    launch_price: float | None = Field(default=None, gt=0)
    release_year: int | None = Field(default=None, ge=2005, le=2100)


class AssessmentSnapshot(BaseModel):
    """Everything the browser holds for one assessment. Never stored by the backend."""

    device_type: DeviceType
    physical: PhysicalAssessment
    reviews: list[ObservationReview] = []
    functional: FunctionalEvaluation | None = None
    identity: ConfirmedIdentity
    location: LocationChoice | None = None
    prices: PriceResearch | None = None
    services: ServicesResult | None = None
    extras: DeviceExtras | None = None


class SaleChannelEstimate(BaseModel):
    """Price range from one sale channel for one device condition. Channels are never pooled."""

    price_type: PriceType
    device_state: str
    range: Money
    records: int
    used_for_calculation: bool
    note: str = ""


class SourceLink(BaseModel):
    title: str
    url: str


class RepairCostPart(BaseModel):
    """One repair inside the repair cost, and the pages its price came from."""

    title: str
    cost: Money | None  # None = no price was found for this repair
    basis: str  # how it was priced, in plain words
    sources: list[SourceLink] = []
    # The findings this repair might address, and whether it is only one of several possible causes.
    possible_for: list[str] = []
    alternative: bool = False
    # Which price records were used: same model, a close match, or only a similar-model reference (not used).
    evidence: str = ""


class RepairScenarioTotal(BaseModel):
    """One combination of repairs the calculation evaluated: one possible cause per finding."""

    condition: str  # when this combination applies, e.g. "If the sound fault is the speaker itself"
    work: list[str]
    subtotal: Money | None  # None when something in it has no price
    unpriced: list[str] = []
    partial: list[str] = []  # priced without labour


class RepairBreakdown(BaseModel):
    """How the repair estimate was built. The cards, the breakdown and the report all read this."""

    total: Money | None  # range over the fully priced scenarios only
    complete: bool
    scenarios: list[RepairScenarioTotal] = []
    parts: list[RepairCostPart] = []
    caveat: str = ""  # what the total leaves out, in plain words


class RecyclingAdvice(BaseModel):
    recommended: bool
    reason: str
    action: str


class ActionOption(BaseModel):
    action: Action
    title: str
    summary: str
    prerequisites: list[str]
    tradeoffs: list[str]
    uncertainty: list[str]
    sale_channels: list[SaleChannelEstimate] = []
    sale_basis: PriceType | None = None
    gross_sale: Money | None
    repair_cost: Money | None
    repair_cost_complete: bool = True
    repair_cost_parts: list[RepairCostPart] = []
    # Sale options: in plain words where the sale price comes from, and the pages behind it.
    price_basis: str = ""
    price_sources: list[SourceLink] = []
    net_proceeds: Money | None
    avoided_cost: Money | None
    # complete: every input is evidenced on a sale or buyback basis with a complete repair cost.
    # conditional: numbers exist but rest on asking prices, partial costs or unpriced causes.
    # insufficient: no usable numbers.
    financial_status: Literal["complete", "conditional", "insufficient"] = "insufficient"
    financial_note: str


class Ranking(BaseModel):
    basis: Literal["financial_value", "resource_use"]
    order: list[Action]
    # Options with numbers that rest on incomplete evidence; ordered by midpoint but not definitive.
    conditional: list[Action] = []
    unranked: list[Action]
    # Cash options whose whole range is zero or below (the repair costs more than the sale): never a "best" option.
    loses_money: list[Action] = []
    explanation: list[str]
    complete: bool


AdviceKind = Literal[
    "inspect_first", "unlock_first", "repair", "worth_for_resale", "depends_on_option", "not_worth_for_resale", "optional", "not_needed", "get_quote"
]


class RepairAdvice(BaseModel):
    """Advice for one rated issue: whether to repair, in what order, the options and what it changes."""

    issue_id: str
    target: str
    kind: Literal["safety", "function", "physical"]
    level: int | None
    level_text: str
    priority: Literal[1, 2, 3]  # 1 safety, 2 function, 3 appearance
    advice: AdviceKind
    reason: str
    repair_cost: Money | None
    repair_options: list[str]
    grade_now: Grade | None
    grade_after: Grade | None
    value_now: Money | None
    value_after: Money | None
    value_gain: Money | None


class BuybackLine(BaseModel):
    """One step of the buyback calculation, shown to the user."""

    label: str
    detail: str
    # "shop" = a deduction a source page publishes; "rule" = this app's assumption from pricing_rules.json.
    basis: Literal["shop", "rule"]
    percent: float | None
    value_after: Money


class BuybackEstimate(BaseModel):
    """What a shop would probably pay: a base price minus deductions for this device's condition."""

    status: Literal["estimated", "not_bought", "no_base"]
    base: Money | None = None
    base_source: str = ""
    # The pages the base price was averaged from (empty when it comes from the launch price).
    base_sources: list[SourceLink] = []
    lines: list[BuybackLine] = []
    final: Money | None = None
    gate_reason: str | None = None
    notes: list[str] = []


class RankedOption(BaseModel):
    """One of the four things a user can do with the device, in recommendation order."""

    action: Action
    # ranked = usable and priced enough to order; unsuitable = not a sensible choice for this device;
    # not_evaluated = could be sensible, but the evidence to judge it is missing. Only "ranked" has a rank.
    status: Literal["ranked", "unsuitable", "not_evaluated"]
    rank: int | None = None
    reason: str
    # The one number shown on the card, already labelled for its source ("Estimated shop buyback", "Estimated loss"…).
    amount_label: str = ""
    amount: Money | None = None  # always positive; amount_kind says whether it is money in or out
    amount_kind: Literal["gain", "cost", "loss", "mixed", "none"] = "none"
    amount_note: str = ""
    # True when the evidence is thin, so the card shows a rounded "about" figure; details keep the exact values.
    amount_rough: bool = False
    best_for_money: bool = False
    keeps_in_use: bool = False
    next_step: str = ""


class RecommendationResult(BaseModel):
    repair_breakdown: RepairBreakdown | None = None
    recycling: RecyclingAdvice | None = None
    ranked: list[RankedOption] = []
    # A short headline for when no option can be ranked (e.g. inspect a safety risk first).
    headline_note: str = ""
    options: list[ActionOption]
    financial_ranking: Ranking
    resource_ranking: Ranking
    safety_constrained: bool
    conditional_findings: list[str]
    rankings_differ: str | None
    disclaimers: list[str]
    # General guidance, shown separately from the ranked options.
    disposal_guidance: list[str] = []
    grade: GradeResult | None = None
    repair_advice: list[RepairAdvice] = []
    buyback: BuybackEstimate | None = None


class GradeRequest(BaseModel):
    device_type: DeviceType
    physical: PhysicalAssessment
    reviews: list[ObservationReview] = []
    functional: FunctionalEvaluation | None = None


class GradeResponse(BaseModel):
    grade: GradeResult
    issues: list[PriceIssue]


class ReportRequest(BaseModel):
    snapshot: AssessmentSnapshot
    recommendation: RecommendationResult | None = None
