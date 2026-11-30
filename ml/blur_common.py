"""Shared preprocessing for the photo sharpness model. The backend (backend/app/services/photo_quality.py)
repeats exactly these steps with numpy, so training and inference see the same pixels."""

import numpy as np
from PIL import Image

CLASSES = ["sharp", "defocus", "motion"]
WORK_SIDE = 640  # longest side the photo is resized to before cropping
CROP = 224
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def to_work_size(image: Image.Image) -> Image.Image:
    image = image.convert("RGB")
    w, h = image.size
    scale = WORK_SIDE / max(w, h)
    if scale < 1:
        image = image.resize((round(w * scale), round(h * scale)), Image.BILINEAR)
    return image


def five_crops(image: Image.Image) -> list[Image.Image]:
    """Centre plus four crops halfway to each corner. Small photos are padded up to the crop size."""
    w, h = image.size
    if min(w, h) < CROP:
        canvas = Image.new("RGB", (max(w, CROP), max(h, CROP)), (128, 128, 128))
        canvas.paste(image, (0, 0))
        image, (w, h) = canvas, canvas.size
    cx, cy = (w - CROP) // 2, (h - CROP) // 2
    points = [(cx, cy), (cx // 2, cy // 2), (cx + (w - CROP - cx) // 2, cy // 2),
              (cx // 2, cy + (h - CROP - cy) // 2), (cx + (w - CROP - cx) // 2, cy + (h - CROP - cy) // 2)]
    return [image.crop((x, y, x + CROP, y + CROP)) for x, y in points]


def to_array(crop: Image.Image) -> np.ndarray:
    a = (np.asarray(crop, dtype=np.float32) / 255.0 - MEAN) / STD
    return a.transpose(2, 0, 1)  # CHW
