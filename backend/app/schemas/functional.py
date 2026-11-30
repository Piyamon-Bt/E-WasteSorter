from typing import Literal

from pydantic import BaseModel, Field

from .common import DeviceType, ResultSource
from .physical import Observation, ObservationReview, Uncertainty
from .standards import Level, Measure, level_field

CheckAnswer = Literal["pass", "fail", "unsure", "unable"]
CheckStatus = Literal[
    "pass",
    "fail",
    "unsure",
    "unable",
    "not_answered",
    "unavailable_power_failed",
    "blocked_by_safety",
]


class RiskStatus(BaseModel):
    observation_id: str
    part: str
    status: Literal["confirmed_by_user", "unresolved", "identified_in_follow_up", "cleared_after_follow_up"]
    explanation: str


class SafetyState(BaseModel):
    blocked: bool
    risks: list[RiskStatus]
    guidance: list[str]


class CheckDefinition(BaseModel):
    id: str
    label: str
    instructions: str
    depends_on_power: bool
    # Shared 0–4 anchors for this check and the standard numbers the user can read from the device.
    anchors: list[str] = []
    measures: list[Measure] = []


class FunctionalPlan(BaseModel):
    device_type: DeviceType
    safety: SafetyState
    checks: list[CheckDefinition]
    guidance: list[str]


class PlanRequest(BaseModel):
    device_type: DeviceType
    observations: list[Observation]
    reviews: list[ObservationReview]


# For the charging check only: which charger was used. "known_working" means the user tested with
# a charger and cable they know work, which rules out the accessory as the cause (a no-cost check).
AccessoryCheck = Literal["known_working", "unverified"]
# Where a check's level came from: the user's own rating, a standard measurement (battery health…),
# or a level the user accepted after the AI's follow-up questions.
LevelSource = Literal["user", "measurement", "follow_up"]


class CheckResponse(BaseModel):
    check_id: str
    answer: CheckAnswer | None = None
    note: str = Field(default="", max_length=500)
    accessory_check: AccessoryCheck | None = None
    level: int | None = level_field()
    level_source: LevelSource | None = None
    measurements: dict[str, float] = {}


class EvaluateRequest(BaseModel):
    device_type: DeviceType
    observations: list[Observation]
    reviews: list[ObservationReview]
    responses: list[CheckResponse]


class CheckOutcome(BaseModel):
    check_id: str
    label: str
    status: CheckStatus
    note: str
    accessory_check: AccessoryCheck | None = None
    level: int | None = level_field()
    level_source: LevelSource | None = None
    level_note: str = ""
    measurements: dict[str, float] = {}


class FunctionalEvaluation(BaseModel):
    outcomes: list[CheckOutcome]
    clarifications: list[str]
    conditional_findings: list[str]
    complete: bool
    blocked_by_safety: bool
    disclaimer: str = "Function results are user-reported, not remotely verified hardware measurements."


# ---- AI follow-up questions for checks answered Fail / Unsure / Unable ----

MAX_FOLLOW_UP_ROUNDS = 2


class FollowUpQuestion(BaseModel):
    id: str
    check_id: str
    question: str
    options: list[str]
    allow_other: bool = True


class FollowUpAnswer(BaseModel):
    question_id: str = Field(max_length=60)
    check_id: str = Field(max_length=60)
    question: str = Field(max_length=300)
    answer: str = Field(max_length=200)


class CheckConclusion(BaseModel):
    check_id: str
    suggested_level: Level | None
    likely_causes: list[str]
    explanation: str
    confidence: Uncertainty


class CheckFollowUpRequest(BaseModel):
    device_type: DeviceType
    identity_label: str | None = None
    observations: list[Observation] = []
    reviews: list[ObservationReview] = []
    responses: list[CheckResponse]
    # Earlier rounds of questions and the user's answers, oldest first.
    rounds: list[list[FollowUpAnswer]] = []


class CheckFollowUpResult(BaseModel):
    round: int
    questions: list[FollowUpQuestion]
    conclusions: list[CheckConclusion]
    done: bool
    source: ResultSource
    model: str | None
