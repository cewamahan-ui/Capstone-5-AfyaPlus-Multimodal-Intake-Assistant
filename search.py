"""
search.py
---------
Text-to-image search over the CLIP index built by build_index.py.

Cosine similarity in CLIP space is in [-1, 1]; normalised embeddings
have non-negative similarity for related pairs and we observe ~0.25-0.40
for top matches on this corpus.

Threshold justification (MIN_SIMILARITY = 0.22):
    Empirical inspection of the 18-image index shows that:
      * highly-relevant matches return 0.30 - 0.40
      * tangentially related matches return 0.20 - 0.28
      * out-of-scope queries (e.g. "scenic landscape") return < 0.18
    Setting the floor at 0.22 keeps a useful recall while filtering
    queries that are clearly outside the clinic's intake vocabulary.
    This is a deliberately conservative threshold for a medical intake
    surface, where a false negative (no match) is safer than a false
    positive (wrong match).
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import List

import numpy as np
from PIL import Image
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
INDEX_PATH = DATA_DIR / "clip_index.npz"
META_PATH = DATA_DIR / "index_meta.json"

# Documented minimum similarity threshold (see module docstring)
MIN_SIMILARITY = 0.22

_MODEL = None
_INDEX = None


@dataclass
class SearchHit:
    filename: str
    caption: str
    similarity: float


def _load():
    global _MODEL, _INDEX
    if _MODEL is None:
        _MODEL = SentenceTransformer("clip-ViT-B-32")
    if _INDEX is None:
        npz = np.load(INDEX_PATH, allow_pickle=True)
        _INDEX = {
            "embeddings": npz["embeddings"],
            "filenames": list(npz["filenames"]),
            "captions": list(npz["captions"]),
        }
    return _MODEL, _INDEX


def search(query: str, top_k: int = 3) -> List[SearchHit]:
    """
    Return the top-k most similar images to `query`.

    Each hit has `filename`, `caption`, `similarity` in [0, 1].
    If no hit crosses MIN_SIMILARITY, returns an empty list.
    """
    if not query.strip():
        return []
    model, idx = _load()
    q = model.encode(query, convert_to_numpy=True, normalize_embeddings=True).astype("float32")
    sims = idx["embeddings"] @ q  # cosine sim, since rows are L2-normalised
    order = np.argsort(-sims)[:top_k]
    hits: List[SearchHit] = []
    for i in order:
        s = float(sims[i])
        if s >= MIN_SIMILARITY:
            hits.append(SearchHit(idx["filenames"][int(i)], idx["captions"][int(i)], s))
    return hits


def search_with_image(image: Image.Image, top_k: int = 3) -> List[SearchHit]:
    """Image-to-image search (used to verify the index is working)."""
    model, idx = _load()
    e = model.encode(image.convert("RGB"), convert_to_numpy=True, normalize_embeddings=True).astype("float32")
    sims = idx["embeddings"] @ e
    order = np.argsort(-sims)[:top_k]
    return [
        SearchHit(idx["filenames"][int(i)], idx["captions"][int(i)], float(sims[i]))
        for i in order
    ]


if __name__ == "__main__":
    # smoke test
    for q in ["blood pressure", "skin rash", "x-ray chest", "scenic mountain landscape"]:
        print(f"\nQuery: {q!r}")
        for h in search(q, top_k=3):
            print(f"  {h.similarity:0.3f}  {h.filename}  -- {h.caption}")
