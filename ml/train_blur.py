"""Trains the photo sharpness classifier: sharp / defocus blur / motion blur.

Each sharp source photo is shown in three versions per epoch: unchanged, with a defocus (disk) kernel and with
a linear motion kernel, at random strengths. Both blur types are used because models trained on defocus alone
transfer poorly to motion blur. Mild-blur cases are labelled "sharp" so the model learns the threshold where
details are still inspectable.

Usage: ml/.venv/bin/python ml/train_blur.py [--epochs 8]
Writes ml/out/blur.pt and ml/out/train_log.json.
"""

import argparse
import json
import math
import random
from io import BytesIO
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageFilter
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

from blur_common import CLASSES, CROP, to_array, to_work_size

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "out"


def disk_kernel(radius: float) -> np.ndarray:
    r = math.ceil(radius)
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    k = (x ** 2 + y ** 2 <= radius ** 2).astype(np.float32)
    return k / k.sum()


def motion_kernel(length: int, angle: float) -> np.ndarray:
    size = length if length % 2 else length + 1
    k = Image.new("L", (size * 4, size * 4), 0)
    from PIL import ImageDraw

    c = size * 2
    dx, dy = math.cos(angle) * length * 2, math.sin(angle) * length * 2
    ImageDraw.Draw(k).line([(c - dx, c - dy), (c + dx, c + dy)], fill=255, width=4)
    k = np.asarray(k.resize((size, size), Image.BILINEAR), dtype=np.float32)
    return k / k.sum()


def convolve(image: Image.Image, kernel: np.ndarray) -> Image.Image:
    a = torch.from_numpy(np.asarray(image, dtype=np.float32)).permute(2, 0, 1).unsqueeze(1)
    k = torch.from_numpy(kernel)[None, None]
    pad = kernel.shape[0] // 2
    out = nn.functional.conv2d(nn.functional.pad(a, (pad, pad, pad, pad), mode="replicate"), k)
    return Image.fromarray(out.squeeze(1).permute(1, 2, 0).clamp(0, 255).byte().numpy())


def jpeg(image: Image.Image, rng: random.Random) -> Image.Image:
    buf = BytesIO()
    image.save(buf, "JPEG", quality=rng.randint(60, 95))
    return Image.open(BytesIO(buf.getvalue())).convert("RGB")


def degrade(image: Image.Image, label: int, rng: random.Random) -> Image.Image:
    if label == 0 and rng.random() < 0.3:  # just-noticeable softness is still "sharp"
        image = image.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 0.8)))
    elif label == 1:
        image = convolve(image, disk_kernel(rng.uniform(2.5, 9)))
    elif label == 2:
        image = convolve(image, motion_kernel(rng.randint(7, 25), rng.uniform(0, math.pi)))
    if rng.random() < 0.3:  # sensor-like noise
        a = np.asarray(image, dtype=np.float32) + np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, rng.uniform(2, 6), (image.size[1], image.size[0], 3))
        image = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return jpeg(image, rng)


class BlurSet(Dataset):
    def __init__(self, paths: list[str], train: bool, seed: int = 0):
        self.items = [(p, label) for p in paths for label in range(len(CLASSES))]
        self.train, self.seed, self.epoch = train, seed, 0

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        path, label = self.items[i]
        rng = random.Random(hash((self.seed, i, self.epoch if self.train else 0)))
        image = to_work_size(Image.open(ROOT / path))
        if self.train and rng.random() < 0.5:
            image = image.transpose(Image.FLIP_LEFT_RIGHT)
        # Blur at working size, then crop: the same scale the backend sees.
        image = degrade(image, label, rng)
        w, h = image.size
        if min(w, h) < CROP:
            image = image.resize((max(w, CROP), max(h, CROP)))
            w, h = image.size
        x, y = (rng.randint(0, w - CROP), rng.randint(0, h - CROP)) if self.train else ((w - CROP) // 2, (h - CROP) // 2)
        return torch.from_numpy(to_array(image.crop((x, y, x + CROP, y + CROP)))), label


def build_model() -> nn.Module:
    model = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.IMAGENET1K_V1)
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, len(CLASSES))
    return model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--batch", type=int, default=48)
    args = ap.parse_args()
    manifest = json.loads((HERE / "data" / "manifest.json").read_text())
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    torch.manual_seed(0)
    train = BlurSet([r["path"] for r in manifest["train"]], train=True)
    val = BlurSet([r["path"] for r in manifest["val"]], train=False)
    train_dl = DataLoader(train, batch_size=args.batch, shuffle=True, num_workers=4, persistent_workers=True)
    val_dl = DataLoader(val, batch_size=args.batch, num_workers=4)
    model = build_model().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, args.epochs)
    loss_fn = nn.CrossEntropyLoss()
    log, best = [], 0.0
    OUT.mkdir(exist_ok=True)
    for epoch in range(args.epochs):
        train.epoch = epoch
        model.train()
        total = 0.0
        for x, y in train_dl:
            x, y = x.to(device), y.to(device)
            opt.zero_grad()
            loss = loss_fn(model(x), y)
            loss.backward()
            opt.step()
            total += loss.item() * len(y)
        sched.step()
        model.eval()
        correct = n = 0
        with torch.no_grad():
            for x, y in val_dl:
                pred = model(x.to(device)).argmax(1).cpu()
                correct += (pred == y).sum().item()
                n += len(y)
        acc = correct / n
        log.append({"epoch": epoch + 1, "train_loss": total / len(train), "val_acc_synthetic": acc})
        print(json.dumps(log[-1]), flush=True)
        if acc >= best:
            best = acc
            torch.save(model.state_dict(), OUT / "blur.pt")
    (OUT / "train_log.json").write_text(json.dumps({"classes": CLASSES, "epochs": log, "best_val_acc_synthetic": best}, indent=1))


if __name__ == "__main__":
    main()
