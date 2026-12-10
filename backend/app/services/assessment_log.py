"""Local log of finished assessments, kept as future training data for a price model.

One JSON line per assessment in backend/data/assessment_log.jsonl (git-ignored). Written only on a
local live run: never in mock or demo mode and never on Vercel. No photos, area, coordinates, IMEI,
serial or full model number are stored.
"""

import json
import os
from datetime import datetime, timezone

from ..config import BACKEND_DIR, Settings
from ..schemas.recommendation import AssessmentSnapshot, RecommendationResult
from . import buyback

LOG_PATH = BACKEND_DIR / "data" / "assessment_log.jsonl"


def entry(snap: AssessmentSnapshot, result: RecommendationResult) -> dict:
    extras = snap.extras.model_dump(exclude={"model_number"}, exclude_none=True) if snap.extras else {}
    if snap.extras and snap.extras.model_number:
        extras["region_code"] = buyback.region_code(snap.extras.model_number)
    outcomes = snap.functional.outcomes if snap.functional else []
    b = result.buyback
    return {
        "logged_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "device_type": snap.device_type,
        "identity": snap.identity.model_dump(include={"brand", "model", "variant", "storage", "ram"}),
        "country": snap.location.country.upper() if snap.location else None,
        "grade": result.grade.grade if result.grade else None,
        "checks": {o.check_id: {"status": o.status, "level": o.level, **o.measurements} for o in outcomes},
        "extras": extras,
        "buyback": None if b is None else {
            "status": b.status,
            "base": b.base.model_dump() if b.base else None,
            "base_source": b.base_source,
            "lines": [{"label": line.label, "percent": line.percent, "basis": line.basis} for line in b.lines],
            "final": b.final.model_dump() if b.final else None,
        },
    }


def record(settings: Settings, snap: AssessmentSnapshot, result: RecommendationResult) -> bool:
    """Appends one line when logging applies. Never raises: logging must not break a result."""
    simulated = snap.physical.source == "simulated" or bool(snap.prices and snap.prices.source == "simulated")
    if not settings.assessment_log or settings.is_mock or simulated or os.environ.get("VERCEL") or result.buyback is None:
        return False
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry(snap, result), ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False
