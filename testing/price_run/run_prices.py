"""Price test: runs the app's full flow in LIVE mode for each phone in ~/Desktop/testing_respark.

photos (6 views) -> physical assessment (OpenAI) -> accept the AI's levels -> functional checks
(known answers) -> grade (rules) -> price research (OpenAI web search) -> recommendation (rules).
Each phone's results are saved to testing/price_run/<id>.json; a phone with a saved file is skipped,
so a rerun never pays twice. Costs roughly USD 0.12-0.15 per phone.

Usage: backend/.venv/bin/python testing/price_run/run_prices.py
"""

import json
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOCK = "--mock" in sys.argv  # free dry run of the script itself (simulated results, nothing saved here)
OUT = Path(os.environ.get("PRICE_TEST_OUT", "")) if MOCK else Path(__file__).resolve().parent
PHOTOS = Path.home() / "Desktop" / "testing_respark"
os.environ["APP_MODE"] = "mock" if MOCK else "live"
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402

VIEWS = ["front", "back", "left", "right", "top", "bottom"]
WORKS = "all"  # every check passes
DEAD = "dead"  # does not power on
PHONES = [  # id, folder, photo files (in VIEWS order; None = first six), brand, model, function state
    ("iphone8plus", "iphone8plus", None, "Apple", "iPhone 8 Plus", WORKS),
    ("iphone8", "iphone8", None, "Apple", "iPhone 8", WORKS),
    ("iphone4s", "iphone4s", None, "Apple", "iPhone 4S", WORKS),
    ("fold5", "Samsung fold", ["IMG_2815.JPG", "IMG_2816.jpg", "IMG_2817.JPG", "IMG_2818.JPG", "IMG_2820.JPG", "IMG_2821.JPG"],
     "Samsung", "Galaxy Z Fold5", WORKS),
    ("mi9", "Xiaomi Mi9", None, "Xiaomi", "Mi 9", DEAD),
    ("mi3", "Xiaomi Mi3", None, "Xiaomi", "Mi 3", DEAD),
    ("p30pro", "Hawei P30 pro", None, "Huawei", "P30 Pro", WORKS),
    ("n8", "Nokia N8", None, "Nokia", "N8", DEAD),
    ("x200promini", "Vivo x200 Pro mini", None, "vivo", "X200 Pro mini", WORKS),
]


def files_for(folder: str, names: list[str] | None) -> list[Path]:
    d = PHOTOS / folder
    if names:
        return [d / n for n in names]
    return sorted(p for p in d.iterdir() if p.suffix.lower() == ".jpg")[:6]


def main() -> None:
    assert get_settings().app_mode == ("mock" if MOCK else "live")
    client = TestClient(app)
    only = {a for a in sys.argv[1:] if not a.startswith("--")}
    for pid, folder, names, brand, model, state in PHONES:
        out = OUT / f"{pid}.json"
        if out.exists() or (only and pid not in only):
            continue
        aid = f"pricetest-{pid}-{uuid.uuid4().hex[:6]}"
        h = {"X-Assessment-Id": aid}
        paths = files_for(folder, names)
        files = [("files", (p.name, p.read_bytes(), "image/jpeg")) for p in paths]
        r = client.post("/api/assessments/physical", data={"device_type": "mobile", "views": VIEWS}, files=files, headers=h)
        if r.status_code != 200:
            print(pid, "physical failed", r.status_code, r.text[:300], flush=True)
            continue
        physical = r.json()
        reviews = [{"observation_id": o["id"], "response": "agree"} for o in physical["observations"]]
        plan = client.post("/api/checks/plan", json={"device_type": "mobile", "observations": physical["observations"],
                                                     "reviews": reviews}).json()
        if state == DEAD:
            responses = [{"check_id": "power_on", "answer": "fail"}]
        else:
            responses = [{"check_id": c["id"], "answer": "pass"} for c in plan["checks"]]
        functional = client.post("/api/checks/evaluate", json={"device_type": "mobile", "observations": physical["observations"],
                                                               "reviews": reviews, "responses": responses}).json()
        graded = client.post("/api/grade", json={"device_type": "mobile", "physical": physical, "reviews": reviews,
                                                 "functional": functional}).json()
        identity = {"status": "confirmed", "brand": brand, "model": model}
        obs = physical["observations"]
        failed = [o["check_id"] for o in functional["outcomes"] if o["status"] == "fail"]
        price_req = {
            "device_type": "mobile", "identity": identity, "country": "TH", "area": None,
            "condition_summary": [f"{o['kind']}: {o['part']}" for o in obs if o["kind"] != "unassessable"],
            "damaged_parts": [o["part"] for o in obs if o["kind"] == "physical_damage"],
            "failed_checks": failed, "accessory_ruled_out": False,
            "grade": graded["grade"]["grade"], "issues": graded["issues"], "measurements": {},
        }
        prices = client.post("/api/market/prices", json=price_req, headers=h).json()
        snapshot = {"device_type": "mobile", "physical": physical, "reviews": reviews, "functional": functional,
                    "identity": identity, "location": None, "prices": prices, "services": None}
        rec = client.post("/api/recommendations", json=snapshot)
        result = {"id": pid, "folder": folder, "photos": [p.name for p in paths], "brand": brand, "model": model,
                  "function_state": state, "assessment_id": aid, "physical": physical, "functional": functional,
                  "grade": graded, "price_request": price_req, "prices": prices,
                  "recommendation": rec.json() if rec.status_code == 200 else {"error": rec.status_code, "body": rec.text[:500]}}
        out.write_text(json.dumps(result, ensure_ascii=False, indent=1))
        print(pid, "grade", graded["grade"]["grade"], "prices", prices["status"], len(prices["records"]), "records", flush=True)
    print("usage:", client.get("/api/usage").json(), flush=True)


if __name__ == "__main__":
    main()
