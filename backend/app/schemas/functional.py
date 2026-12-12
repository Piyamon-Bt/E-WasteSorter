from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .common import DeviceType
from .physical import Observation, ObservationReview, Uncertainty
from .standards import Level, Measure, level_field

ChatText = Annotated[str, Field(max_length=500)]
DetailText = Annotated[str, Field(max_length=200)]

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
    # Details the user gave in the chat with the AI (accepted summary).
    details: list[DetailText] = Field(default=[], max_length=10)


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
    details: list[str] = []


class FunctionalEvaluation(BaseModel):
    outcomes: list[CheckOutcome]
    clarifications: list[str]
    conditional_findings: list[str]
    complete: bool
    blocked_by_safety: bool
    disclaimer: str = "Function results are user-reported, not remotely verified hardware measurements."


# ---- Chat with the AI about one check, to capture details beyond Pass / Fail ----

MAX_CHAT_TURNS = 4  # scripted questions per check plus the summary
MAX_CHAT_MESSAGES = 18  # room for the chat to explain a check or ask again when an answer is unclear


class ChatMessage(BaseModel):
    role: Literal["assistant", "user"]
    text: ChatText


class CheckSummary(BaseModel):
    """What the chat established. Applied only when the user accepts it."""

    suggested_level: Level | None
    details: list[DetailText]  # short facts the user gave, e.g. "Speaker crackles above half volume"
    likely_causes: list[str]  # possibilities, never a diagnosis
    explanation: str
    confidence: Uncertainty


class CheckChatRequest(BaseModel):
    device_type: DeviceType
    check_id: str = Field(max_length=60)
    answer: CheckAnswer | None = None
    measurements: dict[str, float] = {}
    messages: list[ChatMessage] = Field(default=[], max_length=MAX_CHAT_MESSAGES)
    finish: bool = False  # the user asked to wrap up now
    observations: list[Observation] = []
    reviews: list[ObservationReview] = []


class CheckChatResult(BaseModel):
    reply: str
    quick_replies: list[str]
    done: bool
    summary: CheckSummary | None
    turn: int
    source: Literal["local"]  # scripted questions + local text model; no AI provider
    model: str | None
