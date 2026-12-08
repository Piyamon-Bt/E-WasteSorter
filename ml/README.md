# Photo quality models

Two local models check each photo as soon as it is added, so blurry or badly framed photos are retaken before the AI sees them (fewer "Not assessable" results). Both run in the backend with `onnxruntime`. They are free: no API call.

| Model | What it does | Training |
|---|---|---|
| `backend/models/blur.onnx` | MobileNetV3-Small, 3 classes: sharp / defocus blur / motion blur. Five crops per photo: the average decides a retake, the blurriest crop can warn. | **Trained here** (`train_blur.py`) |
| `backend/models/device_detector.onnx` | torchvision Mask R-CNN with COCO weights. Finds the phone or laptop. The app uses its box and mask to measure fill ratio, cut-off edges and covered area. Minimum score 0.5, or 0.3 on face views (phone front/back, laptop screen/keyboard/lid); edge views skip it. | None: pretrained weights, used as is |

## Setup (training only; the backend needs only `onnxruntime`)

```bash
python3 -m venv ml/.venv
ml/.venv/bin/pip install torch==2.5.1 torchvision==0.20.1 onnx==1.17.0 onnxruntime==1.20.1 pillow-heif==1.8.1 "numpy<2"
```

On macOS with the python.org installer, the weight downloads may fail with an SSL error. If so, download the weights with `curl` into `~/.cache/torch/hub/checkpoints/`:

- `https://download.pytorch.org/models/mobilenet_v3_small-047dcff4.pth`
- `https://download.pytorch.org/models/maskrcnn_resnet50_fpn_coco-bf2d0c1e.pth`

## Steps

```bash
ml/.venv/bin/python ml/prepare_data.py          # pick sharp laptop/mobile photos from dataset/ (≥480 px, not augmented)
ml/.venv/bin/python ml/train_blur.py --epochs 8 # ~1 h on an Apple M4 (MPS)
ml/.venv/bin/python ml/export_onnx.py blur      # → backend/models/blur.onnx (~6 MB, committed)
ml/.venv/bin/python ml/export_onnx.py detector  # → backend/models/device_detector.onnx (178 MB, git-ignored)
ml/.venv/bin/python ml/evaluate.py              # metrics, see below
```

Restart the backend after exporting. Without model files, the backend falls back to the old edge heuristic, which can only warn.

## Training data

Blur is **synthetic**. Each sharp source photo is used three times per epoch:

1. Unchanged.
2. With a disk (defocus) kernel, radius 2.5–9 px.
3. With a linear motion kernel, length 7–25 px, at any angle.

All blur is applied at the 640 px working size the backend uses. Noise and JPEG compression are added at random. Both blur types are used because models trained on defocus alone transfer poorly to motion blur (Vasiljevic et al., arXiv:1611.05760). Training on synthetically blurred photos is an accepted approach (e.g. arXiv:1908.10638).

Source photos are selected as follows:

- Laptop and mobile photos from `dataset/`.
- At least 480 px on the shortest side. This excludes the 150×150 thumbnails, see `audit/AUDIT_2026-10-27_TH.md`.
- Known augmented copies are excluded, and so is the softest 30%.
- The split is by `source_group_id`, so near-duplicates never appear in both train and validation.

## Evaluation: report real-photo numbers only

`evaluate.py` runs the exported ONNX model exactly as the backend does.

- **Real test set (the numbers to report):** put labelled photos in `ml/test_photos/sharp/`, `ml/test_photos/defocus/` and `ml/test_photos/motion/`. They are git-ignored and must never be used for training. See `docs/PHOTO_TEST_SET_TH.md` for the shot list.
- **Without that folder:** the script evaluates on the synthetic validation set and labels it as a sanity check. Synthetic numbers overstate real-world accuracy.

To check a mixed folder against an answer key instead, put the photos in `ml/test_photos/sharpness_classify/` with a `labels.csv` (`file,label`) and run `backend/.venv/bin/python ml/classify_test.py`. It uses the backend's own code, so it reports both the model's class and the app's pass / warn / retake verdict, and writes `ml/out/sharpness_classify_results.csv`.

The output has a confusion matrix, per-class precision and recall, and the app's decision ("usable" vs "retake"): the share of blurry photos caught, and the share of sharp photos wrongly rejected.

The thresholds in `backend/app/services/photo_quality.py` are starting values:

| Setting | Value |
|---|---|
| Sharpness: pass / warn / retake | average P(sharp) ≥ 0.6 / 0.3–0.6 / < 0.3; also warn when any one crop is < 0.6 |
| Fill ratio | 0.4 warn, 0.15 retake |
| Covered area | outline dent or hand: 15% (phone) / 25% (laptop) warns; a hand over 30% of the device retakes |

Tune them on the real test set.

## Results so far (30 Nov 2026)

| Data | Result | Notes |
|---|---|---|
| Synthetic validation, one centre crop (`ml/out/train_log.json`) | 95.5% accuracy after 8 epochs | Sanity check only |
| Synthetic validation, ONNX five crops as in the backend (`ml/out/eval_synthetic.json`) | 98.8% three-class; blurry caught 100%; sharp wrongly rejected 0.6% (163 photos × 3 versions) | Same photo sources as training, so this overstates real-world accuracy |
| 150 real dataset photos never used in training (the softest 30%) | 133 pass, 14 warn, 3 retake | No ground-truth labels: a behaviour check, not an accuracy figure |
| **Real labelled test set, 7 Dec 2026** (70 photos: 30 sharp, 20 defocus, 20 motion; `testing/sharpness-test.xlsx`) | Average-only rule: blurry caught **16/40 (40%)** (defocus 2/20, motion 14/20); sharp wrongly flagged **1/30 (3%)**, none retaken | Most misses were blurry only on the device while the background was sharp |
| Same 70 photos, current rule (average for retake, blurriest crop for warn) | Blurry caught 26/40 (65%), 9 retaken; sharp wrongly flagged 3/30 (10%), none retaken | Rule chosen on these photos, so optimistic: confirm on a new photo set before reporting |

Covered area: an upright bounding-box rule wrongly flagged phones photographed at an angle (about 50% "covered"). It was replaced with mask solidity (mask area ÷ convex hull area), which does not change with rotation. On 19 real dataset photos the covered estimate is now 0.02–0.18.

## Licences

- MobileNetV3 and Mask R-CNN code and weights come from torchvision (BSD-3). The COCO annotations are CC BY 4.0.
- Ultralytics YOLO (AGPL-3.0) is deliberately not used.
