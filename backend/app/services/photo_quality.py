"""Local photo-quality checks: a trained sharpness model and a pretrained device detector (ONNX).

- Sharpness: MobileNetV3 trained in ml/train_blur.py (sharp / defocus / motion), run on five crops.
  The preprocessing here must match ml/blur_common.py exactly.
- Framing: torchvision Mask R-CNN with COCO weights (no training), exported by ml/export_onnx.py.
  The device box gives the fill ratio and whether it touches the frame edge; the device mask and any
  person (hand) mask give how much of the device looks covered.

Both run on the backend CPU and cost nothing. Missing model files fall back to an edge heuristic that
can only warn. Thresholds are starting values, to be tuned on the real test photos (ml/evaluate.py).
"""

import logging
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageStat

from ..schemas.physical import DETAIL_VIEW, PhotoQuality

log = logging.getLogger(__name__)
MODELS_DIR = Path(__file__).resolve().parents[2] / "models"

# Sharpness model (must match ml/blur_common.py)
BLUR_CLASSES = ["none", "defocus", "motion"]  # model classes: sharp, defocus, motion
WORK_SIDE, CROP = 640, 224
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
SHARP_PASS, SHARP_RETAKE = 0.6, 0.3  # P(sharp): ≥ pass, < retake, between = warn
# Rule tested on 70 real photos (testing/sharpness-test.xlsx): the average of the five crops decides a retake, but
# any one crop below SHARP_PASS warns. Real blurry photos are often blurry only on the device while the background
# is sharp, and the average alone missed them (16/40 caught). This rule caught 26/40 with no sharp photo retaken;
# those numbers were measured on the same photos the rule was chosen on, so they need a new photo set to confirm.

# Device detector (COCO class ids)
DETECTOR_SIDE = 640
DEVICE_LABELS = {"mobile": {77}, "laptop": {73, 72, 76}}  # cell phone; laptop, tv (screen), keyboard
PERSON = 1
MIN_SCORE = 0.5
# Big, flat face views: a heavily cracked screen or back often scores 0.3–0.5, so these accept a lower score.
FACE_VIEWS = {"mobile": {"front", "back"}, "laptop": {"screen", "keyboard", "lid"}}
FACE_MIN_SCORE = 0.3
# Edge views are skipped: COCO sees a phone edge as a knife, remote or scissors, and a thin edge fills little of
# the frame and is held by hand, so the fill and cover rules would give false warnings. Sharpness still runs.
EDGE_VIEWS = {"mobile": {"left", "right", "top", "bottom"}, "laptop": {"left", "right"}}
NOT_FOUND_TIP = "For a clearer check, place the device on a plain, single-colour surface."
FILL_RETAKE, FILL_WARN = 0.15, 0.4  # device share of the frame
EDGE_MARGIN = 0.02  # a box this close to the frame edge counts as cut off
# Share of the device that looks covered (outline dent or hand) that warns; a hand this large asks for a retake.
# An open laptop seen from the side is L-shaped, not convex, so it gets a higher warning level.
COVER_WARN = {"mobile": 0.15, "laptop": 0.25}
COVER_RETAKE = 0.3

EDGE_STDDEV_WARN = 6.0  # fallback heuristic only


@lru_cache
def _session(name: str):
    path = MODELS_DIR / name
    if not path.exists():
        return None
    try:
        import onnxruntime as ort

        return ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    except Exception as exc:  # noqa: BLE001 - a broken model must not break uploads
        log.warning("Could not load %s: %s", name, exc)
        return None


def _crops(image: Image.Image) -> np.ndarray:
    w, h = image.size
    scale = WORK_SIDE / max(w, h)
    if scale < 1:
        image = image.resize((round(w * scale), round(h * scale)), Image.BILINEAR)
    w, h = image.size
    if min(w, h) < CROP:
        canvas = Image.new("RGB", (max(w, CROP), max(h, CROP)), (128, 128, 128))
        canvas.paste(image, (0, 0))
        image, (w, h) = canvas, canvas.size
    cx, cy = (w - CROP) // 2, (h - CROP) // 2
    points = [(cx, cy), (cx // 2, cy // 2), (cx + (w - CROP - cx) // 2, cy // 2),
              (cx // 2, cy + (h - CROP - cy) // 2), (cx + (w - CROP - cx) // 2, cy + (h - CROP - cy) // 2)]
    arrays = [((np.asarray(image.crop((x, y, x + CROP, y + CROP)), dtype=np.float32) / 255.0 - MEAN) / STD).transpose(2, 0, 1)
              for x, y in points]
    return np.stack(arrays)


def sharpness(image: Image.Image, session) -> tuple[float, float, str]:
    """Returns (average P(sharp) over the five crops, lowest P(sharp) of any crop, blur type)."""
    logits = session.run(None, {"input": _crops(image)})[0]
    p = np.exp(logits - logits.max(1, keepdims=True))
    p = p / p.sum(1, keepdims=True)
    mean, worst = p.mean(0), p[int(p[:, 0].argmin())]
    # The blur type is the more likely of the two blur classes in the blurriest crop, used for advice.
    return float(mean[0]), float(worst[0]), BLUR_CLASSES[1 + int(worst[1:].argmax())]


def framing(image: Image.Image, device_type: str, session, min_score: float = MIN_SCORE) -> dict:
    small = image.copy()
    small.thumbnail((DETECTOR_SIDE, DETECTOR_SIDE))
    w, h = small.size
    boxes, labels, scores, masks = session.run(None, {"image": np.asarray(small, dtype=np.float32).transpose(2, 0, 1) / 255.0})
    wanted = DEVICE_LABELS.get(device_type, DEVICE_LABELS["mobile"] | DEVICE_LABELS["laptop"])
    devices = [i for i, (lbl, sc) in enumerate(zip(labels, scores)) if int(lbl) in wanted and sc >= min_score]
    if not devices:
        return {"device_found": False}
    best = max(devices, key=lambda i: (boxes[i][2] - boxes[i][0]) * (boxes[i][3] - boxes[i][1]) * scores[i])
    x0, y0, x1, y1 = boxes[best]
    box_area = max((x1 - x0) * (y1 - y0), 1.0)
    cut = x0 <= EDGE_MARGIN * w or y0 <= EDGE_MARGIN * h or x1 >= (1 - EDGE_MARGIN) * w or y1 >= (1 - EDGE_MARGIN) * h
    xi0, yi0, xi1, yi1 = int(x0), int(y0), int(np.ceil(x1)), int(np.ceil(y1))
    device_mask = masks[best, 0] > 0.5
    # A phone or laptop is convex, at any angle, so something covering it leaves a dent: compare the mask with its
    # convex hull. A hand (COCO "person") mask over the device box is counted separately.
    dent = 1.0 - solidity(device_mask)
    hand = 0.0
    for i, (lbl, sc) in enumerate(zip(labels, scores)):
        if int(lbl) == PERSON and sc >= MIN_SCORE:
            hand = max(hand, float((masks[i, 0, yi0:yi1, xi0:xi1] > 0.5).mean()))
    return {"device_found": True, "fill_ratio": float(box_area / (w * h)), "cut_off": bool(cut),
            "covered_ratio": float(min(1.0, max(dent, hand))), "hand_ratio": hand}


def solidity(mask: np.ndarray) -> float:
    """Mask area / convex hull area (1.0 = no dents)."""
    ys, xs = np.nonzero(mask)
    if len(xs) < 3:
        return 1.0
    # Hull of the leftmost and rightmost pixel of every row is the hull of the whole mask.
    rows = {}
    for y, x in zip(ys, xs):
        lo, hi = rows.get(y, (x, x))
        rows[y] = (min(lo, x), max(hi, x))
    pts = sorted({(x, y) for y, (lo, hi) in rows.items() for x in (lo, hi + 1)} | {(x, y + 1) for y, (lo, hi) in rows.items() for x in (lo, hi + 1)})

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hull = lower[:-1] + upper[:-1]
    area = 0.5 * abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(hull, hull[1:] + hull[:1])))
    return float(min(1.0, mask.sum() / area)) if area else 1.0


def assess(image: Image.Image, view: str, device_type: str | None, use_models: bool = True) -> PhotoQuality:
    """image: RGB, already rotated by EXIF."""
    reasons_retake, reasons_warn, checked, tips = [], [], [], []
    result: dict = {}
    blur_session = _session("blur.onnx") if use_models else None
    if blur_session is not None:
        sharp, worst, kind = sharpness(image, blur_session)
        result.update(sharpness=round(sharp, 3), blur_type=kind if worst < SHARP_PASS else "none")
        checked.append("sharpness model")
        how = ("Hold the camera and the device steady, and use more light."
               if kind == "motion" else "Tap the device on screen to focus, and keep at least 10 to 15 cm away.")
        if sharp < SHARP_RETAKE:
            reasons_retake.append(f"The photo is too blurry to inspect ({'motion blur' if kind == 'motion' else 'out of focus'}). {how}")
        elif sharp < SHARP_PASS:
            reasons_warn.append(f"The photo may be slightly blurry. {how}")
        elif worst < SHARP_PASS:
            # Sharp overall but blurry somewhere: often the device itself while the background is in focus.
            reasons_warn.append(f"Part of the photo looks blurry. Check the device itself is in focus. {how}")
    else:
        gray = image.convert("L")
        gray.thumbnail((512, 512))
        if ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).stddev[0] < EDGE_STDDEV_WARN:
            reasons_warn.append("The photo may be blurry. If details are hard to see, retake it.")
        checked.append("edge heuristic")

    skip_framing = view == DETAIL_VIEW or view in EDGE_VIEWS.get(device_type or "", set())
    detector = _session("device_detector.onnx") if use_models and not skip_framing and device_type else None
    if detector is not None:
        min_score = FACE_MIN_SCORE if view in FACE_VIEWS.get(device_type, set()) else MIN_SCORE
        f = framing(image, device_type, detector, min_score)
        result.update(f)
        checked.append("device detector")
        if not f["device_found"]:
            # Cracked devices, busy backgrounds and unusual angles are often missed. The detector only helps with
            # framing, so this is a tip: it does not change the verdict and is not sent to the AI as a photo note.
            tips.append(NOT_FOUND_TIP)
        else:
            if f["fill_ratio"] < FILL_RETAKE:
                reasons_retake.append("The device is too small in the photo. Move closer so it fills most of the frame.")
            elif f["fill_ratio"] < FILL_WARN:
                reasons_warn.append("The device is small in the photo. Move closer so details are visible.")
            if f["cut_off"]:
                reasons_warn.append("Part of the device may be cut off at the edge. Keep the whole device in the frame.")
            # Only a detected hand can force a retake; a dent in the device outline is a softer signal.
            if f["hand_ratio"] >= COVER_RETAKE:
                reasons_retake.append("Part of the device is covered by a hand. Put the device down and retake the photo.")
            elif f["covered_ratio"] >= COVER_WARN.get(device_type, 0.25):
                reasons_warn.append("Something may cover part of the device. Check nothing hides the surface.")

    verdict = "retake" if reasons_retake else "warn" if reasons_warn else "pass"
    result.pop("hand_ratio", None)
    return PhotoQuality(verdict=verdict, reasons=reasons_retake + reasons_warn, tips=tips, checked_with=checked,
                        **{k: (round(v, 3) if isinstance(v, float) else v) for k, v in result.items()})
