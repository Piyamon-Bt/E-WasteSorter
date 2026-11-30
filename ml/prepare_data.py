"""Selects sharp source photos from the project dataset for synthetic-blur training.

Rules:
- Only laptop and mobile photos, at least MIN_SIDE px on the shortest side (the 150×150 thumbnails are excluded).
- Known augmented copies are excluded.
- Photos that already look soft (low Laplacian variance) are excluded, so "sharp" really is sharp.
- Split by source_group_id, so near-duplicates never end up in both train and validation.

Usage: ml/.venv/bin/python ml/prepare_data.py
Writes ml/data/manifest.json.
"""

import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "dataset"
OUT = Path(__file__).resolve().parent / "data" / "manifest.json"
MIN_SIDE = 480
KEEP_SHARPEST = 0.7  # drop the softest 30%
VAL_SHARE = 0.15
CATEGORIES = {"laptop", "mobile"}


def sharpness(path: Path) -> float:
    image = Image.open(path).convert("L")
    image.thumbnail((640, 640))
    lap = np.asarray(image.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], 1, 128)), dtype=np.float32)
    return float(lap.var())


def main():
    rows = []
    for line in open(DATASET / "cleaned_images.jsonl", encoding="utf-8"):
        d = json.loads(line)
        w, h = d["size"]
        if d["category_from_source"] not in CATEGORIES or min(w, h) < MIN_SIDE or d["all_copies_known_augmented"]:
            continue
        path = DATASET / d["image_path"]
        if path.exists():
            rows.append({"path": str(path.relative_to(ROOT)), "group": d["source_group_id"], "category": d["category_from_source"]})
    for r in rows:
        r["sharpness"] = sharpness(ROOT / r["path"])
    rows.sort(key=lambda r: r["sharpness"], reverse=True)
    rows = rows[: int(len(rows) * KEEP_SHARPEST)]

    groups = sorted({r["group"] for r in rows})
    random.Random(42).shuffle(groups)
    val_groups = set(groups[: int(len(groups) * VAL_SHARE)])
    split = {"train": [r for r in rows if r["group"] not in val_groups], "val": [r for r in rows if r["group"] in val_groups]}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(split, indent=1))
    print(f"train {len(split['train'])}, val {len(split['val'])} sharp source photos → {OUT}")


if __name__ == "__main__":
    main()
