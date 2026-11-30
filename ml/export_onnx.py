"""Exports the models the backend runs with onnxruntime (no PyTorch needed in the backend).

    ml/.venv/bin/python ml/export_onnx.py blur       → backend/models/blur.onnx (from ml/out/blur.pt)
    ml/.venv/bin/python ml/export_onnx.py detector   → backend/models/device_detector.onnx

The detector is torchvision's Mask R-CNN with COCO weights, used as-is (no training): COCO already
has "cell phone" and "laptop". Its masks are used to estimate how much of the device is covered.
"""

import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
MODELS = HERE.parent / "backend" / "models"
DETECTOR_SIDE = 640  # the backend resizes the longest side to this before detection


def export_blur():
    from train_blur import build_model

    model = build_model()
    model.load_state_dict(torch.load(HERE / "out" / "blur.pt", map_location="cpu"))
    model.eval()
    MODELS.mkdir(exist_ok=True)
    torch.onnx.export(model, torch.zeros(5, 3, 224, 224), MODELS / "blur.onnx", input_names=["input"],
                      output_names=["logits"], dynamic_axes={"input": {0: "n"}, "logits": {0: "n"}}, opset_version=17)
    print("wrote", MODELS / "blur.onnx")


class Detector(torch.nn.Module):
    """Wraps Mask R-CNN: one float image (3×H×W, 0–1) in, boxes/labels/scores/masks out."""

    def __init__(self):
        super().__init__()
        from torchvision.models.detection import MaskRCNN_ResNet50_FPN_Weights, maskrcnn_resnet50_fpn

        self.model = maskrcnn_resnet50_fpn(weights=MaskRCNN_ResNet50_FPN_Weights.COCO_V1, box_score_thresh=0.3,
                                           min_size=DETECTOR_SIDE, max_size=DETECTOR_SIDE)
        self.model.eval()

    def forward(self, image):
        out = self.model([image])[0]
        return out["boxes"], out["labels"], out["scores"], out["masks"]


def export_detector():
    model = Detector()
    MODELS.mkdir(exist_ok=True)
    torch.onnx.export(model, torch.rand(3, 480, 640), MODELS / "device_detector.onnx", input_names=["image"],
                      output_names=["boxes", "labels", "scores", "masks"],
                      dynamic_axes={"image": {1: "h", 2: "w"}, "boxes": {0: "n"}, "labels": {0: "n"},
                                    "scores": {0: "n"}, "masks": {0: "n"}}, opset_version=17)
    print("wrote", MODELS / "device_detector.onnx")


if __name__ == "__main__":
    targets = sys.argv[1:] or ["blur", "detector"]
    if "blur" in targets:
        export_blur()
    if "detector" in targets:
        export_detector()
