"""Shop buyback estimate: a base price minus deductions for this device's condition.

Plain arithmetic, never AI. A deduction a source page publishes for an issue is used first; the
percentages in pricing_rules.json (project assumptions, see docs/research/pricing-criteria.md)
fill in where shops publish nothing. Every step is returned so the user sees where the price comes from.
"""

import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from ..schemas.common import Money
from ..schemas.market import ConfirmedIdentity, PriceRecord
from ..schemas.recommendation import BuybackEstimate, BuybackLine, DeviceExtras, SourceLink

RULES_PATH = Path(__file__).resolve().parent.parent / "pricing_rules.json"
CALC_MATCH = ("exact", "close")
PART_LABELS = {"display": "Display", "battery": "Battery", "camera": "Camera", "logic_board": "Logic board"}


@lru_cache
def rules() -> dict:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def _span(records: list[PriceRecord], currency: str) -> Money:
    return Money(min=min(r.amount_min for r in records), max=max(r.amount_max for r in records), currency=currency)


def _round_price(x: float) -> float:
    """A round number: nearest 100 from 1,000 up, nearest 10 below."""
    step = 100 if x >= 1000 else 10
    return float(int(x / step + 0.5) * step)


def _average(records: list[PriceRecord]) -> tuple[float, int, float, float]:
    """(average, number of sites, lowest site, highest site). Each site counts once, however many prices it lists."""
    sites: dict[str, list[float]] = {}
    for r in records:
        sites.setdefault(urlparse(r.source_url).netloc.removeprefix("www.") or r.source_url, []).append((r.amount_min + r.amount_max) / 2)
    per_site = [sum(v) / len(v) for v in sites.values()]
    return sum(per_site) / len(per_site), len(per_site), min(per_site), max(per_site)


def _sites(n: int) -> str:
    return f"{n} site{'s' if n != 1 else ''}"


# ---- Sales region (iPhone part number, e.g. MTP03TH/A) ----

def region_code(model_number: str | None) -> str | None:
    """The letters before "/A" in an Apple part number, or None when it is not one."""
    m = re.fullmatch(r"[A-Z][A-Z0-9]{4}([A-Z]{1,2})/[A-Z]", (model_number or "").strip().upper())
    return m.group(1) if m else None


def region_finding(model_number: str | None, country: str) -> tuple[bool, str] | None:
    """(is clearly foreign, explanation), or None when no part number was given."""
    if not (model_number or "").strip():
        return None
    code = region_code(model_number)
    if code is None:
        return False, "The model number is not in Apple's part-number format (like MTP03TH/A), so the sales region is unknown."
    sold_in = rules()["region_codes"].get(code)
    if sold_in is None:
        return False, f"Region code {code} is not in this app's list, so no price change is made."
    if country.upper() in sold_in:
        shared = f" (shared with {', '.join(c for c in sold_in if c != country.upper())})" if len(sold_in) > 1 else ""
        return False, f"Region code {code} is sold in {country.upper()}{shared}: treated as a local model."
    return True, f"Region code {code} is for {', '.join(sold_in)}, not {country.upper()}: an imported model."


# ---- OS update support (official policies only; anything else is "unknown") ----

def os_supported(device_type: str, identity: ConfirmedIdentity) -> tuple[str, str]:
    """("yes" | "no" | "unknown", explanation) from the brand's published policy."""
    brand, model = (identity.brand or "").lower(), (identity.model or "").lower()
    text = f"{brand} {model}"
    if "iphone" in text:
        if m := re.search(r"iphone\s*(\d+)", text):
            ok = int(m.group(1)) >= 11
            return ("yes" if ok else "no"), "iOS 27 supports iPhone 11 and later."
        if re.search(r"iphone\s*(x|xs|xr)\b", text):
            return "no", "iOS 27 supports iPhone 11 and later."
        return "unknown", "Could not tell the iPhone generation from the model name."
    if "pixel" in text:
        if m := re.search(r"pixel\s*(\d+)(a)?", text):
            n, a = int(m.group(1)), bool(m.group(2))
            if n >= 8 or n == 7 or (n == 6 and a):
                return "yes", "Google still updates Pixel 6a, 7 and later."
            return "no", "Google no longer updates Pixel 6 / 6 Pro and earlier."
        return "unknown", "Could not tell the Pixel generation from the model name."
    if "galaxy s" in text and (m := re.search(r"galaxy\s*s\s*(\d+)", text)):
        if int(m.group(1)) >= 24:
            return "yes", "Samsung gives the Galaxy S24 series and later 7 years of updates."
    if device_type == "laptop" and "macbook" in text:
        if re.search(r"\bm[1-9]\b|apple silicon", text):
            return "yes", "macOS 27 supports Apple silicon Macs."
        if "intel" in text:
            return "no", "macOS 27 no longer supports Intel Macs."
    return "unknown", "No official update policy on file for this model."


# ---- Base price ----

def _top_condition(records: list[PriceRecord], price_type: str) -> list[PriceRecord]:
    return [r for r in records if r.price_type == price_type and r.device_state == "working" and r.offer_kind == "cash"
            and r.match_level in CALC_MATCH and r.condition_grade in ("A", "unspecified")]


def retention(tier: str, years: float) -> float:
    table = rules()["retention_by_year"]
    curve = table[tier]
    if years <= 0:
        return 1.0
    if years >= len(curve) - 1:
        return curve[-1] * table["yearly_after"] ** (years - (len(curve) - 1))
    lo = int(years)
    return curve[lo] + (curve[lo + 1] - curve[lo]) * (years - lo)


MODEL_PATH = RULES_PATH.parent / "retention_model.json"


@lru_cache
def retention_model() -> dict:
    """Brand → retention by years of use, exported by ml/pricing/train_retention.py. Empty when not built."""
    return json.loads(MODEL_PATH.read_text(encoding="utf-8")) if MODEL_PATH.exists() else {"years": [], "brands": {}}


def learned_retention(brand: str, years: float) -> float | None:
    """Retention from the trained model, or None when it has too little data for this brand."""
    m = retention_model()
    curve = m["brands"].get(brand.strip().lower())
    if not curve:
        return None
    xs, ys = [0.0] + m["years"], [1.0] + curve
    if years >= xs[-1]:  # the data stops at 3 years of use
        return ys[-1] * rules()["retention_by_year"]["yearly_after"] ** (years - xs[-1])
    for i in range(1, len(xs)):
        if years <= xs[i]:
            return ys[i - 1] + (ys[i] - ys[i - 1]) * (years - xs[i - 1]) / (xs[i] - xs[i - 1])
    return None


def base_price(device_type: str, identity: ConfirmedIdentity, records: list[PriceRecord], currency: str,
               extras: DeviceExtras | None, today: date | None = None) -> tuple[Money | None, str, list[str], list[PriceRecord]]:
    """Buyback price of this model in top condition: (range, where it came from, notes, records used)."""
    ratio = rules()["resale_to_buyback"]
    one = ["Only one site gave a price, so this is not an average. Compare with a real shop offer."]
    if recs := _top_condition(records, "buyback_offer"):
        avg, n, lo, hi = _average(recs)
        v = _round_price(avg)
        spread = f", from {lo:,.0f} to {hi:,.0f}" if n > 1 else ""
        return (Money(min=v, max=v, currency=currency),
                f"Average shop buyback offer for a working device ({_sites(n)}{spread}).", one if n == 1 else [], recs)
    resale = _top_condition(records, "completed_sale") + _top_condition(records, "asking_price")
    if resale:
        avg, n, lo, hi = _average(resale)
        v = _round_price(avg * ratio)
        spread = f", from {lo:,.0f} to {hi:,.0f}" if n > 1 else ""
        return (Money(min=v, max=v, currency=currency),
                f"Average resale price for a working device ({_sites(n)}{spread}) × {ratio:g}.",
                [f"No buyback offer was found, so the average resale price was scaled by {ratio:g}: shops usually pay about 70 to 85% of the resale price."]
                + (one if n == 1 else []), resale)
    if extras and extras.launch_price and extras.release_year and currency:
        years = max(0.0, ((today or date.today()).year - extras.release_year))
        brand = (identity.brand or "").lower()
        tier = "laptop" if device_type == "laptop" else ("apple" if brand == "apple" else "android_flagship")
        learned = learned_retention(brand, years) if device_type == "mobile" else None
        keep = learned if learned is not None else retention(tier, years)
        how = "a model trained on 3,454 used-phone prices" if learned is not None else "typical value loss by age"
        used = extras.launch_price * keep
        return (Money(min=round(used * ratio * 0.9), max=round(used * ratio * 1.1), currency=currency),
                f"Launch price {extras.launch_price:,.0f} × {keep:.2f} left after {years:g} year(s) × {ratio:g}.",
                [f"No market price was found. This is a rough estimate from the launch price and {how}."], [])
    return None, "", [], []


# ---- Deductions ----

BATTERY_POINTS = -1.0  # marker in a group's percent slot: price the battery per point of health

def _level(issue) -> int:
    # A failed check without a level counts as level 2 until rated (same rule as the grade).
    return issue.level if issue.level is not None else (2 if issue.kind == "function" else 0)


def _pct(table: dict, level: int) -> float:
    return float(table.get(str(level), 0))


def _groups(issues: list, extras: DeviceExtras | None, device_type: str, identity: ConfirmedIdentity,
            country: str, battery_health: float | None = None) -> tuple[list[tuple[str, str, float, list[str]]], list[str]]:
    """Deduction groups as (label, detail, percent, issue ids a shop deduction may replace), plus notes.

    The battery group is ("Battery", detail, BATTERY_POINTS, ids) when the health % is known: it is then priced
    per point by estimate(), not by a percentage."""
    r = rules()
    by_id = {i.id: i for i in issues}
    out: list[tuple[str, str, float, list[str]]] = []
    notes: list[str] = []

    def check(check_id: str):
        i = by_id.get(f"check:{check_id}")
        return (i, _level(i)) if i else (None, 0)

    battery, lvl = check("battery")
    if battery_health is not None and device_type == "mobile":
        if round(battery_health) != r["battery_per_point"]["reference_pct"]:
            out.append(("Battery", "", BATTERY_POINTS, [battery.id] if battery else []))
    elif battery and (p := _pct(r["battery_pct_by_level"], lvl)):
        out.append(("Battery", battery.detail, p, [battery.id]))

    # One screen replacement fixes cracked glass, dead touch and a faulty panel, so only the largest counts.
    screen: list[tuple[float, str, str]] = []
    for i in issues:
        if i.kind == "physical" and i.part == "screen" and (p := _pct(r["screen_pct_by_level"], _level(i))):
            screen.append((p, i.detail, i.id))
    touch, lvl = check("touch")
    if touch and lvl >= 2:
        screen.append((float(r["touch_pct"]), touch.detail, touch.id))
    display, lvl = check("display")
    if display and (p := _pct(r["display_pct_by_level"], lvl)):
        screen.append((p, display.detail, display.id))
    if screen:
        p, detail, _ = max(screen)
        out.append(("Screen", detail, p, [s[2] for s in screen]))

    body = [(i, _pct(r["body_pct_by_level"], _level(i))) for i in issues if i.kind == "physical" and i.part != "screen"]
    body = [(i, p) for i, p in body if p]
    if body:
        worst, p = max(body, key=lambda b: b[1])
        out.append(("Body and casing", f"{worst.label}: {worst.detail}", p, [i.id for i, _ in body]))

    spots, lvl = check("camera_spots")
    if spots and lvl >= 2:
        out.append(("Camera spots", spots.detail, float(r["camera_spots_pct"]), [spots.id]))
    cam, lvl = check("microphone_camera")
    if cam and (p := _pct(r["camera_or_mic_pct_by_level"], lvl)):
        out.append(("Camera or microphone", cam.detail, p, [cam.id]))
    sound, lvl = check("sound")
    if sound and lvl >= 2:
        out.append(("Speaker", sound.detail, float(r["speaker_pct"]), [sound.id]))

    covered = {"check:battery", "check:touch", "check:display", "check:camera_spots", "check:microphone_camera", "check:sound"}
    for i in issues:
        if i.kind == "function" and i.id not in covered and (p := _pct(r["other_function_pct_by_level"], _level(i))):
            out.append((i.label, i.detail, p, [i.id]))

    if extras:
        parts: dict[str, tuple[float, str]] = {}
        apple_page = extras.parts_history in ("all_genuine", "has_issue")
        if extras.parts_history == "has_issue":
            for part, state in extras.parts.items():
                factor = r["used_part_factor"] if state == "used" else 1.0
                word = "Used (genuine, from another device)" if state == "used" else "Unknown part"
                parts[part] = (r["unknown_part_pct"][part] * factor, f"Parts and Service History shows: {word}.")
        flagged = [row for row, v in extras.three_u.items() if v == "not_normal"]
        if flagged and apple_page:
            notes.append("3uTools and Apple's Parts and Service History disagree or overlap; Apple's page is used.")
        elif flagged:
            for row in flagged:
                if part := r["three_u_rows"].get(row):
                    p = r["unknown_part_pct"][part] * r["three_u_only_factor"]
                    if p > parts.get(part, (0, ""))[0]:
                        parts[part] = (p, "3uTools shows this part is not Normal (less certain than Apple's own page).")
            if "colour" in flagged:
                out.append(("Housing colour", "3uTools shows the colour differs from the factory colour: the housing may have been changed.",
                            float(r["three_u_colour_pct"]), []))
        if extras.true_tone == "missing" and "display" not in parts and not apple_page:
            parts["display"] = (r["unknown_part_pct"]["display"] * r["true_tone_missing_factor"],
                                "True Tone is missing, which can mean the display is not genuine.")
        for part, (p, why) in parts.items():
            out.append((f"{PART_LABELS[part]} part", why, p, []))
        if extras.three_u_sales_model in r["sales_model_pct"]:
            out.append(("Device type", f"3uTools shows an Apple {extras.three_u_sales_model} device, not a retail unit.",
                        float(r["sales_model_pct"][extras.three_u_sales_model]), []))
        # The region rule only applies to iPhones: only they carry a region code in the model number.
        if "iphone" in f"{identity.brand or ''} {identity.model or ''}".lower() or (identity.brand or "").lower() == "apple":
            if device_type == "mobile" and (found := region_finding(extras.model_number, country)):
                foreign, why = found
                if foreign:
                    out.append(("Imported model", why, float(r["foreign_region_pct"]), []))
                else:
                    notes.append(why)

    answer = extras.os_supported if extras and extras.os_supported else None
    state, why = (answer, "You said it no longer gets system updates.") if answer else os_supported(device_type, identity)
    if state == "no":
        out.append(("System updates ended", why, float(r["os_unsupported_pct"]), []))
    elif state == "unknown" and not answer:
        notes.append(f"System update support: {why} No price change is made.")
    return out, notes


def estimate(device_type: str, identity: ConfirmedIdentity, country: str, records: list[PriceRecord], currency: str,
             issues: list, power_failed: bool, safety_blocked: bool, extras: DeviceExtras | None,
             today: date | None = None, battery_health: float | None = None) -> BuybackEstimate:
    """issues: the RatedIssue list from recommendations.rated_issues. battery_health: the % the user read, if any."""
    r = rules()
    assumption = "Percentages marked “app estimate” are this app's assumptions, not shop quotes. Ask a shop for a real offer."
    gate = None
    if any(i.id == "check:account_lock" and _level(i) >= 4 for i in issues):
        gate = "Locked to an account that cannot be removed. Shops do not buy locked devices."
    elif safety_blocked:
        gate = "A suspected safety risk (for example a swollen battery) is not inspected. Shops do not buy these devices."
    elif power_failed:
        gate = "The device does not power on, so a shop cannot test it. Expect a parts or recycling value only."
    if gate:
        zero = Money(min=0, max=0, currency=currency) if currency else None
        return BuybackEstimate(status="not_bought", final=zero, gate_reason=gate,
                               notes=["Parts buyers or recyclers may still pay something; see the other options."])

    base, source, notes, base_records = base_price(device_type, identity, records, currency, extras, today)
    if base is None:
        return BuybackEstimate(status="no_base", notes=["No price for this model was found in this country, so no buyback estimate can be made."])

    groups, group_notes = _groups(issues, extras, device_type, identity, country, battery_health)
    cap = 1 - r["max_total_deduction_pct"] / 100
    floor = Money(min=base.min * cap, max=base.max * cap, currency=currency)
    value = base
    lines: list[BuybackLine] = []
    for label, detail, pct, issue_ids in groups:
        shop = [rec for rec in records if rec.price_type == "deduction" and rec.applies_to in issue_ids and rec.match_level in CALC_MATCH]
        points = None
        if pct == BATTERY_POINTS:
            ref = r["battery_per_point"]["reference_pct"]
            points = round(battery_health) - ref
            if points > 0:
                shop = []  # a shop's deduction for a worn battery does not apply to a good one
        if shop:
            ded = _span(shop, currency)
            if points is not None:
                detail = f"Battery health {battery_health:g}%."
            value = Money(min=max(value.min - ded.max, floor.min), max=max(value.max - ded.min, floor.max), currency=currency)
            lines.append(BuybackLine(label=label, detail=f"{detail} Shops publish a deduction of {ded.min:,.0f} to {ded.max:,.0f} {currency}.",
                                     basis="shop", percent=None, value_after=_rounded(value)))
        elif points is not None:
            low, high = (x / 100 * abs(points) for x in r["battery_per_point"]["pct_of_base_per_point"])
            if points < 0:
                value = Money(min=max(value.min - base.min * high, floor.min), max=max(value.max - base.max * low, floor.max), currency=currency)
            else:
                value = Money(min=value.min + base.min * low, max=value.max + base.max * high, currency=currency)
            n, word, sign = abs(points), ("below" if points < 0 else "above"), ("−" if points < 0 else "+")
            detail = (f"Battery health {battery_health:g}% is {n} point{'s' if n != 1 else ''} {word} {ref}%: "
                      f"{sign}{base.min * low:,.0f} to {sign}{base.max * high:,.0f} {currency} "
                      f"({r['battery_per_point']['pct_of_base_per_point'][0]:g} to {r['battery_per_point']['pct_of_base_per_point'][1]:g}% of the base price per point).")
            lines.append(BuybackLine(label=label, detail=detail, basis="rule", percent=None, value_after=_rounded(value)))
        else:
            keep = 1 - pct / 100
            value = Money(min=max(value.min * keep, floor.min), max=max(value.max * keep, floor.max), currency=currency)
            lines.append(BuybackLine(label=label, detail=detail, basis="rule", percent=pct, value_after=_rounded(value)))
    if lines and value.min <= floor.min + 1e-9:
        notes.append(f"Deductions are capped at {r['max_total_deduction_pct']}% of the base price.")
    if any(line.basis == "rule" for line in lines):
        notes.append(assumption)
    return BuybackEstimate(status="estimated", base=_rounded(base), base_source=source, lines=lines,
                           base_sources=list({r.source_url: SourceLink(title=r.source_title or r.source_url, url=r.source_url)
                                              for r in base_records if r.source_url}.values()),
                           final=_rounded(value), notes=notes + group_notes)


def _rounded(m: Money) -> Money:
    return Money(min=round(m.min), max=round(m.max), currency=m.currency)
