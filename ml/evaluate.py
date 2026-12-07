"""Evaluates the exported sharpness model exactly as the backend runs it (ONNX, five crops).

Real test photos (the numbers to report): put them in
    ml/test_photos/sharp/    ml/test_photos/defocus/    ml/test_photos/motion/
Never use these photos for training.

Without that folder it falls back to the synthetic validation set and says so: synthetic numbers are
only a sanity check and overstate real-world accuracy.

Usage: ml/.venv/bin/python ml/evaluate.py
Writes ml/out/eval_real.json or ml/out/eval_synthetic.json.
"""

import json
import random
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from blur_common import CLASSES, five_crops, to_array, to_work_size

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / "backend" / "models" / "blur.onnx"
REAL = HERE / "test_photos"
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


def predict(session, image: Image.Image) -> np.ndarray:
    crops = np.stack([to_array(c) for c in five_crops(to_work_size(image))])
    logits = session.run(None, {"input": crops})[0]
    p = np.exp(logits - logits.max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    return p.mean(0)


def report(y_true, y_pred, probs_sharp, source):
    n = len(CLASSES)
    cm = np.zeros((n, n), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1
    per_class = {}
    for i, c in enumerate(CLASSES):
        tp = cm[i, i]
        prec = tp / cm[:, i].sum() if cm[:, i].sum() else 0.0
        rec = tp / cm[i, :].sum() if cm[i, :].sum() else 0.0
        per_class[c] = {"precision": round(float(prec), 3), "recall": round(float(rec), 3), "support": int(cm[i, :].sum())}
    # The decision the app makes: is the photo usable (sharp) or should it be retaken (any blur)?
    usable_true = np.array(y_true) == 0
    usable_pred = np.array(y_pred) == 0
    binary = {
        "accuracy": round(float((usable_true == usable_pred).mean()), 3),
        "blurry_caught": round(float((~usable_pred[~usable_true]).mean()), 3) if (~usable_true).any() else None,
        "sharp_wrongly_rejected": round(float((~usable_pred[usable_true]).mean()), 3) if usable_true.any() else None,
    }
    out = {"source": source, "n": len(y_true), "classes": CLASSES, "confusion_matrix": cm.tolist(),
           "accuracy_3class": round(float(np.trace(cm) / cm.sum()), 3), "per_class": per_class, "usable_vs_retake": binary}
    print(json.dumps(out, indent=1))
    return out


def main():
    from pillow_heif import register_heif_opener

    register_heif_opener()
    session = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    y_true, y_pred, sharp = [], [], []
    if REAL.exists() and any(REAL.rglob("*")):
        source = "real test photos"
        for label, c in enumerate(CLASSES):
            for path in sorted((REAL / c).glob("*")):
                if path.suffix.lower() in EXTS:
                    p = predict(session, ImageOps.exif_transpose(Image.open(path)))
                    y_true.append(label), y_pred.append(int(p.argmax())), sharp.append(float(p[0]))
        name = "eval_real.json"
    else:
        print("No ml/test_photos folder: evaluating on the SYNTHETIC validation set (sanity check only).", file=sys.stderr)
        from train_blur import ROOT, degrade

        source = "synthetic validation set (sanity check, overstates real accuracy)"
        manifest = json.loads((HERE / "data" / "manifest.json").read_text())
        rng = random.Random(7)
        for row in manifest["val"]:
            for label in range(len(CLASSES)):
                image = degrade(to_work_size(Image.open(ROOT / row["path"])), label, rng)
                p = predict(session, image)
                y_true.append(label), y_pred.append(int(p.argmax())), sharp.append(float(p[0]))
        name = "eval_synthetic.json"
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / name).write_text(json.dumps(report(y_true, y_pred, sharp, source), indent=1))


if __name__ == "__main__":
    main()
