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


class SaleChannelEstimate(BaseModel):
    """Price range from one sale channel for one device condition. Channels are never pooled."""

    price_type: PriceType
    device_state: str
    range: Money
    records: int
    used_for_calculation: bool
    note: str = ""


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


class RecommendationResult(BaseModel):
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
