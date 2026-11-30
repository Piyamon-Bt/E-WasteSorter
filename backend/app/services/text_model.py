"""Local text model that reads answers users type in the check chat (Thai or English). No API.

multilingual-e5-small (MIT), quantized ONNX, in backend/models/text (download with ml/get_text_model.sh).
A typed answer is compared with example sentences for each level (the scripted answers and the level
anchors); the closest level wins. When the best two levels are almost tied, the answer counts as unclear
and the user is asked to pick the level, rather than the app guessing.
"""

import logging
from functools import lru_cache
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)
MODEL_DIR = Path(__file__).resolve().parents[2] / "models" / "text"
MIN_MARGIN = 0.012  # cosine gap between the best and second-best level; tuned with ml/eval_text_model.py


@lru_cache
def _load():
    if not (MODEL_DIR / "model.onnx").exists() or not (MODEL_DIR / "tokenizer.json").exists():
        return None
    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        tok = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
        tok.enable_truncation(128)
        tok.enable_padding()
        session = ort.InferenceSession(str(MODEL_DIR / "model.onnx"), providers=["CPUExecutionProvider"])
        return tok, session
    except Exception as exc:  # noqa: BLE001 - a broken model must not break the chat
        log.warning("Text model not loaded: %s", exc)
        return None


def available() -> bool:
    return _load() is not None


@lru_cache(maxsize=2048)
def _embed_one(text: str) -> tuple[float, ...]:
    tok, session = _load()
    enc = tok.encode_batch(["query: " + text])  # e5 expects this prefix
    ids = np.array([e.ids for e in enc], dtype=np.int64)
    mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
    hidden = session.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
    v = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
    return tuple((v / np.linalg.norm(v, axis=1, keepdims=True))[0].tolist())


def classify(text: str, examples: list[tuple[str, int]]) -> tuple[int | None, float]:
    """(level or None when unclear, margin). examples: (sentence, level) pairs."""
    if not available() or not examples:
        return None, 0.0
    query = np.array(_embed_one(text.strip()[:500]))
    best: dict[int, float] = {}
    for sentence, level in examples:
        score = float(query @ np.array(_embed_one(sentence)))
        best[level] = max(best.get(level, -1.0), score)
    ranked = sorted(best.items(), key=lambda kv: kv[1], reverse=True)
    margin = ranked[0][1] - ranked[1][1] if len(ranked) > 1 else 1.0
    return (ranked[0][0] if margin >= MIN_MARGIN else None), margin
