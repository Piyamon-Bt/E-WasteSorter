"""Sanity check for the local text model that reads typed answers in the check chat.

The sentences below were written by the developer, not collected from users, so the result only shows the
approach works; it overstates real accuracy. Re-run with real (anonymised) answers before reporting a figure.

Usage: backend/.venv/bin/python ml/eval_text_model.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services import text_model  # noqa: E402
from app.services.check_chat import _read  # noqa: E402
from app.services.functional_checks import CHECKS  # noqa: E402
from app.services.standards import CHAT_SCRIPTS  # noqa: E402

# (check, typed answer, expected level)
CASES = [
    ("sound", "เสียงปกติดี ชัดเจน", 0), ("sound", "it sounds totally fine", 0),
    ("sound", "เสียงเบากว่าปกตินิดหน่อย", 1), ("sound", "a little quieter than before", 1),
    ("sound", "เปิดดังแล้วเสียงแตก", 2), ("sound", "it crackles when I turn it up", 2),
    ("sound", "เสียงแตกตลอดแม้เปิดเบา", 3), ("sound", "distorted even at low volume", 3),
    ("sound", "ไม่มีเสียงออกเลย", 4), ("sound", "no sound at all", 4),
    ("battery", "แบตอยู่ได้ทั้งวัน", 0), ("battery", "lasts all day easily", 0),
    ("battery", "อยู่ได้เกือบทั้งวัน", 1), ("battery", "lasts most of the day", 1),
    ("battery", "ใช้ได้ครึ่งวันก็หมด", 2), ("battery", "only half a day", 2),
    ("battery", "แบตหมดไวมาก ไม่กี่ชั่วโมง", 3), ("battery", "dies after a couple of hours", 3),
    ("battery", "ถอดสายชาร์จแล้วดับทันที", 4), ("battery", "turns off as soon as I unplug it", 4),
    ("display", "จอชัดดีทุกส่วน", 0), ("display", "screen looks perfect", 0),
    ("display", "มีจุดเล็กๆ สองสามจุด", 1), ("display", "a couple of tiny dots", 1),
    ("display", "มีเส้นบนจอแต่ยังอ่านได้", 2), ("display", "there are lines but I can still read it", 2),
    ("display", "จอดำไปครึ่งหนึ่ง", 3), ("display", "half the screen is black", 3),
    ("display", "จอไม่ติดเลย ไม่มีภาพ", 4), ("display", "the screen shows nothing", 4),
    ("charging", "ชาร์จเข้าปกติ", 0), ("charging", "charges normally", 0),
    ("charging", "ชาร์จช้ากว่าเดิม", 1), ("charging", "charging is slower than it used to be", 1),
    ("charging", "ต้องจับสายเอียงถึงจะเข้า", 2), ("charging", "only charges if I hold the cable at an angle", 2),
    ("charging", "ชาร์จแป๊บเดียวก็หยุด", 3), ("charging", "starts charging then stops", 3),
    ("charging", "เสียบแล้วไม่มีอะไรเกิดขึ้น", 4), ("charging", "nothing happens when plugged in", 4),
    ("keyboard", "ทุกปุ่มใช้ได้", 0), ("keyboard", "every key works", 0),
    ("keyboard", "ปุ่มหนึ่งฝืดนิดหน่อยแต่ยังกดได้", 1), ("keyboard", "one key is a bit sticky", 1),
    ("keyboard", "ปุ่ม A กดไม่ติด", 2), ("keyboard", "the A key doesn't work", 2),
    ("keyboard", "กดไม่ติดสามปุ่ม", 3), ("keyboard", "three keys are dead", 3),
    ("keyboard", "คีย์บอร์ดใช้ไม่ได้ทั้งแผง", 4), ("keyboard", "the whole keyboard is dead", 4),
    ("touch", "ทัชได้ทุกจุด", 0), ("touch", "touch works everywhere", 0),
    ("touch", "บางครั้งกดไม่ติด", 1), ("touch", "sometimes misses a tap", 1),
    ("touch", "มุมขวาบนทัชไม่ค่อยได้", 2), ("touch", "the top right corner barely responds", 2),
    ("touch", "จอกดเองมั่ว", 3), ("touch", "it taps by itself", 3),
    ("touch", "ทัชไม่ได้เลย", 4), ("touch", "touch doesn't respond at all", 4),
]


def evaluate(margin: float) -> dict:
    text_model.MIN_MARGIN = margin
    right = wrong = unclear = off_by_one = 0
    for check_id, text, expected in CASES:
        check = next(c for d in CHECKS.values() for c in d if c.id == check_id)
        level, _, _ = _read(CHAT_SCRIPTS[check_id][0], text, check.anchors)
        if level is None:
            unclear += 1
        elif level == expected:
            right += 1
        else:
            wrong += 1
            off_by_one += abs(level - expected) == 1
    n = len(CASES)
    return {"min_margin": margin, "n": n, "correct": right, "unclear_asked_user": unclear, "wrong": wrong,
            "wrong_by_one_level": off_by_one, "accuracy_when_answered": round(right / max(right + wrong, 1), 3)}


if __name__ == "__main__":
    if not text_model.available():
        sys.exit("Text model missing: run ml/get_text_model.sh first.")
    results = [evaluate(m) for m in (0.0, 0.005, 0.01, 0.012, 0.015, 0.02, 0.03)]
    for r in results:
        print(json.dumps(r))
    out = ROOT / "ml" / "out" / "eval_text_model.json"
    out.write_text(json.dumps({"note": "Developer-written sentences; sanity check only.", "results": results}, indent=1))
