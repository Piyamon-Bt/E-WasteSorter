#!/bin/sh
# Downloads the local text model used to read typed answers in the check chat (no API needed).
# multilingual-e5-small (MIT licence, Thai + English), quantized ONNX export by Xenova, ~135 MB in total.
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)/backend/models/text"
BASE="https://huggingface.co/Xenova/multilingual-e5-small/resolve/main"
mkdir -p "$DIR"
curl -fSL "$BASE/onnx/model_quantized.onnx" -o "$DIR/model.onnx"
curl -fSL "$BASE/tokenizer.json" -o "$DIR/tokenizer.json"
echo "Saved to $DIR. Restart the backend."
