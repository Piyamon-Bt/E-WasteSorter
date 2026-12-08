"""Checks whether the sharpness model sorts a mixed folder of photos correctly, using an answer key.

Folder: ml/test_photos/sharpness_classify/ with the photos and labels.csv (columns: file,label; label is
sharp, defocus or motion). The photos are mixed in one folder; only labels.csv says which is which.

Each photo is run through the backend's own code (app.services.photo_quality), so the result is exactly
what the app would do:
- model class: the model's top class for the whole photo (sharp / defocus / motion)
- app verdict: pass / warn / retake under the app's rule (average for retake, blurriest crop for warn)

Usage (backend venv, from the repo root):
    backend/.venv/bin/python ml/classify_test.py [folder]
Writes ml/out/sharpness_classify_results.csv and prints a summary.
"""

import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import numpy as np  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402

from app.services import photo_quality as pq  # noqa: E402

CLASSES = ["sharp", "defocus", "motion"]


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "ml" / "test_photos" / "sharpness_classify"
    labels = {r["file"]: r["label"].strip() for r in csv.DictReader(open(folder / "labels.csv"))}
    session = pq._session("blur.onnx")
    if session is None:
        sys.exit("backend/models/blur.onnx not found")
    try:
        from pillow_heif import register_heif_opener

        register_heif_opener()
    except ImportError:
        pass

    rows = []
    for name, label in sorted(labels.items()):
        image = ImageOps.exif_transpose(Image.open(folder / name)).convert("RGB")
        logits = session.run(None, {"input": pq._crops(image)})[0]
        p = np.exp(logits - logits.max(1, keepdims=True))
        p = (p / p.sum(1, keepdims=True)).mean(0)
        model_class = CLASSES[int(p.argmax())]
        mean, worst, _ = pq.sharpness(image, session)
        verdict = "retake" if mean < pq.SHARP_RETAKE else "warn" if min(mean, worst) < pq.SHARP_PASS else "pass"
        app_correct = (verdict == "pass") == (label == "sharp")
        rows.append({"file": name, "label": label, "model_class": model_class, "class_correct": model_class == label,
                     "p_sharp_avg": round(mean, 3), "p_sharp_worst_crop": round(worst, 3), "app_verdict": verdict,
                     "app_correct": app_correct})

    out = ROOT / "ml" / "out" / "sharpness_classify_results.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    print(f"{len(rows)} photos from {folder}")
    print("\nModel class (what the model thinks the photo is):")
    present = [c for c in CLASSES if any(r["label"] == c for r in rows)]
    print("  real \\ model  " + "  ".join(f"{c:>8s}" for c in CLASSES))
    for real in present:
        c = Counter(r["model_class"] for r in rows if r["label"] == real)
        print(f"  {real:13s}" + "  ".join(f"{c[k]:8d}" for k in CLASSES))
    n_ok = sum(r["class_correct"] for r in rows)
    print(f"  exact class correct: {n_ok}/{len(rows)}")
    print("\nApp verdict (what the user sees):")
    for real in present:
        c = Counter(r["app_verdict"] for r in rows if r["label"] == real)
        print(f"  {real:8s} pass {c['pass']:3d}  warn {c['warn']:3d}  retake {c['retake']:3d}")
    blurry = [r for r in rows if r["label"] != "sharp"]
    sharp = [r for r in rows if r["label"] == "sharp"]
    if blurry:
        print(f"  blurry caught (warn or retake): {sum(r['app_verdict'] != 'pass' for r in blurry)}/{len(blurry)}")
    if sharp:
        print(f"  sharp wrongly flagged: {sum(r['app_verdict'] != 'pass' for r in sharp)}/{len(sharp)}"
              f" (retake {sum(r['app_verdict'] == 'retake' for r in sharp)})")
    print("\nWrong ones:")
    for r in rows:
        if not r["app_correct"] or not r["class_correct"]:
            print(f"  {r['file']}: real {r['label']}, model {r['model_class']}, app {r['app_verdict']}"
                  f" (avg {r['p_sharp_avg']:.0%}, worst crop {r['p_sharp_worst_crop']:.0%})")
    print(f"\nPer-photo results: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
