"""Nearby repair, buyback and recycling services (discovery only).

The app never contacts, books or sends photos to any business.
"""

from datetime import datetime, timezone

from ..config import Settings
from ..providers import google_places_provider, mock_provider
from ..providers.errors import ProviderError
from ..schemas.market import LocalService, ServicesRequest, ServicesResult

DEVICE_WORD = {"mobile": "mobile phone", "laptop": "laptop"}
QUERIES = {
    "repair": "{device} repair shop",
    "buyback": "used {device} buyback",
    "recycling": "electronic waste recycling",
}
# Thai wording finds the many small shops listed only in Thai.
QUERIES_TH = {
    "repair": {"mobile": "ร้านซ่อมมือถือ", "laptop": "ร้านซ่อมโน้ตบุ๊ก"},
    "buyback": {"mobile": "รับซื้อมือถือมือสอง", "laptop": "รับซื้อโน้ตบุ๊กมือสอง"},
    "recycling": {"mobile": "รับทิ้งขยะอิเล็กทรอนิกส์", "laptop": "รับทิ้งขยะอิเล็กทรอนิกส์"},
}
RELEVANCE = {
    "repair": "Matched a search for {device} repair. A listing does not prove it can fix this fault.",
    "buyback": "Matched a search for used {device} buyback. Offers are not confirmed.",
    "recycling": "Matched a search for e-waste recycling. Check which devices it accepts.",
}
# Words in a business name that support its category. Without one, the place is only a search match.
EVIDENCE_WORDS = {
    "buyback": ("รับซื้อ", "มือสอง", "จำนำ", "buy", "used", "second hand", "secondhand", "2nd", "pre-owned", "trade", "pawn", "cash for"),
    "repair": ("ซ่อม", "repair", "fix", "service", "ศูนย์บริการ", "care"),
    "recycling": ("รีไซเคิล", "ขยะ", "recycl", "e-waste", "waste", "scrap"),
}
EVIDENCE_TEXT = {
    "buyback": "Its name says it buys or sells used devices.",
    "repair": "Its name says it does repairs or service.",
    "recycling": "Its name says it handles recycling or waste.",
}


def category_evidence(name: str, category: str) -> str | None:
    return EVIDENCE_TEXT[category] if any(w in name.casefold() for w in EVIDENCE_WORDS[category]) else None


ATTRIBUTION = "Place data from Google Maps."
SHOWN_PER_CATEGORY = 5
# With a pin, ask for more places (same price per request) and keep the nearest, since Google's
# own order is not strictly by distance.
PAGE_SIZE_WITH_PIN = 20


def find(settings: Settings, assessment_id: str, req: ServicesRequest, scenario: str | None) -> ServicesResult:
    req = req.model_copy(update={"country": req.country.upper()})
    has_coords = req.latitude is not None and req.longitude is not None
    area_label = req.area or ("Current location" if has_coords else req.country)
    if not req.area and not has_coords:
        return ServicesResult(
            source="simulated" if settings.is_mock else "live", country=req.country, area_label=area_label,
            retrieved_at=datetime.now(timezone.utc), services=[], issues=[], attribution="",
            notes=["Enter an area or use your current location to search for nearby services."],
        )

    if settings.is_mock:
        try:
            return mock_provider.find_services(req, mock_provider.resolve_scenario(scenario))
        except ProviderError as exc:
            return _failed(req, area_label, "simulated", exc)

    try:
        provider = google_places_provider.create()
    except ProviderError as exc:
        return _failed(req, area_label, "live", exc)

    device = DEVICE_WORD[req.device_type]
    services: list[LocalService] = []
    issues = []
    dropped = 0
    radii = settings.services_radius_steps_km if has_coords else [None]
    widened: list[str] = []
    seen: set[str] = set()
    for category in req.needs:
        if req.country == "TH":
            query = QUERIES_TH[category][req.device_type]
        else:
            query = QUERIES[category].format(device=device)
        # With a pin the search is already around it; adding the area name would pull results elsewhere.
        if req.area and not has_coords:
            query += f" {'ใน' if req.country == 'TH' else 'in'} {req.area}"
        stop = False
        found: list[LocalService] = []
        for step, radius in enumerate(radii):
            try:
                places = provider.text_search(
                    assessment_id, query, req.country, req.latitude, req.longitude,
                    page_size=PAGE_SIZE_WITH_PIN if has_coords else SHOWN_PER_CATEGORY,
                    **({"radius_km": radius} if radius else {}),
                )
            except ProviderError as exc:
                issues.append(exc.to_issue(f"services_{category}"))
                stop = exc.code in ("budget_limit", "auth", "quota")
                break
            found, n_foreign = _to_services(places, req, category, device, radius, seen)
            dropped += n_foreign
            if found or step == len(radii) - 1:
                if step > 0:
                    widened.append(
                        f"No {category} places within {radii[0]:g} km, so the search was widened to {radius:g} km."
                        if found else f"No {category} places found within {radius:g} km."
                    )
                break
        if stop:
            break
        kept = found[:SHOWN_PER_CATEGORY]
        seen.update(svc.place_id for svc in kept)  # a place listed here is not repeated under the next need
        services.extend(kept)
    if has_coords:
        notes = [f"Places within {radii[0]:g} km of your location, nearest first. Distances are straight-line, not travel distance."]
        notes += widened
    else:
        notes = ["No distances: location coordinates were not provided."]
    notes.append("Listings do not prove certification, current opening hours or fault-specific repair capability.")
    if dropped:
        notes.append(f"{dropped} result(s) outside the selected country were removed.")
    return ServicesResult(
        source="live", country=req.country, area_label=area_label, retrieved_at=datetime.now(timezone.utc),
        services=services, issues=issues, attribution=ATTRIBUTION, notes=notes,
    )


def _to_services(
    places: list[dict], req: ServicesRequest, category: str, device: str, radius: float | None, seen: set[str],
) -> tuple[list[LocalService], int]:
    """Turns Places results into services: other countries and places beyond the radius are dropped,
    and with a pin the rest are sorted nearest first. Returns the services and how many were foreign."""
    found: list[LocalService] = []
    foreign = 0
    has_coords = req.latitude is not None and req.longitude is not None
    for place in places:
        pid = place.get("id")
        if pid in seen:
            continue
        country = google_places_provider.place_country(place)
        if country and country != req.country:
            foreign += 1  # regionCode is not a strict country filter
            continue
        loc = place.get("location") or {}
        distance = None
        if has_coords and "latitude" in loc and "longitude" in loc:
            exact = mock_provider.haversine_km(req.latitude, req.longitude, loc["latitude"], loc["longitude"])
            if radius is not None and exact > radius:  # the search box's corners reach past the radius
                continue
            distance = round(exact, 1)
        name = (place.get("displayName") or {}).get("text", "Unnamed place")
        found.append(LocalService(
            name=name, evidence=category_evidence(name, category),
            category=category,
            address=place.get("formattedAddress"),
            phone=place.get("nationalPhoneNumber"),
            website=place.get("websiteUri"),
            maps_url=place.get("googleMapsUri"),
            place_id=pid,
            business_status=place.get("businessStatus"),
            distance_km=distance,
            distance_kind="straight_line" if distance is not None else None,
            relevance=RELEVANCE[category].format(device=device),
            simulated=False,
        ))
    if has_coords:
        found.sort(key=lambda svc: svc.distance_km if svc.distance_km is not None else float("inf"))
    return found, foreign


def _failed(req: ServicesRequest, area_label: str, source: str, exc: ProviderError) -> ServicesResult:
    return ServicesResult(
        source=source, country=req.country, area_label=area_label, retrieved_at=datetime.now(timezone.utc),
        services=[], issues=[exc.to_issue("local_services")], attribution="",
        notes=["Service search failed. The rest of the assessment is still valid."],
    )
