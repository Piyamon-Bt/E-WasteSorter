"""Repair scenarios, action options and the two rankings.

Transparent rules and arithmetic only. AI output is never used as a numeric
input here; numbers come from price records with provenance.

Financial rules (see docs/ARCHITECTURE.md):
- One repair intervention that may address several findings is priced once.
- Repair cost is "complete" only when every plausible combination of causes is
  priced with a combined quote or part + labor. Otherwise it is conditional.
- Sale channels (completed sales, buyback offers, asking prices) are never pooled.
  Sale options are compared on one common channel, chosen in that order.
  Asking prices are not proceeds, so an asking-price basis is conditional.
- An option is "complete" only when the evidence behind it is sufficient: functional checks
  complete without contradictions, no disputed damage, and (for repairs) confirmed causes.
  Otherwise it stays conditional and its assumptions are listed.
- A replacement charger/cable is priced only from accessory evidence, never assumed free.
- Recycle is not offered as a ranked option: this MVP cannot establish end-of-life evidence.
  "Repair may not be worthwhile" is reported as an economic finding; disposal guidance is separate.
"""

import itertools
import re
from dataclasses import dataclass, field

from ..schemas.common import Money
from ..schemas.market import PartFinding, PriceRecord, RepairScenario
from ..schemas.market import PriceIssue
from ..schemas.recommendation import (
    RankedOption,
    RecyclingAdvice,
    RepairBreakdown,
    RepairScenarioTotal,
    ActionOption,
    RepairCostPart,
    SourceLink,
    AssessmentSnapshot,
    GradeRequest,
    GradeResponse,
    Ranking,
    RecommendationResult,
    RepairAdvice,
    SaleChannelEstimate,
)
from ..schemas.standards import GradeResult
from . import buyback
from .functional_checks import resolve_observations, safety_state
from .standards import CHECK_SCALE, LEVEL_NAMES, anchor_text, grade, part_scale

# ---- Repair scenarios ----

SCENARIOS = {
    "front_glass_or_screen": ("Front glass / screen replacement", "Replace the cracked front glass or screen assembly."),
    "display_panel": ("Display panel replacement", "Replace the display panel."),
    "display_cable": ("Display cable or connection repair", "Repair the display cable or connector."),
    "hinge": ("Hinge or hinge cover repair", "Repair or replace the hinge or its cover."),
    "back_panel": ("Back panel replacement", "Replace the back panel or back glass."),
    "keyboard": ("Keyboard replacement", "Replace the keyboard."),
    "touchpad": ("Touchpad repair", "Repair or replace the touchpad."),
    "battery": ("Battery replacement", "Replace the battery."),
    "charging_port": ("Charging port repair", "Repair or replace the charging port."),
    "charger_accessory": ("Replacement charger or cable", "Buy a replacement charger or cable if the original accessory is the cause."),
    "board_level": ("Internal board repair", "Board-level diagnosis and repair by a technician."),
    "speaker": ("Speaker repair", "Repair or replace the speaker."),
    "camera_or_microphone": ("Camera or microphone repair", "Repair or replace the camera or microphone."),
    "port_repair": ("Port repair", "Repair the affected port."),
    "casing": ("Casing repair", "Repair or replace the damaged casing part."),
}

# Failed check -> (need, alternative scenarios). Alternatives are possibilities, not diagnoses.
CHECK_NEEDS = {
    "power_on": ("Does not power on", ["battery", "charging_port", "board_level"]),
    "charging": ("Not charging", ["charger_accessory", "charging_port", "battery", "board_level"]),
    "display": ("Display fault", ["display_panel", "display_cable"]),
    "touch": ("Touch fault", ["front_glass_or_screen", "board_level"]),
    "keyboard": ("Keyboard fault", ["keyboard"]),
    "touchpad": ("Touchpad fault", ["touchpad"]),
    "sound": ("Sound fault", ["speaker", "board_level"]),
    "microphone_camera": ("Camera or microphone fault", ["camera_or_microphone"]),
    "camera_spots": ("Spots in camera photos", ["camera_or_microphone"]),
    "ports": ("Port fault", ["port_repair"]),
    "battery": ("Battery worn", ["battery"]),
}


def _part_scenario(device_type: str, part: str) -> str:
    p = part.lower()
    if any(w in p for w in ("glass", "screen", "display")):
        return "front_glass_or_screen" if device_type == "mobile" else "display_panel"
    for word, scenario in (("hinge", "hinge"), ("back", "back_panel"), ("keyboard", "keyboard"),
                           ("touchpad", "touchpad"), ("battery", "battery"), ("port", "port_repair")):
        if word in p:
            return scenario
    return "casing"


# Small parts that come off and are simply bought and fitted again, not repaired in a workshop.
SMALL_PARTS = (
    (r"\b(rubber\s+(foot|feet|pads?|bumpers?)|foot\s+pads?|feet|foot)\b", "rubber feet"),
    (r"\bscrews?\b", "screws"),
    (r"\b(key\s?caps?|missing\s+keys?)\b", "keycaps"),
    (r"\b(sim(\s+card)?\s+tray)\b", "SIM tray"),
    (r"\b((port|dust)\s+(cover|flap|cap)s?)\b", "port cover"),
)
SMALL_PART_GONE = re.compile(r"\b(missing|detached|loose|fell|fallen|came off|come off|coming off|peel\w*|lost|absent|gone)\b", re.I)
SMALL_PREFIX = "small_part:"


def small_part(part: str, description: str = "") -> str | None:
    """The small replaceable part a finding is about, if any.

    Either the part itself is one ("Rubber feet"), or the description names one and says it is
    missing or loose ("Underside: one rubber foot is missing"). A crack "near the rubber foot" is not.
    """
    for pattern, name in SMALL_PARTS:
        if re.search(pattern, part, re.I) or (re.search(pattern, description, re.I) and SMALL_PART_GONE.search(description)):
            return name
    return None


def small_need(name: str) -> str:
    return f"Missing or loose part: {name}"


def is_purchase(scenario_id: str) -> bool:
    """A part the user buys: its price is the full cost, no labour needed."""
    return scenario_id == ACCESSORY or scenario_id.startswith(SMALL_PREFIX)


def derive_repair_scenarios(
    device_type: str, damaged_parts: list[str], failed_checks: list[str], accessory_ruled_out: bool = False,
    findings: list[PartFinding] | None = None,
) -> list[RepairScenario]:
    """One scenario per intervention; `needs` lists every finding it might address.

    `accessory_ruled_out`: charging failed with a charger the user knows works, so a replacement
    charger or cable is not a plausible cause.
    """
    result: dict[str, RepairScenario] = {}

    def add(need: str, scenario_id: str):
        title, desc = SCENARIOS[scenario_id]
        scenario = result.setdefault(scenario_id, RepairScenario(id=scenario_id, needs=[], title=title, description=desc))
        if need not in scenario.needs:
            scenario.needs.append(need)

    def add_small(name: str):
        sid = SMALL_PREFIX + name.lower().replace(" ", "_")
        result.setdefault(sid, RepairScenario(
            id=sid, needs=[small_need(name)], title=f"Replacement {name}",
            description=f"Buy replacement {name} for this model and fit them. A small part, usually without a workshop repair."))

    # Findings carry the description, so "Underside: a rubber foot is missing" is a part to buy, not a casing repair.
    for f in findings or [PartFinding(part=p) for p in damaged_parts]:
        name = small_part(f.part, f.description)
        if name:
            add_small(name)
        elif f.kind == "physical_damage":
            add(f"Visible damage: {f.part}", _part_scenario(device_type, f.part))
    for check in failed_checks:
        if check in CHECK_NEEDS:
            need, alternatives = CHECK_NEEDS[check]
            for s in alternatives:
                if s == ACCESSORY and accessory_ruled_out:
                    continue
                add(need, s)
    return list(result.values())


# Functions without which a phone or laptop cannot be used day to day.
ESSENTIAL_CHECKS = {"power_on", "charging", "battery", "display", "touch", "keyboard", "touchpad"}


def _two_figures(n: float) -> float:
    """Rounded to two significant figures, for amounts that rest on thin evidence (642 -> 640, 1,480 -> 1,500)."""
    if n == 0:
        return 0
    digits = len(str(int(abs(n)))) - 2
    return float(round(n, -digits)) if digits > 0 else float(round(n))


# ---- Money helpers ----

# Only records that match the device closely enough are used in calculations.
CALC_MATCH = ("exact", "close")
ACCESSORY = "charger_accessory"  # an accessory purchase: its price is the full cost, no labor needed


def _span(records: list[PriceRecord], currency: str) -> Money | None:
    if not records:
        return None
    return Money(min=min(r.amount_min for r in records), max=max(r.amount_max for r in records), currency=currency)


def _add(a: Money, b: Money) -> Money:
    return Money(min=a.min + b.min, max=a.max + b.max, currency=a.currency)


def _minus(value: Money, cost: Money) -> Money:
    # Worst case pairs the lowest value with the highest cost.
    return Money(min=value.min - cost.max, max=value.max - cost.min, currency=value.currency)


def _mid(m: Money) -> float:
    return (m.min + m.max) / 2


def _money_text(m: Money | None) -> str:
    if not m:
        return "insufficient data"
    return f"{m.currency} {m.min:,.0f}" if m.min == m.max else f"{m.currency} {m.min:,.0f} to {m.max:,.0f}"


# ---- Repair cost ----


def scenario_cost(records: list[PriceRecord], scenario_id: str, currency: str) -> tuple[Money | None, bool, list[str]]:
    """Cost of one intervention: (range, partial, notes).

    Per part quality: a combined repair quote if available, else part price + labor.
    Part and combined quote are never added together. Different part qualities are
    alternatives and are named in the notes. A part price without labor is partial.
    """
    rel = [r for r in records if r.scenario_id == scenario_id and r.match_level in CALC_MATCH]
    labor = _span([r for r in rel if r.price_type == "repair_labor"], currency)
    qualities = sorted({r.part_quality for r in rel if r.price_type in ("repair_quote", "part_price")})
    costs: list[tuple[str, Money, str]] = []
    partial = False
    for q in qualities:
        quotes = [r for r in rel if r.price_type == "repair_quote" and r.part_quality == q]
        parts = [r for r in rel if r.price_type == "part_price" and r.part_quality == q]
        if quotes:
            costs.append((q, _span(quotes, currency), "repair quote"))
        elif parts and is_purchase(scenario_id):
            costs.append((q, _span(parts, currency), "accessory purchase"))
        elif parts and labor:
            costs.append((q, _add(_span(parts, currency), labor), "part + labor"))
        elif parts:
            partial = True
            costs.append((q, _span(parts, currency), "part only, labor not included"))
    if not costs:
        return None, False, []
    cost = Money(min=min(c.min for _, c, _ in costs), max=max(c.max for _, c, _ in costs), currency=currency)
    notes = []
    if len(costs) > 1:
        notes.append("alternatives by part quality: " + "; ".join(f"{q} ({how}) {_money_text(c)}" for q, c, how in costs))
    elif costs[0][2] not in ("repair quote", "accessory purchase"):
        notes.append(costs[0][2])
    return cost, partial, notes


@dataclass
class RepairCostEstimate:
    cost: Money | None  # range across the fully priced combinations of causes
    complete: bool  # every combination priced with full (non-partial) costs
    notes: list[str] = field(default_factory=list)
    parts: list[RepairCostPart] = field(default_factory=list)
    scenarios: list[RepairScenarioTotal] = field(default_factory=list)
    caveat: str = ""


def _cost_part(s: RepairScenario, records: list[PriceRecord], priced: tuple[Money | None, bool, list[str]]) -> RepairCostPart:
    money, partial, _ = priced
    rel = [r for r in records if r.scenario_id == s.id and r.match_level in CALC_MATCH
           and r.price_type in ("repair_quote", "part_price", "repair_labor")]
    types = {r.price_type for r in rel}
    if money is None:
        basis = "no price found"
    elif partial:
        basis = "part price only, labour not included"
    elif "repair_quote" in types:
        basis = "repair quote (part and labour)"
    elif s.id == ACCESSORY:
        basis = "price of the accessory"
    elif is_purchase(s.id):
        basis = "price of the part, fitted yourself"
    else:
        basis = "part price + labour"
    seen: dict[str, SourceLink] = {}
    for r in rel if money else []:
        seen.setdefault(r.source_url, SourceLink(title=r.source_title or r.source_url, url=r.source_url))
    similar = [r for r in records if r.scenario_id == s.id and r.match_level == "indicative"
               and r.price_type in ("repair_quote", "part_price", "repair_labor")]
    if money and all(r.match_level == "exact" for r in rel):
        evidence = "Prices for this exact model."
    elif money:
        evidence = "Prices for a close match, such as a range of models that includes this device."
    elif similar:
        ref = _span(similar, similar[0].currency)
        evidence = f"Only a similar-model reference was found ({_money_text(ref)}). It is not used in the total."
        for r in similar:
            seen.setdefault(r.source_url, SourceLink(title=r.source_title or r.source_url, url=r.source_url))
    else:
        evidence = ""
    return RepairCostPart(title=s.title, cost=money, basis=basis, sources=list(seen.values()), possible_for=list(s.needs),
                          evidence=evidence)


def repair_cost(scenarios: list[RepairScenario], records: list[PriceRecord], currency: str) -> RepairCostEstimate:
    """Range over every combination of one cause per need, counting a shared intervention once."""
    if not scenarios:
        return RepairCostEstimate(None, True)
    needs: dict[str, list[str]] = {}
    for s in scenarios:
        for need in s.needs:
            needs.setdefault(need, []).append(s.id)
    # No scenario is assumed free: an unpriced accessory stays unknown.
    priced = {s.id: scenario_cost(records, s.id, currency) for s in scenarios}

    title = {s.id: s.title for s in scenarios}
    open_needs = [n for n, ids in needs.items() if len(ids) > 1]  # findings with more than one possible cause
    lows, highs = [], []
    unpriced = partial = False
    totals: dict[frozenset, RepairScenarioTotal] = {}
    for combo in itertools.product(*needs.values()):
        chosen = set(combo)  # a shared intervention is paid once
        key = frozenset(chosen)
        missing = sorted(title[s] for s in chosen if priced[s][0] is None)
        if key not in totals:
            causes = [f"the {need.lower()} needs {title[sid].lower()}" for need, sid in zip(needs, combo) if need in open_needs]
            totals[key] = RepairScenarioTotal(
                condition=("If " + " and ".join(causes)) if causes else "The repairs the assessment points to",
                work=[title[s.id] for s in scenarios if s.id in chosen],
                subtotal=None if missing else Money(min=sum(priced[s][0].min for s in chosen),
                                                    max=sum(priced[s][0].max for s in chosen), currency=currency),
                unpriced=missing, partial=sorted(title[s] for s in chosen if priced[s][0] is not None and priced[s][1]))
        if missing:
            unpriced = True
            continue
        lows.append(sum(priced[s][0].min for s in chosen))
        highs.append(sum(priced[s][0].max for s in chosen))
        partial = partial or any(priced[s][1] for s in chosen)
    cost = Money(min=min(lows), max=max(highs), currency=currency) if lows else None
    no_price = sorted({t for sc in totals.values() for t in sc.unpriced})
    no_labour = sorted({t for sc in totals.values() for t in sc.partial})
    caveat = " ".join(filter(None, [
        ("No scenario could be fully priced, so there is no total yet." if cost is None and no_price else ""),
        (f"The total covers only the scenarios with a price. It may be higher if a separate {' or '.join(t.lower() for t in no_price)} is needed."
         if cost is not None and no_price else ""),
        (f"Labour is not included for: {', '.join(t.lower() for t in no_labour)}, so that part of the total is too low." if no_labour else ""),
        ("Which repair is needed is not confirmed, so the range runs from the cheapest possible cause to the most expensive one. "
         "The upper end is not a guaranteed maximum." if open_needs and cost is not None else ""),
    ]))

    notes: list[str] = []
    parts = [_cost_part(s, records, priced[s.id]) for s in scenarios]
    for s in scenarios:
        money, is_partial, s_notes = priced[s.id]
        if money is None:
            notes.append(f"No price evidence for “{s.title}” (possible cause of: {', '.join(s.needs)}).")
        elif is_partial:
            notes.append(f"{s.title}: part price only, labor not included — partial cost.")
        notes.extend(f"{s.title}: {n}" for n in s_notes if not (is_partial and n.startswith("part only")))
        if len(s.needs) > 1:
            notes.append(
                f"{s.title} may address {' and '.join(s.needs)}; it is counted once. "
                "It may not fix every finding if the causes differ."
            )
    for need, ids in needs.items():
        if len(ids) > 1:
            notes.append(f"{need}: cost depends on which of {len(ids)} possible causes applies.")
    if cost is None:
        notes.append("Repair cost unknown: no fully priced combination of repairs.")
    elif unpriced:
        notes.append("Range covers only the priced combinations of causes; the real cost could be higher.")
    if partial:
        notes.append("Some costs are partial (labor missing), so the repair cost is incomplete.")
    for part, s in zip(parts, scenarios):
        part.alternative = any(n in open_needs for n in s.needs)
    return RepairCostEstimate(cost, cost is not None and not unpriced and not partial, notes, parts, list(totals.values()), caveat)


def unconfirmed_causes(scenarios: list[RepairScenario]) -> list[str]:
    """Needs with more than one possible cause: the actual fault is not confirmed."""
    counts: dict[str, int] = {}
    for s in scenarios:
        for need in s.needs:
            counts[need] = counts.get(need, 0) + 1
    return [need for need, n in counts.items() if n > 1]


# ---- Sale channels ----

# Comparison basis, most reliable first: evidenced sales, then published offers, then asking prices.
CHANNEL_PRIORITY = ("completed_sale", "buyback_offer", "asking_price")
CHANNEL_LABELS = {"completed_sale": "completed sales", "buyback_offer": "buyback offers", "asking_price": "asking prices"}


def channel_estimates(records: list[PriceRecord], state: str, currency: str) -> list[SaleChannelEstimate]:
    """One range per channel for exactly this device condition. Channels are never merged."""
    out = []
    for t in CHANNEL_PRIORITY:
        recs = [r for r in records if r.price_type == t and r.device_state == state and r.match_level in CALC_MATCH
                and r.offer_kind == "cash"  # trade-in credit and recycling payouts are not what a shop pays in cash
                # A page that grades the device A is not evidence for a faulty device, and D not for a working one.
                and not (state == "damaged_or_faulty" and r.condition_grade == "A")
                and not (state == "working" and r.condition_grade == "D")]
        if recs:
            out.append(SaleChannelEstimate(price_type=t, device_state=state, range=_span(recs, currency),
                                           records=len(recs), used_for_calculation=False))
    return out


def common_basis(channel_sets: list[list[SaleChannelEstimate]]) -> str | None:
    """The most reliable channel available for every sale option being compared."""
    for t in CHANNEL_PRIORITY:
        if channel_sets and all(any(c.price_type == t for c in cs) for cs in channel_sets):
            return t
    return None


def pick(channels: list[SaleChannelEstimate], basis: str | None) -> SaleChannelEstimate | None:
    """Marks and returns the channel used: the common basis, or this option's own best channel."""
    chosen = next((c for c in channels if c.price_type == basis), None) if basis else (channels[0] if channels else None)
    if chosen:
        chosen.used_for_calculation = True
    return chosen


def graded_channels(records: list[PriceRecord], device_grade: str, currency: str) -> list[SaleChannelEstimate]:
    """Sale channels for devices the source pages themselves grade the same as this device."""
    out = []
    for t in CHANNEL_PRIORITY:
        recs = [r for r in records if r.price_type == t and r.condition_grade == device_grade and r.match_level in CALC_MATCH
                and r.offer_kind == "cash"]
        if recs:
            out.append(SaleChannelEstimate(price_type=t, device_state=f"grade {device_grade}", range=_span(recs, currency),
                                           records=len(recs), used_for_calculation=False,
                                           note=f"Prices the sources give for grade {device_grade} devices."))
    return out


def value_for_grade(records: list[PriceRecord], device_grade: str, currency: str) -> Money | None:
    """Most reliable price for a grade; a top-condition 'working' price stands in for grade A."""
    channels = graded_channels(records, device_grade, currency)
    if not channels and device_grade == "A":
        channels = [c for c in channel_estimates(records, "working", currency)]
    return channels[0].range if channels else None


# ---- Device grade and rated issues ----

@dataclass
class RatedIssue:
    id: str
    label: str
    kind: str  # "physical" | "function" | "safety"
    level: int | None
    core: bool
    detail: str
    need: str | None  # the repair need it maps to (see derive_repair_scenarios)
    part: str | None = None  # part category for physical issues (screen, back, frame…)


def rated_issues(snap: AssessmentSnapshot) -> tuple[list[RatedIssue], list[str], bool]:
    """Every issue on the shared 0–4 scale, the reasons the grade is provisional, and whether power failed."""
    reviews = {r.observation_id: r for r in snap.reviews}
    issues: list[RatedIssue] = []
    provisional: list[str] = []
    safety = safety_state(snap.physical.observations, snap.reviews)
    for r in safety.risks:
        if r.status != "cleared_after_follow_up":
            issues.append(RatedIssue(r.observation_id, r.part, "safety", None, True, r.explanation, None))
            provisional.append(f"Suspected safety risk ({r.part}) is not inspected.")
    for item in resolve_observations(snap.physical.observations, snap.reviews):
        obs = item.observation
        if item.state == "withdrawn" or obs.kind not in ("cosmetic_wear", "physical_damage"):
            continue
        review = reviews.get(obs.id)
        level = review.user_severity if review and review.user_severity is not None else obs.severity
        if level is None:
            provisional.append(f"{obs.part} could not be rated from the photos.")
        elif item.state == "disputed" and not (review and review.user_severity is not None):
            provisional.append(f"{obs.part} is disputed.")
        scale = part_scale(obs.part_category)
        small = small_part(obs.part, obs.description)
        need = small_need(small) if small else f"Visible damage: {obs.part}" if obs.kind == "physical_damage" else None
        issues.append(RatedIssue(obs.id, obs.part, "physical", level, scale.core,
                                 anchor_text(obs.part_category, level), need, obs.part_category))
    power_failed = False
    for o in (snap.functional.outcomes if snap.functional else []):
        if o.status == "fail" and o.check_id == "power_on":
            power_failed = True
        if o.status in ("unsure", "unable", "not_answered"):
            provisional.append(f"{o.label} is unknown.")
            continue
        if o.status != "fail" and not (o.level or 0):
            continue
        scale = CHECK_SCALE.get(o.check_id)
        level = o.level
        if o.status == "fail" and level is None:
            provisional.append(f"How badly {o.label.lower()} fails was not given.")
        detail = scale.anchors[level] if scale and level is not None else "Failed; severity not given."
        need = CHECK_NEEDS[o.check_id][0] if o.status == "fail" and o.check_id in CHECK_NEEDS else None
        # Details from the chat with the AI make the issue specific (and the price search with it).
        said = ("; you said: " + "; ".join(o.details[:3])) if o.details else ""
        issues.append(RatedIssue(f"check:{o.check_id}", o.label, "function", level, bool(scale and scale.core),
                                 (o.level_note or detail) + said, need))
    if snap.functional is None:
        provisional.append("Functional checks were not recorded.")
    return issues, provisional, power_failed


def device_grade(issues: list[RatedIssue], provisional: list[str], power_failed: bool) -> GradeResult:
    # A failed check without a level counts as level 2 (moderate) until the user rates it; the grade is provisional.
    items = [(i.label, i.level if i.level is not None else 2, i.core) for i in issues
             if i.kind != "safety" and (i.level is not None or i.kind == "function")]
    return grade(items, power_failed, provisional)


def grade_without(issues: list[RatedIssue], provisional: list[str], power_failed: bool, issue_id: str) -> GradeResult:
    rest = [i for i in issues if i.id != issue_id]
    return device_grade(rest, provisional, power_failed and issue_id != "check:power_on")


def grade_for(req: GradeRequest) -> GradeResponse:
    """The device grade and its rated issues, sent with the price search so prices match the condition."""
    snap = AssessmentSnapshot(device_type=req.device_type, physical=req.physical, reviews=req.reviews,
                              functional=req.functional, identity={"status": "unknown"})
    issues, provisional, power_failed = rated_issues(snap)
    return GradeResponse(
        grade=device_grade(issues, provisional, power_failed),
        issues=[PriceIssue(id=i.id, label=i.label, level=i.level if i.level is not None else 2, detail=i.detail)
                for i in issues if i.kind != "safety" and (i.level is None or i.level >= 1)],
    )


def deducted_channels(records: list[PriceRecord], issues: list[RatedIssue], currency: str) -> list[SaleChannelEstimate]:
    """Top-condition price minus the shops' published deductions, only when every level-2+ issue has one."""
    needed = [i for i in issues if i.kind != "safety" and (i.level or 0) >= 2]
    if not needed:
        return []
    total: Money | None = None
    for i in needed:
        deds = [r for r in records if r.price_type == "deduction" and r.applies_to == i.id and r.match_level in CALC_MATCH]
        if not deds:
            return []
        span = _span(deds, currency)
        total = span if total is None else _add(total, span)
    out = []
    for base in channel_estimates(records, "working", currency):
        value = _minus(base.range, total)
        value = Money(min=max(value.min, 0), max=max(value.max, 0), currency=currency)
        out.append(base.model_copy(update={
            "device_state": "working minus deductions", "range": value,
            "note": f"Working-device {CHANNEL_LABELS[base.price_type]} minus published deductions of {_money_text(total)} for: "
                    + ", ".join(i.label for i in needed) + ".",
        }))
    return out


ADVICE_PRIORITY = {"safety": 1, "function": 2, "physical": 3}


def repair_advice(issues, provisional, power_failed, current: GradeResult, scenarios, records, currency) -> list[RepairAdvice]:
    """Per issue: repair or not, in which order, the options and what the repair changes in grade and value."""
    value_now = value_for_grade(records, current.grade, currency) if records else None
    out = []
    for i in issues:
        failed_unrated = i.kind == "function" and i.level is None
        if i.kind != "safety" and not failed_unrated and (i.level or 0) < 1:
            continue
        priority = 1 if i.kind == "safety" else 2 if i.kind == "function" or (i.core and (i.level or 0) >= 3) else 3
        level_text = f"Level {i.level} ({LEVEL_NAMES[i.level]}): {i.detail}" if i.level is not None else i.detail
        cost, options = None, []
        if i.need and records:
            subset = [sc.model_copy(update={"needs": [i.need]}) for sc in scenarios if i.need in sc.needs]
            if subset:
                est = repair_cost(subset, records, currency)
                cost, options = est.cost, est.notes
        after = grade_without(issues, provisional, power_failed, i.id)
        value_after = value_for_grade(records, after.grade, currency) if records else None
        gain = None
        if value_now and value_after and after.grade != current.grade:
            lo, hi = value_after.min - value_now.min, value_after.max - value_now.max
            gain = Money(min=min(lo, hi), max=max(lo, hi), currency=currency)

        same_grade = after.grade == current.grade
        no_grade_change = (f"On its own it does not change the grade: it stays {current.grade} because "
                           + after.reasons[0][:1].lower() + after.reasons[0][1:]) if same_grade else ""
        if i.id == "check:account_lock":
            advice = "unlock_first"
            reason = ("Sign out of the account (and turn off Find My) before anything else: a locked device sells only for parts. "
                      "If you cannot, contact Apple, Google or Samsung support with proof of purchase.")
        elif i.kind == "safety":
            advice, reason = "inspect_first", "A suspected safety risk must be inspected by a professional before anything else."
        elif cost is not None and i.need and i.need.startswith("Missing or loose part"):
            advice = "optional"
            reason = f"A small part you can buy and fit yourself for about {_money_text(cost)}. It does not need a workshop repair."
        elif not failed_unrated and i.level <= 1:
            advice, reason = "not_needed", "Minor (level 1): it does not change the grade, so repairing it rarely pays off."
        elif cost is None and i.need is None:
            advice, reason = "optional", "Appearance only. Repair is optional; get a quote if you want it fixed before selling."
        elif cost is None:
            advice, reason = "get_quote", "No local repair price was found. Get a quote for this specific issue before deciding."
        elif gain is not None and cost.max <= gain.min:
            advice = "worth_for_resale"
            reason = (f"Repair costs about {_money_text(cost)} and could raise the grade from {current.grade} to {after.grade}, "
                      f"adding about {_money_text(gain)} to the sale value.")
        elif gain is not None and cost.min < gain.max:
            advice = "depends_on_option"
            reason = (f"Repair costs {_money_text(cost)} depending on the part and shop; it could raise the grade from "
                      f"{current.grade} to {after.grade} and add about {_money_text(gain)}. The cheaper options pay off, "
                      "the expensive ones may not.")
        elif i.kind == "function":
            advice = "repair"
            reason = f"Repair (about {_money_text(cost)}) restores a function you need if you keep using the device."
            if same_grade:
                reason += " For resale: o" + no_grade_change[1:]
            elif gain:
                reason += f" For resale it adds only about {_money_text(gain)}."
        else:
            advice = "not_worth_for_resale"
            if same_grade:
                reason = f"Repair costs about {_money_text(cost)}. " + no_grade_change
            elif gain:
                reason = f"Repair costs about {_money_text(cost)} but adds only about {_money_text(gain)} to the sale value."
            else:
                reason = f"Repair costs about {_money_text(cost)}; the gain in sale value is unknown."
        out.append(RepairAdvice(
            issue_id=i.id, target=i.label, kind=i.kind, level=i.level, level_text=level_text, priority=priority,
            advice=advice, reason=reason, repair_cost=cost, repair_options=options,
            grade_now=current.grade, grade_after=after.grade, value_now=value_now, value_after=value_after, value_gain=gain,
        ))
    out.sort(key=lambda a: (a.priority, -(a.level if a.level is not None else 5)))
    return out


# ---- Recommendation ----

TITLES = {
    "reuse": "Keep using it",
    "resell_as_is": "Sell it as it is",
    "repair_then_reuse": "Fix it and keep it",
    "repair_then_resell": "Fix it, then sell",
    "recycle": "Recycle",
}
SELL_PREP = ("Back up, sign out of iCloud / Google / Samsung (turn off Find My), then factory reset and remove SIM and "
             "memory cards. A device still locked to an account sells only for parts.")
RESOURCE_ORDER = ["reuse", "repair_then_reuse", "repair_then_resell", "resell_as_is", "recycle"]
DISPOSAL_GUIDANCE = [
    "If you later decide the device has reached end of life, use a certified e-waste collection point or a "
    "manufacturer or retailer take-back programme. Do not put it in household waste.",
    "Back up and erase your data, sign out of accounts and remove SIM or memory cards first where possible.",
]
# From buyback practice: broken devices are bought per device for parts (popular models) or by weight as scrap
# (the value of the board's metals). The battery is hazardous and is never to be removed by the user here.
PARTS_GUIDANCE = [
    "A device that does not work can still be sold: per device for parts (popular models such as recent iPhone or "
    "Samsung phones), or by weight as e-waste scrap. Mobile repair shops and e-waste buyers usually pay more than "
    "general scrap dealers, so compare offers.",
    "Do not remove, puncture or bend the battery yourself. Tell the buyer the battery is inside; scrap buyers often "
    "deduct its weight or remove it themselves because it needs special handling.",
]
BATTERY_GUIDANCE = (
    "With a suspected battery issue: do not charge it, keep it away from heat, and tell the collection point or "
    "repairer about the battery before handing it over."
)


def _local_currency(snap: AssessmentSnapshot) -> str:
    """Currency for the launch-price fallback when no price record sets one."""
    from .price_research import COUNTRY_CURRENCY  # imported here: price_research imports this module

    country = snap.location.country if snap.location else (snap.prices.country if snap.prices else "")
    return COUNTRY_CURRENCY.get(country.upper(), "")


def recommend(snap: AssessmentSnapshot) -> RecommendationResult:
    resolved = resolve_observations(snap.physical.observations, snap.reviews)
    safety = safety_state(snap.physical.observations, snap.reviews)
    accepted_damage = [r.observation for r in resolved if r.state in ("accepted", "unreviewed") and r.observation.kind == "physical_damage"]
    disputed_damage = [r.observation for r in resolved if r.state == "disputed" and r.observation.kind == "physical_damage"]
    cosmetic = [r.observation for r in resolved if r.state != "withdrawn" and r.observation.kind == "cosmetic_wear"]

    func = snap.functional
    status = {o.check_id: o.status for o in func.outcomes} if func else {}
    failed = [k for k, v in status.items() if v == "fail"]
    power_failed = status.get("power_on") == "fail"
    func_complete = bool(func and func.complete)
    works = func_complete and not failed

    findings: list[str] = []
    if func is None or not func_complete:
        findings.append("Functional checks are incomplete, so results are conditional on how the device actually works.")
    if cosmetic and not accepted_damage and not disputed_damage and not safety.risks:
        findings.append("Only cosmetic wear was recorded. Cosmetic wear alone does not call for repair.")
    for obs in disputed_damage:
        findings.append(f"Disputed observation: {obs.part}. If confirmed, repair costs and resale value change.")
    if snap.identity.status == "unknown":
        findings.append("Model unknown: model-specific prices were not searched, so the financial ranking is incomplete.")
    elif not snap.identity.evidence_verified:
        findings.append("Prices assume the model you selected. It was not verified from the photos.")

    # Prices (one currency only)
    prices = snap.prices
    records = prices.records if prices else []
    currency = records[0].currency if records else ""
    records = [r for r in records if r.currency == currency]
    if any(r.match_level == "indicative" for r in records):
        findings.append("Indicative prices for nearby models are listed as evidence but not used in calculations.")
    issues, provisional, power_failed_any = rated_issues(snap)
    current_grade = device_grade(issues, provisional, power_failed_any)
    charging = next((o for o in func.outcomes if o.check_id == "charging"), None) if func else None
    accessory_ruled_out = bool(charging and charging.accessory_check == "known_working")
    scenarios = derive_repair_scenarios(
        snap.device_type, [], failed, accessory_ruled_out,
        findings=[PartFinding(part=o.part, description=o.description, kind=o.kind) for o in accepted_damage + cosmetic])
    small_names = [s.title.removeprefix("Replacement ") for s in scenarios if s.id.startswith(SMALL_PREFIX)]

    # Evidence gaps that keep financial estimates conditional (never only a disclaimer).
    condition_gaps: list[str] = []
    if func is None:
        condition_gaps.append("no functional checks were recorded")
    elif func.clarifications:
        condition_gaps.append("functional answers contradict each other")
    elif not func.complete:
        condition_gaps.append("some functional checks are unknown or unanswered")
    if disputed_damage:
        condition_gaps.append("disputed damage (" + ", ".join(o.part for o in disputed_damage) + ") could change costs and value")
    repair_gaps = condition_gaps + [f"the cause of “{n}” is not confirmed" for n in unconfirmed_causes(scenarios)]
    estimate = repair_cost(scenarios, records, currency) if records else RepairCostEstimate(None, not scenarios)
    cost_notes = estimate.notes if records else (["No repair price evidence available."] if scenarios else [])
    cost = estimate.cost

    faulty = bool(accepted_damage or failed)
    as_is_state = "damaged_or_faulty" if faulty else ("working" if works else None)
    working_channels = channel_estimates(records, "working", currency)
    as_is_channels = channel_estimates(records, as_is_state, currency) if as_is_state else []
    if as_is_state:
        # Prefer prices for this exact grade; else a top-condition price minus published deductions.
        graded = graded_channels(records, current_grade.grade, currency)
        if graded:
            as_is_channels = graded
        elif not as_is_channels and (deducted := deducted_channels(records, issues, currency)):
            as_is_channels = deducted
            condition_gaps.append("the as-is price is a working-device price minus published deductions")
        if (graded or as_is_channels and as_is_channels[0].device_state.endswith("deductions")) and current_grade.provisional:
            condition_gaps.append("the device grade is provisional (" + "; ".join(current_grade.provisional_reasons[:3]) + ")")
    replacement_recs = [r for r in records if r.price_type == "asking_price" and r.device_state == "working" and r.match_level in CALC_MATCH]
    replacement = _span(replacement_recs, currency)

    needs_repair = bool(scenarios)
    offer_as_is = not safety.blocked
    offer_repair_resell = needs_repair
    sale_sets = ([as_is_channels] if offer_as_is and as_is_state else []) + ([working_channels] if offer_repair_resell else [])
    basis = common_basis(sale_sets)

    options: list[ActionOption] = []

    def option(action, summary, prereq=(), tradeoffs=(), uncertainty=(), **money):
        options.append(ActionOption(
            action=action, title=TITLES[action], summary=summary, prerequisites=list(prereq),
            tradeoffs=list(tradeoffs), uncertainty=list(uncertainty), **money,
        ))

    def sale_status(chosen: SaleChannelEstimate | None, extra_conditional: bool) -> str:
        if chosen is None:
            return "insufficient"
        if chosen.price_type == "asking_price" or basis is None or extra_conditional:
            return "conditional"
        return "complete"

    def price_origin(chosen: SaleChannelEstimate | None) -> dict:
        """Where a sale option's price comes from: the channel's pages, or the app's buyback estimate."""
        if chosen:
            recs = [r for r in records if r.price_type == chosen.price_type and r.device_state == chosen.device_state and r.offer_kind == "cash"
                    and r.match_level in CALC_MATCH and r.source_url]
            n = len({r.source_url for r in recs}) or chosen.records
            return {"price_basis": f"{CHANNEL_LABELS[chosen.price_type].capitalize()} for a "
                                   f"{chosen.device_state.replace('_', ' ')} device, from {n} page{'' if n == 1 else 's'}.",
                    "price_sources": list({r.source_url: SourceLink(title=r.source_title or r.source_url, url=r.source_url)
                                           for r in recs}.values())}
        return {}

    def gaps_note(gaps: list[str]) -> str:
        return (" Conditional because " + "; ".join(gaps) + ". The estimate assumes the device's condition is as recorded.") if gaps else ""

    def basis_note(chosen: SaleChannelEstimate | None) -> str:
        if chosen is None:
            return "No local sale evidence for this condition."
        text = f"Gross sale uses {CHANNEL_LABELS[chosen.price_type]} ({chosen.records} record(s)); other channels are shown separately, not averaged."
        if chosen.price_type == "asking_price":
            text += " Asking prices are listing prices, not verified sale proceeds."
        if basis is None:
            text += " The options could not be compared on one common channel, so the comparison is conditional."
        return text + " Selling fees are not included."

    inspection = "Professional inspection of the suspected safety risk before any power-on or charging."
    unknown_func = [] if func_complete else ["Function not fully checked; outcome depends on actual function."]
    reuse_note = ("Reuse earns no sale proceeds. The value shown is the avoided cost of buying a similar used device, "
                  "based on asking prices, not income.")

    # An essential function failing at level 3 or 4 means the device cannot really be used as it is.
    # A severe fault in one other function (speaker, camera, a port) limits the device but does not make it unusable.
    unusable = any(o.status == "fail" and (o.level or 0) >= 3 and o.check_id in ESSENTIAL_CHECKS for o in (func.outcomes if func else []))
    if not safety.blocked and not power_failed and not unusable:
        cond = [] if works else ["Confirm the device works for your needs."]
        option("reuse", "Keep using the device as it is.", prereq=cond,
               tradeoffs=["No cash income; avoids buying a replacement."] + (["Visible damage stays unrepaired."] if accepted_damage else []),
               uncertainty=unknown_func, gross_sale=None, repair_cost=None, net_proceeds=None, avoided_cost=replacement,
               financial_status="conditional" if replacement else "insufficient", financial_note=reuse_note)

    # The condition-based buyback estimate: also the as-is sale value when no page prices this condition.
    buyback_est = buyback.estimate(
        snap.device_type, snap.identity, (snap.location.country if snap.location else (prices.country if prices else "")),
        records, currency or _local_currency(snap),
        issues, power_failed_any, safety.blocked, snap.extras,
        battery_health=next((o.measurements["battery_health_pct"] for o in (snap.functional.outcomes if snap.functional else [])
                             if o.check_id == "battery" and "battery_health_pct" in o.measurements), None),
    ) if snap.identity.status != "unknown" else None
    estimated_as_is = (buyback_est.final if buyback_est and buyback_est.status == "estimated" and buyback_est.final
                       and buyback_est.final.max > 0 else None)

    if offer_as_is:
        if as_is_state is None:
            # Unknown function: show both condition scenarios instead of one merged value.
            scenarios_by_state = channel_estimates(records, "working", currency) + channel_estimates(records, "damaged_or_faulty", currency)
            option("resell_as_is", "Sell the device in its current condition with an honest description.",
                   prereq=[SELL_PREP, "Check how it works so it can be described honestly."],
                   tradeoffs=["Buyer takes on any repair."],
                   uncertainty=unknown_func + ["The sale value depends on whether it works; both condition scenarios are shown."],
                   sale_channels=scenarios_by_state, gross_sale=None, repair_cost=None, net_proceeds=None, avoided_cost=None,
                   financial_status="conditional" if scenarios_by_state else "insufficient",
                   financial_note="Not ranked: without complete functional checks the device condition, and so its price, is unknown.")
        else:
            chosen = pick(as_is_channels, basis)
            summary = ("Sell as not working / for parts, stating that it does not power on." if power_failed
                       else "Sell the device in its current condition with an honest description.")
            option("resell_as_is", summary,
                   prereq=[SELL_PREP] if not power_failed else ["Describe the fault honestly."],
                   tradeoffs=["Buyer takes on any repair."] if not power_failed else ["Lower price than a working device."],
                   uncertainty=unknown_func + (["Cause of the power failure is unknown."] if power_failed else []),
                   sale_channels=as_is_channels, sale_basis=chosen.price_type if chosen else None,
                   gross_sale=chosen.range if chosen else estimated_as_is, repair_cost=None,
                   net_proceeds=chosen.range if chosen else estimated_as_is, avoided_cost=None,
                   **(price_origin(chosen) if chosen or not estimated_as_is else {
                       "price_basis": f"The app's shop buyback estimate: starting price {_money_text(buyback_est.base)} "
                                      f"({buyback_est.base_source.rstrip('.')}), minus the deductions for this device's condition.",
                       "price_sources": buyback_est.base_sources}),
                   financial_status=sale_status(chosen, bool(condition_gaps)) if chosen else ("conditional" if estimated_as_is else "insufficient"),
                   financial_note=(basis_note(chosen) if chosen or not estimated_as_is else
                                   "No page lists a price for this exact condition, so this uses the app's shop buyback estimate "
                                   "(price in top condition minus deductions for this device).") + gaps_note(condition_gaps))

    if needs_repair:
        prereq = ([inspection] if safety.blocked else []) + ["Get a quote for the specific fault before paying for repair."]
        if power_failed or "charging" in failed:
            prereq.append("Have a technician diagnose the cause; a basic symptom does not identify the failed part.")
        if "charging" in failed and not accessory_ruled_out:
            prereq.append("Before buying anything, test with a charger and cable you know work. This check costs nothing "
                          "if you can borrow one; if charging then works, only the accessory needs replacing.")
        cost_flag = "" if estimate.complete else " The repair cost is incomplete, so this comparison is conditional."
        if repair_gaps:
            cost_flag += " A priced repair does not prove the device will work afterwards." + gaps_note(repair_gaps)
        avoided = _minus(replacement, cost) if replacement and cost else None
        option("repair_then_reuse", "Repair the identified issues, then keep using the device.", prereq=prereq,
               tradeoffs=["Pays repair cost; extends the device's life."], uncertainty=cost_notes + unknown_func,
               gross_sale=None, repair_cost=cost, repair_cost_complete=estimate.complete, repair_cost_parts=estimate.parts,
               net_proceeds=None, avoided_cost=avoided,
               financial_status="conditional" if avoided else "insufficient",
               financial_note="No sale proceeds. Value is the avoided replacement cost (asking prices) minus the repair cost." + cost_flag)
        chosen = pick(working_channels, basis)
        net = _minus(chosen.range, cost) if chosen and cost else None
        option("repair_then_resell", "Repair the identified issues, then sell the device.", prereq=prereq,
               tradeoffs=["Repair cost is paid before sale; price is not guaranteed."], uncertainty=cost_notes + unknown_func,
               sale_channels=working_channels, sale_basis=chosen.price_type if chosen else None,
               gross_sale=chosen.range if chosen else None, repair_cost=cost, repair_cost_complete=estimate.complete,
               repair_cost_parts=estimate.parts, net_proceeds=net, avoided_cost=None, **price_origin(chosen),
               financial_status=sale_status(chosen, not estimate.complete or bool(repair_gaps)) if net else "insufficient",
               financial_note="Net proceeds = gross sale of a working device minus repair cost. " + basis_note(chosen) + cost_flag)
    elif safety.blocked:
        option("repair_then_reuse", "Have the device inspected and repaired, then keep using it.",
               prereq=[inspection], tradeoffs=["Inspection may find the repair is not worthwhile."],
               uncertainty=["Repair needs and costs are unknown until inspection."],
               gross_sale=None, repair_cost=None, net_proceeds=None, avoided_cost=None,
               financial_status="insufficient", financial_note="Insufficient data for repair costs.")

    # Repair economics are an economic finding only. Price evidence alone cannot show that a device
    # has reached end of life, so Recycle is not offered; general disposal guidance stays separate.
    working_value = pick(working_channels, basis) if needs_repair else None
    if needs_repair and cost and working_value and cost.min >= working_value.range.max:
        findings.append(
            f"Repair may not be financially worthwhile: the lowest repair cost ({_money_text(cost)}) is at least the "
            f"highest value of a working device ({_money_text(working_value.range)}). Reuse, as-is resale or passing "
            "the device on may still make sense; this alone does not mean the device has reached end of life."
        )

    lock = next((i for i in issues if i.id == "check:account_lock" and (i.level or 0) >= 4), None)
    if lock:
        findings.append("Locked to an account: shops cannot resell it, so they pay only parts or scrap value until it is unlocked.")
    if safety.blocked:
        findings.append("A suspected safety risk limits the options: no reuse or as-is resale before inspection.")

    # Financial ranking: cash outcomes only, definitive only with complete evidence.
    cash = [o for o in options if o.action in ("resell_as_is", "repair_then_resell", "recycle")]
    losing = [o for o in cash if o.net_proceeds and o.net_proceeds.max <= 0]
    earning = [o for o in cash if o.net_proceeds and o not in losing]
    definitive = sorted([o for o in earning if o.financial_status == "complete"], key=lambda o: _mid(o.net_proceeds), reverse=True)
    conditional = sorted([o for o in earning if o.financial_status == "conditional"], key=lambda o: _mid(o.net_proceeds), reverse=True)
    unranked = [o.action for o in cash if o not in definitive and o not in conditional and o not in losing]
    basis_text = (f"Sale options are compared on {CHANNEL_LABELS[basis]}, the most reliable channel available for all of them."
                  if basis else "No single sale channel covers all sale options, so they could not be compared on one basis.")
    fin_expl = ["Ordered by the midpoint of each net-proceeds range in local currency. Ranges are estimates, not quotes.", basis_text]
    for group in (definitive, conditional):
        for a, b in zip(group, group[1:]):
            if a.net_proceeds.min <= b.net_proceeds.max:
                fin_expl.append(f"{a.title} and {b.title} have overlapping ranges, so their order depends on actual prices and repair cost.")
    if conditional:
        fin_expl.append("Conditional (asking prices, partial or incomplete repair costs, or no common channel): "
                        + ", ".join(o.title for o in conditional) + ".")
    if losing:
        fin_expl.append("Would lose money (the repair costs more than the sale price): " + ", ".join(o.title for o in losing) + ".")
    if unranked:
        fin_expl.append("Not ranked (insufficient price data): " + ", ".join(TITLES[a] for a in unranked) + ".")
    for o in options:
        if o.action in ("reuse", "repair_then_reuse"):
            fin_expl.append(
                f"{o.title} is not ranked here because it earns no cash. Its value is the avoided cost of buying a "
                f"similar used device ({_money_text(o.avoided_cost)}), which only applies if you would otherwise buy one."
            )
    financial = Ranking(
        basis="financial_value", order=[o.action for o in definitive], conditional=[o.action for o in conditional],
        unranked=unranked, loses_money=[o.action for o in losing], explanation=fin_expl,
        complete=bool(definitive) and not conditional and not [a for a in unranked if a != "recycle"],
    )

    present = {o.action for o in options}
    resource = Ranking(
        basis="resource_use",
        order=[a for a in RESOURCE_ORDER if a in present],
        unranked=[],
        explanation=[
            "Ordered by life extension: keeping a device in use comes before repair, resale and then recycling.",
            "This is a qualitative order. No environmental savings are quantified.",
        ],
        complete=True,
    )
    differ = None
    fin_top = (financial.order or financial.conditional or [None])[0]
    if fin_top and resource.order and fin_top != resource.order[0]:
        differ = (f"The rankings differ: {TITLES[fin_top]} scores best on available price evidence"
                  f"{'' if financial.order else ' (conditional)'}, while {TITLES[resource.order[0]]} extends the "
                  "device's life the most. There is no universal weighting between money and resource use; choose what matters to you.")

    # ---- The four options in one recommendation order (what the Results page leads with) ----
    by_action = {o.action: o for o in options}
    pos = lambda m: Money(min=min(abs(m.min), abs(m.max)), max=max(abs(m.min), abs(m.max)), currency=m.currency)  # noqa: E731
    outcomes = func.outcomes if func else []
    fails = [o for o in outcomes if o.status == "fail"]
    blocking = [o for o in fails if (o.level or 0) >= 3 and o.check_id in ESSENTIAL_CHECKS]
    unrated = [o.label for o in fails if o.level is None]
    pending = [o.label for o in outcomes if o.status in ("unsure", "unable", "not_answered")]
    faults = [o.label.lower() for o in fails] + [o.part.lower() for o in accepted_damage]
    restores = ", ".join(dict.fromkeys(faults + small_names))
    no_price = sorted({t.lower() for sc in estimate.scenarios for t in sc.unpriced})
    if_missing = (f"If a separate {' or '.join(no_price)} is needed, the repair costs more than shown." if no_price and cost else "")
    entries: dict[str, RankedOption] = {}

    def entry(action, status, reason, **kw):
        entries[action] = RankedOption(action=action, status=status, reason=reason, **kw)

    def limit(o) -> str:
        """One failed function in plain words, with what still works when the user said so."""
        if o.check_id == "sound" and any("headphones sound fine" in d.lower() for d in o.details):
            return "the built-in speaker fails, but headphones work"
        scale = CHECK_SCALE.get(o.check_id)
        text = scale.anchors[o.level].rstrip(".").lower() if scale and o.level is not None else "it fails"
        return f"{o.label.lower()}: {text}"

    # Keep using it: judged by which function failed, not by the severity number alone.
    if safety.blocked:
        entry("reuse", "unsuitable", "A suspected safety risk must be inspected before it is used or charged.",
              next_step="Do not charge it. Have it inspected.")
    elif power_failed:
        entry("reuse", "unsuitable", "It does not power on.")
    elif blocking:
        entry("reuse", "unsuitable", "It cannot really be used as it is: " + "; ".join(limit(o) for o in blocking) + ".")
    else:
        seen = (f"the photos show {len(accepted_damage)} damage finding{'s' if len(accepted_damage) != 1 else ''} that "
                f"{'do' if len(accepted_damage) != 1 else 'does'} not stop you using it" if accepted_damage
                else "the photos show cosmetic wear only" if cosmetic else "the photos show no damage")
        why = (f"Still usable with limits: {'; '.join(limit(o) for o in fails if o.level is not None)}." if fails and not unrated
               else f"It may still be usable, but how badly it fails is not confirmed for: {', '.join(unrated)}." if unrated
               else f"Everything you tested works; {seen}." if works
               else f"Nothing you tested failed and {seen}, but some checks are not done yet.")
        entry("reuse", "ranked", why, amount_label="No cost", keeps_in_use=True,
              next_step=(f"Finish the pending checks ({', '.join(pending)})." if pending
                         else "Decide whether you can live with these limits, or look at the repair option." if fails
                         else "No action needed."))

    # Repair and keep it
    keep_fix = by_action.get("repair_then_reuse")
    open_cause = any(p.alternative for p in estimate.parts)
    if not needs_repair and not safety.blocked:
        entry("repair_then_reuse", "unsuitable", "Nothing found needs a repair.")
    elif keep_fix is None or keep_fix.repair_cost is None:
        entry("repair_then_reuse", "not_evaluated",
              "The repair needed is unknown until it is inspected." if safety.blocked
              else f"A repair may restore {restores}, but no price was found for it.",
              next_step="Have it inspected first." if safety.blocked else "Ask a repair shop for a quote.")
    else:
        entry("repair_then_reuse", "ranked",
              f"A repair may restore {restores} so you can keep using it."
              + (" Which repair is needed is not confirmed yet." if open_cause else ""),
              amount_label="Estimated repair cost", amount=keep_fix.repair_cost, amount_kind="cost", keeps_in_use=True,
              amount_rough=not keep_fix.repair_cost_complete or open_cause, amount_note=if_missing,
              next_step="Get a quote for the specific fault before paying for the repair.")

    # Sell as-is
    sell = by_action.get("resell_as_is")
    sold_how = f"Sold with its faults ({restores}); the buyer takes on the repair." if faults else "It works, so it can be sold as it is."
    if sell is None:
        entry("resell_as_is", "unsuitable", "It cannot be sold before the suspected safety risk is inspected.")
    elif sell.net_proceeds is None:
        entry("resell_as_is", "not_evaluated",
              "The price depends on whether it works, and the functional checks are not finished." if as_is_state is None
              else "No price was found for this model in this country.",
              next_step="Finish the functional checks." if as_is_state is None else "Ask a buyback shop for an offer.")
    else:
        channel = next((c for c in sell.sale_channels if c.used_for_calculation), None)
        n = len(sell.price_sources) or (channel.records if channel else 0)
        pages = f"{n} page{'' if n == 1 else 's'}"
        label, note = {
            "buyback_offer": ("Shop buyback offer", f"What shops publish that they pay, from {pages}."),
            "completed_sale": ("Confirmed sale price", f"Sales the source shows as completed, from {pages}."),
            "asking_price": ("Reference asking price",
                             f"From {n} listing{'' if n == 1 else 's'}. An asking price is what a seller hopes for: "
                             "not a confirmed sale, not a market average, and more than a shop would pay."),
        }[channel.price_type] if channel else (
            "Rough shop buyback estimate",
            "Modelled by the app: the price in top condition minus deductions for this device. Not a shop quote.")
        entry("resell_as_is", "ranked", sold_how, amount_label=label, amount=sell.net_proceeds, amount_kind="gain", amount_note=note,
              amount_rough=sell.financial_status != "complete",
              next_step="Ask a buyback shop for a real offer, then back up and reset the device.")

    # Repair then sell: estimated resale price minus estimated repair cost.
    fix_sell = by_action.get("repair_then_resell")
    if not needs_repair:
        entry("repair_then_resell", "unsuitable", "Nothing found needs a repair, so this is the same as selling it as it is.")
    elif fix_sell is None or fix_sell.net_proceeds is None:
        entry("repair_then_resell", "not_evaluated",
              "The repair needed is unknown until it is inspected." if safety.blocked
              else "It cannot be estimated yet: no repair price was found." if not (fix_sell and fix_sell.repair_cost)
              else "It cannot be estimated yet: no resale price for a working device was found.",
              next_step="Get a repair quote first.")
    else:
        net = fix_sell.net_proceeds
        channel = next((c for c in fix_sell.sale_channels if c.used_for_calculation), None)
        resale = {"buyback_offer": "shop buyback offer", "completed_sale": "confirmed sale price",
                  "asking_price": "reference asking price"}.get(channel.price_type if channel else "", "resale estimate")
        formula = (f"Working-device {resale} {_money_text(fix_sell.gross_sale)} minus estimated repair {_money_text(fix_sell.repair_cost)}."
                   + (f" {if_missing[:-1]}, which would lower this result." if if_missing else ""))
        rough = fix_sell.financial_status != "complete"
        step = "Get a repair quote and a buyback offer before paying for any repair."
        if net.max <= 0:
            entry("repair_then_resell", "ranked", "The repair is estimated to cost more than the device then sells for.",
                  amount_label="Estimated loss", amount=pos(net), amount_kind="loss", amount_note=formula, amount_rough=rough, next_step=step)
        elif net.min < 0:
            entry("repair_then_resell", "ranked",
                  "It could go either way: with a cheap repair you come out ahead, with an expensive one you lose money.",
                  amount_label="Could be a loss or a gain", amount=None, amount_kind="mixed", next_step=step,
                  amount_note=f"Between a loss of {net.currency} {abs(net.min):,.0f} and a gain of {net.currency} {net.max:,.0f}. {formula}")
        else:
            better = sell and sell.net_proceeds and _mid(net) > _mid(sell.net_proceeds)
            entry("repair_then_resell", "ranked",
                  "After paying for the repair you are estimated to end up with more than selling it as it is." if better
                  else "After paying for the repair you are estimated to end up with no more than selling it as it is.",
                  amount_label="Estimated net after repair", amount=net, amount_kind="gain", amount_note=formula, amount_rough=rough,
                  next_step=step)

    # Order: keep the device in use first (the resource ranking), then move down what does not pay.
    order = [a for a in ("reuse", "repair_then_reuse", "repair_then_resell", "resell_as_is") if entries[a].status == "ranked"]

    def demote(action, after):
        if action in order and after in order and order.index(action) < order.index(after):
            order.remove(action)
            order.insert(order.index(after) + 1, action)

    fs, sa = entries["repair_then_resell"], entries["resell_as_is"]
    if fs.status == "ranked" and sa.status == "ranked" and (fs.amount_kind != "gain" or _mid(fs.amount) <= _mid(sa.amount)):
        demote("repair_then_resell", "resell_as_is")
        sa.reason += {"loss": " Repairing it first is unlikely to pay off.",
                      "mixed": " Repairing it first might not pay off."}.get(fs.amount_kind, " Repairing it first would not leave you with more.")
    if "repair_then_reuse" in order and cost and working_value and cost.min >= working_value.range.max:
        entries["repair_then_reuse"].reason += " The repair is estimated to cost at least as much as a working one sells for."
        demote("repair_then_reuse", "resell_as_is")
    if fs.status == "ranked" and fs.amount_kind == "loss":
        order.remove("repair_then_resell")
        order.append("repair_then_resell")
    for i, a in enumerate(order):
        entries[a].rank = i + 1
    if fin_top in entries and entries[fin_top].status == "ranked" and entries[fin_top].amount_kind == "gain":
        entries[fin_top].best_for_money = True
    if pending and order and "pending checks" not in entries[order[0]].next_step:
        entries[order[0]].reason += f" Not tested yet: {', '.join(pending)}."
    for e in entries.values():
        if e.amount and e.amount_rough:
            e.amount = Money(min=_two_figures(e.amount.min), max=_two_figures(e.amount.max), currency=e.amount.currency)
    ranked = [entries[a] for a in order] + [e for a, e in entries.items() if a not in order]
    headline_note = ("" if order else
                     "Have the suspected safety risk inspected before doing anything else." if safety.blocked
                     else "No recommendation yet. Finish the functional checks, then search prices again." if pending
                     else "It does not power on, and no repair or sale price was found for it. "
                          "Get a repair quote if you want to keep it; otherwise recycle it responsibly." if power_failed
                     else "No option could be priced for this device. Ask a repair shop or a buyback shop for a quote; "
                          "otherwise recycle it responsibly.")

    workable = [entries[a] for a in order if entries[a].amount_kind != "loss"]
    recycle_action = "Back up and erase your data, then take it to an e-waste collection point. Never put it in household waste."
    if safety.blocked:
        recycling = RecyclingAdvice(recommended=True, action=recycle_action,
                                    reason="A suspected safety risk: if it is not repaired after inspection, it has to go to e-waste collection.")
    elif not workable:
        recycling = RecyclingAdvice(recommended=True, action=recycle_action,
                                    reason="None of the four options is workable with what is known now, so responsible recycling is the remaining route.")
    else:
        recycling = RecyclingAdvice(recommended=False, action=recycle_action,
                                    reason=f"Not needed now: {TITLES[workable[0].action].lower()} is still a workable option. "
                                           "A high repair cost alone does not mean the device has reached the end of its life.")
    breakdown = RepairBreakdown(total=cost, complete=estimate.complete, scenarios=estimate.scenarios, parts=estimate.parts,
                                caveat=estimate.caveat) if scenarios else None

    simulated = any([
        snap.physical.source == "simulated",
        bool(prices and prices.source == "simulated"),
        bool(snap.services and snap.services.source == "simulated"),
    ])
    disclaimers = [
        "Value ranges are estimates from listed evidence, not guaranteed sale prices or repair quotations.",
        "Function results are user-reported, not remotely verified.",
        "Physical findings come from external photos only.",
    ]
    if simulated:
        disclaimers.insert(0, "DEMO MODE: findings, prices and services are simulated and are not real evidence.")
    return RecommendationResult(
        ranked=ranked, headline_note=headline_note, repair_breakdown=breakdown, recycling=recycling,
        options=options, financial_ranking=financial, resource_ranking=resource,
        safety_constrained=safety.blocked, conditional_findings=findings,
        rankings_differ=differ, disclaimers=disclaimers,
        disposal_guidance=(PARTS_GUIDANCE if current_grade.grade == "D" else []) + DISPOSAL_GUIDANCE
        + ([BATTERY_GUIDANCE] if safety.blocked else []),
        grade=current_grade,
        repair_advice=repair_advice(issues, provisional, power_failed_any, current_grade, scenarios, records, currency),
        buyback=buyback_est,
    )
