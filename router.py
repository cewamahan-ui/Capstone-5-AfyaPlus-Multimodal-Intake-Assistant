"""
router.py
---------
Single entry-point that dispatches an uploaded file to the right pipeline
based on its MIME / extension. Used by the Gradio app and by unit tests.
"""
from __future__ import annotations
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict

from PIL import Image

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm"}


def classify(path: str | Path) -> str:
    """Return 'image', 'audio', or 'unknown'."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in IMAGE_EXTS:
        return "image"
    if suffix in AUDIO_EXTS:
        return "audio"
    return "unknown"


def route(path: str | Path) -> Dict[str, Any]:
    """
    Dispatch a file to the correct pipeline. Returns a JSON-friendly dict
    with `kind` ('image' | 'audio' | 'unknown') and the pipeline result.
    """
    kind = classify(path)
    if kind == "image":
        from caption_image import caption_image
        from search import search_with_image
        img = Image.open(path)
        cap = caption_image(img, context_hint=f"file: {Path(path).name}")
        # also pull similar images from the index
        hits = search_with_image(img, top_k=3)
        return {
            "kind": "image",
            "caption": cap.caption,
            "safety": cap.safety,
            "source": cap.source,
            "similar": [
                {"filename": h.filename, "caption": h.caption, "similarity": round(h.similarity, 3)}
                for h in hits
            ],
        }
    if kind == "audio":
        from transcribe_audio import transcribe_audio
        tr = transcribe_audio(path)
        return {
            "kind": "audio",
            "text": tr.text,
            "language": tr.language,
            "fields": tr.fields,
            "source": tr.source,
            "needs_human_review": tr.needs_human_review,
            "safety_note": tr.safety_note,
        }
    return {"kind": "unknown", "error": f"unsupported file type: {Path(path).suffix}"}


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(json.dumps(route(p), indent=2, default=str))
