from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from .common import DeviceType, ProviderIssue, ResultSource
from .standards import Grade

PriceType = Literal[
    "asking_price",  # active listing
    "completed_sale",  # only with evidence that the sale completed
    "buyback_offer",  # published shop/trade-in offer
    "part_price",  # part only, no labor
    "repair_labor",  # labor only
    "repair_quote",  # combined part + labor
    "deduction",  # a shop's published price reduction for one defect (applies_to names the issue)
]
DeviceState = Literal["working", "damaged_or_faulty", "any", "not_applicable"]
PartQuality = Literal["genuine", "aftermarket", "unknown", "not_applicable"]
ServiceCategory = Literal["repair", "buyback", "recycling"]


class ConfirmedIdentity(BaseModel):
    """Identity as confirmed by the user. Separate from what the photos prove."""

    status: Literal["confirmed", "candidate_selected", "unknown"]
    brand: str | None = Field(default=None, max_length=80)
    model: str | None = Field(default=None, max_length=80)
    variant: str | None = Field(default=None, max_length=80)
    storage: str | None = Field(default=None, max_length=80)
    ram: str | None = Field(default=None, max_length=80)
    evidence_verified: bool = False

    def label(self) -> str:
        if self.status == "unknown":
            return "Unknown model"
        parts = [self.brand, self.model, self.variant, self.storage, self.ram]
        return " ".join(p for p in parts if p) or "Unknown model"


class RepairScenario(BaseModel):
    """One possible repair intervention, never a confirmed diagnosis.

    `needs` lists every finding this intervention might address. One intervention
    that appears under several needs is priced once. Different scenarios listed
    under the same need are alternative causes.
    """

    id: str
    needs: list[str]
    title: str
    description: str


class PriceRecord(BaseModel):
    price_type: PriceType
    item: str
    amount_min: float
    amount_max: float
    currency: str
    market: str = Field(description="ISO 3166-1 alpha-2 country code")
    device_state: DeviceState
    part_quality: PartQuality
    scenario_id: str | None
    source_url: str
    source_title: str
    retrieved_at: datetime
    match_level: Literal["exact", "close", "indicative"]
    matching_conditions: str
    limitations: str
    simulated: bool
    # The condition grade the source page itself states (A best … D worst), never the user's device grade.
    condition_grade: Grade | Literal["unspecified"] = "unspecified"
    # For deductions: the issue id from the research brief this reduction applies to.
    applies_to: str | None = None
    # What a buyback offer really pays: cash, credit toward a new purchase, or a recycling payout.
    # Only "cash" offers are used as the shop buyback baseline (set by services/price_research.py).
    offer_kind: Literal["cash", "trade_in_credit", "recycling_payout"] = "cash"


class ChannelStatus(BaseModel):
    price_type: PriceType
    status: Literal["found", "insufficient_data", "not_searched"]
    note: str


class PriceIssue(BaseModel):
    """One rated issue, e.g. id "obs-1", label "Screen", level 3, detail = the matched anchor."""

    id: str
    label: str
    level: int
    detail: str


class PartFinding(BaseModel):
    """One photo finding as the repair scenarios need it: the part, what was seen, and its kind."""

    part: str = Field(max_length=200)
    description: str = Field(default="", max_length=1000)
    kind: Literal["physical_damage", "cosmetic_wear"] = "physical_damage"


class PriceRequest(BaseModel):
    device_type: DeviceType
    identity: ConfirmedIdentity
    country: str = Field(pattern=r"^[A-Za-z]{2}$", description="ISO 3166-1 alpha-2 country code")
    area: str | None = Field(default=None, max_length=100)
    condition_summary: list[str] = []
    damaged_parts: list[str] = []
    # Damage and wear findings with their descriptions. When given, they replace damaged_parts,
    # so a small part that came off (rubber feet, a screw, a keycap) is priced as a part to buy.
    findings: list[PartFinding] = Field(default=[], max_length=60)
    failed_checks: list[str] = []
    # True when charging failed with a charger the user knows works (accessory ruled out).
    accessory_ruled_out: bool = False
    # Device grade and the rated issues behind it, so prices can be searched for this condition.
    grade: Grade | None = None
    issues: list[PriceIssue] = []
    measurements: dict[str, float] = {}


class PriceResearch(BaseModel):
    source: ResultSource
    model: str | None
    country: str
    identity_label: str
    status: Literal["complete", "partial", "insufficient_data", "skipped_unknown_identity", "failed"]
    retrieved_at: datetime
    records: list[PriceRecord]
    channels: list[ChannelStatus]
    repair_scenarios: list[RepairScenario]
    issues: list[ProviderIssue]
    dropped_records: int = 0
    notes: list[str] = []


class ServicesRequest(BaseModel):
    device_type: DeviceType
    country: str = Field(pattern=r"^[A-Za-z]{2}$", description="ISO 3166-1 alpha-2 country code")
    area: str | None = Field(default=None, max_length=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    needs: list[ServiceCategory] = ["repair", "buyback", "recycling"]


class LocalService(BaseModel):
    name: str
    category: ServiceCategory
    address: str | None
    phone: str | None
    website: str | None
    maps_url: str | None
    place_id: str | None
    business_status: str | None
    distance_km: float | None
    distance_kind: Literal["straight_line"] | None
    relevance: str
    simulated: bool
    # What supports the category (e.g. the business name says it buys used phones). None = only a search match.
    evidence: str | None = None


class ServicesResult(BaseModel):
    source: ResultSource
    country: str
    area_label: str
    retrieved_at: datetime
    services: list[LocalService]
    issues: list[ProviderIssue]
    attribution: str
    notes: list[str] = []
