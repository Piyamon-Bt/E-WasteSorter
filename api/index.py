"""Vercel entry point for the public demo backend (a Python serverless function).

Demo mode is forced here, so this deployment never calls OpenAI or Google Places, even if
someone adds keys to the Vercel project. Only the small sharpness model ships with it
(backend/models/blur.onnx); the device detector and the chat text model are too large for a
Vercel function, and the app already works without them.
"""

import os
import sys
from pathlib import Path

os.environ["DEMO_MODE"] = "true"
os.environ["APP_MODE"] = "mock"
# Vercel's file system is read-only except /tmp (the ledger is not written in mock mode anyway).
os.environ.setdefault("USAGE_LEDGER_PATH", "/tmp/usage_ledger.jsonl")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app  # noqa: E402,F401  (Vercel serves this ASGI app)
