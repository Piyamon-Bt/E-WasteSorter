"""Local photo-quality checks with fake ONNX sessions: sharpness bands, framing and cover rules."""

import io

import numpy as np
import pytest
from conftest import photo_bytes
from PIL import Image, ImageFilter

from app.services import photo_quality as pq


class FakeBlur:
    def __init__(self, probs, crops=None):  # probabilities for sharp, defocus, motion; or one row per crop
        self.logits = np.log(np.array(crops or [probs] * 5, dtype=np.float32))

    def run(self, _outputs, feeds):
        assert feeds["input"].shape == (5, 3, 224, 224)
        return [self.logits]


class FakeDetector:
    def __init__(self, detections):  # (label, score, box as fractions, mask fill of its box)
        self.detections = detections

    def run(self, _outputs, feeds):
        _, h, w = feeds["image"].shape
        boxes, labels, scores, masks = [], [], [], []
        for label, score, (fx0, fy0, fx1, fy1), fill in self.detections:
            x0, y0, x1, y1 = fx0 * w, fy0 * h, fx1 * w, fy1 * h
            mask = np.zeros((1, h, w), dtype=np.float32)
            rows = int(y0 + (y1 - y0) * fill)
            mask[0, int(y0):rows, int(x0):int(x1)] = 1
            boxes.append([x0, y0, x1, y1]), labels.append(label), scores.append(score), masks.append(mask)
        return [np.array(boxes, dtype=np.float32).reshape(-1, 4), np.array(labels), np.array(scores, dtype=np.float32),
                np.array(masks, dtype=np.float32).reshape(-1, 1, h, w)]


@pytest.fixture
def sessions(monkeypatch):
    def install(blur=None, detector=None):
        monkeypatch.setattr(pq, "_session", lambda name: {"blur.onnx": blur, "device_detector.onnx": detector}[name])
    return install


IMAGE = Image.new("RGB", (800, 600), (120, 130, 140))
PHONE_WELL_FRAMED = (77, 0.95, (0.2, 0.1, 0.8, 0.9), 0.95)


def test_sharp_and_well_framed_photo_passes(sessions):
    sessions(FakeBlur([0.9, 0.05, 0.05]), FakeDetector([PHONE_WELL_FRAMED]))
    q = pq.assess(IMAGE, "front", "mobile")
    assert q.verdict == "pass" and q.blur_type == "none" and q.device_found
    assert q.checked_with == ["sharpness model", "device detector"]


def test_motion_blur_asks_for_a_retake_with_specific_advice(sessions):
    sessions(FakeBlur([0.1, 0.2, 0.7]), FakeDetector([PHONE_WELL_FRAMED]))
    q = pq.assess(IMAGE, "front", "mobile")
    assert q.verdict == "retake" and q.blur_type == "motion"
    assert "steady" in q.reasons[0]


def test_borderline_sharpness_only_warns(sessions):
    sessions(FakeBlur([0.45, 0.45, 0.1]), FakeDetector([PHONE_WELL_FRAMED]))
    q = pq.assess(IMAGE, "front", "mobile")
    assert q.verdict == "warn" and q.blur_type == "defocus" and "focus" in q.reasons[0]


def test_one_blurry_crop_warns_even_when_the_average_is_sharp(sessions):
    # The background is sharp in four crops; the device in the centre crop is out of focus.
    crops = [[0.2, 0.75, 0.05]] + [[0.99, 0.005, 0.005]] * 4
    sessions(FakeBlur(None, crops), FakeDetector([PHONE_WELL_FRAMED]))
    q = pq.assess(IMAGE, "front", "mobile")
    assert q.sharpness >= pq.SHARP_PASS and q.verdict == "warn" and q.blur_type == "defocus"
    assert "Part of the photo" in q.reasons[0]


def test_one_blurry_crop_never_forces_a_retake(sessions):
    crops = [[0.01, 0.01, 0.98]] + [[0.99, 0.005, 0.005]] * 4
    sessions(FakeBlur(None, crops), FakeDetector([PHONE_WELL_FRAMED]))
    assert pq.assess(IMAGE, "front", "mobile").verdict == "warn"


def test_tiny_device_is_retaken_and_small_device_warned(sessions):
    sessions(FakeBlur([0.9, 0.05, 0.05]), FakeDetector([(77, 0.9, (0.45, 0.45, 0.6, 0.6), 0.95)]))
    assert pq.assess(IMAGE, "front", "mobile").verdict == "retake"
    sessions(FakeBlur([0.9, 0.05, 0.05]), FakeDetector([(77, 0.9, (0.3, 0.2, 0.7, 0.8), 0.95)]))
    q = pq.assess(IMAGE, "front", "mobile")
    assert q.verdict == "warn" and "small" in q.reasons[0]


def test_hand_over_the_device_is_detected(sessions):
    hand = (1, 0.9, (0.2, 0.1, 0.8, 0.9), 0.5)  # a person mask over half of the device box
    sessions(FakeBlur([0.9, 0.05, 0.05]), FakeDetector([PHONE_WELL_FRAMED, hand]))
    q = pq.assess(IMAGE, "front", "mobile")
    assert q.verdict == "retake" and q.covered_ratio >= pq.COVER_RETAKE and "covered" in q.reasons[0]


def test_rotated_device_is_not_mistaken_for_covered():
    mask = np.zeros((200, 200), dtype=bool)
    yy, xx = np.mgrid[0:200, 0:200]
    mask[(abs((xx - 100) + (yy - 100)) < 60) & (abs((xx - 100) - (yy - 100)) < 30)] = True  # a rectangle at 45°
    assert pq.solidity(mask) > 0.95
    notched = mask.copy()
    notched[:100, :100] = False  # a corner hidden
    assert pq.solidity(notched) < 0.85


def test_device_cut_off_at_the_edge_warns(sessions):
    sessions(FakeBlur([0.9, 0.05, 0.05]), FakeDetector([(77, 0.9, (0.0, 0.1, 0.7, 0.9), 0.95)]))
    q = pq.assess(IMAGE, "front", "mobile")
    assert q.cut_off and q.verdict == "warn"


def test_device_not_found_is_only_a_tip(sessions):
    sessions(FakeBlur([0.9, 0.05, 0.05]), FakeDetector([(62, 0.9, (0.2, 0.2, 0.8, 0.8), 1.0)]))  # a chair
    q = pq.assess(IMAGE, "underside", "laptop")
    assert q.verdict == "pass" and q.device_found is False and q.reasons == [] and q.tips == [pq.NOT_FOUND_TIP]


def test_cracked_front_with_a_low_score_is_still_found(sessions):
    cracked = (77, 0.37, (0.2, 0.1, 0.8, 0.9), 0.95)  # a heavily cracked screen on a busy background
    sessions(FakeBlur([0.9, 0.05, 0.05]), FakeDetector([cracked]))
    assert pq.assess(IMAGE, "front", "mobile").device_found
    # Other views keep the stricter score.
    assert pq.assess(IMAGE, "underside", "laptop").device_found is False


@pytest.mark.parametrize("device_type,view", [("mobile", "left"), ("mobile", "bottom"), ("laptop", "right")])
def test_edge_photos_skip_framing(sessions, device_type, view):
    knife = (49, 0.67, (0.0, 0.4, 1.0, 0.6), 1.0)  # how the detector sees a phone edge
    sessions(FakeBlur([0.9, 0.05, 0.05]), FakeDetector([knife, (1, 0.95, (0.0, 0.3, 0.4, 0.7), 1.0)]))
    q = pq.assess(IMAGE, view, device_type)
    assert q.verdict == "pass" and q.tips == [] and q.checked_with == ["sharpness model"]


def test_detail_photos_skip_framing(sessions):
    sessions(FakeBlur([0.9, 0.05, 0.05]), FakeDetector([]))
    q = pq.assess(IMAGE, "detail", "mobile")
    assert q.verdict == "pass" and "device detector" not in q.checked_with


def test_missing_models_fall_back_to_the_heuristic(sessions):
    sessions(None, None)
    q = pq.assess(IMAGE.filter(ImageFilter.GaussianBlur(8)), "front", "mobile")
    assert q.checked_with == ["edge heuristic"] and q.verdict != "retake"  # the heuristic can only warn


def test_check_endpoint_reports_quality_without_calling_providers(client, sessions):
    sessions(FakeBlur([0.1, 0.8, 0.1]), FakeDetector([PHONE_WELL_FRAMED]))
    from app.config import get_settings

    get_settings().photo_quality_models = True
    r = client.post("/api/photos/check", data={"view": "front", "device_type": "mobile"},
                    files={"file": ("a.jpg", photo_bytes(), "image/jpeg")})
    body = r.json()
    assert r.status_code == 200 and body["quality"] is None
    assert body["issues"][0]["blocking"] and "out of focus" in body["issues"][0]["problem"]


def test_preprocessing_matches_the_training_code():
    import sys
    from pathlib import Path

    ml = Path(__file__).resolve().parents[2] / "ml"
    if not (ml / "blur_common.py").exists():
        pytest.skip("ml/ folder not present")
    sys.path.insert(0, str(ml))
    import blur_common

    image = Image.open(io.BytesIO(photo_bytes(size=(1200, 900))))
    expected = np.stack([blur_common.to_array(c) for c in blur_common.five_crops(blur_common.to_work_size(image))])
    assert np.allclose(pq._crops(image), expected)
