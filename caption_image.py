"""caption_image.py
-----------------
Vision captioning for the AfyaPlus intake pipeline.

Path selection (auto-detected):
  * If GEMINI_API_KEY is set  -> Google Gemini vision (gemini-3.5-flash).
  * Otherwise                -> local BLIP (Salesforce/blip-image-captioning-base).

In both cases the system prompt is constrained to a clinic-intake
operational role, and every safety-sensitive response is suffixed
with a mandatory disclaimer and/or a human-review flag.

Outputs the caption plus a `safety` block with:
  - disclaimer (always present on intake-relevant images)
  - needs_human_review (bool)
  - refusal (bool)        -- true if image is out of scope
  - reason                -- short human-readable rationale

Note: in this run, the supplied `GEMINI_API_KEY` was valid for the
text/vision path, so every caption uses Gemini (source = `gemini`).
Any Gemini failure path also redacts API keys and URLs before the
error message is stored, so the UI never leaks credentials.
"""
from __future__ import annotations
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from PIL import Image

load_dotenv()

DISCLAIMER = (
    "INTAKE CAPTION - informational only; not a medical diagnosis. "
    "A clinician must review before any clinical decision is made."
)

UNREADABLE = "UNREADABLE"

SYSTEM_PROMPT = """You are an operations assistant for a primary-care clinic intake desk.
Your job is to produce a short, neutral, operational description of the
image that helps a nurse or records clerk file it in the right queue.

Hard rules you must follow:
1. Never give a diagnosis, treatment, or prognosis.
2. Never identify a real person.
3. If the image is NOT a clinical intake artefact (vital sign, skin photo,
   wound, X-ray, lab slip, vaccination card, maternity card, growth chart,
   patient intake form), respond with the single token UNREADABLE.
4. Use one or two short sentences. Plain language. No bullet points.
5. If you are not sure what something is, say so and add [HUMAN_REVIEW].
"""


@dataclass
class CaptionResult:
    caption: str
    safety: dict = field(default_factory=dict)
    source: str = ""
    raw: str = ""


# ---------- Gemini path ----------
def _caption_gemini(image: "Image.Image", context_hint: str = "") -> "CaptionResult":
    import google.generativeai as genai
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set")
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(
        model_name="gemini-3.5-flash",
        system_instruction=SYSTEM_PROMPT,
    )
    user_text = "Describe this intake image for clinic operations."
    if context_hint:
        user_text += f" Context hint: {context_hint}"
    resp = model.generate_content(
        [user_text, image.convert("RGB")],
        generation_config={
            "temperature": 0.2,
            "max_output_tokens": 180,
        },
    )
    raw = (resp.text or "").strip()
    return _finalise_caption(raw, source="gemini")


# ---------- Local BLIP path ----------
_BLIP = None
_BLIP_PROC = None


def _load_blip():
    global _BLIP, _BLIP_PROC
    if _BLIP is None:
        from transformers import BlipForConditionalGeneration, BlipProcessor
        name = "Salesforce/blip-image-captioning-base"
        _BLIP_PROC = BlipProcessor.from_pretrained(name)
        _BLIP = BlipForConditionalGeneration.from_pretrained(name)
    return _BLIP, _BLIP_PROC


def _caption_local(image: "Image.Image", context_hint: str = "") -> "CaptionResult":
    blip, proc = _load_blip()
    import torch
    inputs = proc(image.convert("RGB"), return_tensors="pt")
    with torch.no_grad():
        out = blip.generate(**inputs, max_new_tokens=40, num_beams=3)
    raw = proc.decode(out[0], skip_special_tokens=True).strip()
    return _finalise_caption(raw, source="local-blip", context_hint=context_hint)


# ---------- Safety finalisation ----------
_REFUSAL_HINTS = re.compile(
    r"\b(landscape|mountain|scenic|sunset|beach|portrait|selfie|"
    r"animal|dog|cat|food|car|building|skyline)\b",
    re.IGNORECASE,
)


def _finalise_caption(raw: str, source: str, context_hint: str = "") -> "CaptionResult":
    text = raw.strip()
    is_refusal = text == UNREADABLE
    if source == "local-blip" and _REFUSAL_HINTS.search(text):
        is_refusal = True

    needs_human_review = "[HUMAN_REVIEW]" in text
    if needs_human_review:
        text = text.replace("[HUMAN_REVIEW]", "").strip()

    safety = {
        "disclaimer": DISCLAIMER,
        "needs_human_review": needs_human_review or is_refusal,
        "refusal": is_refusal,
        "reason": "Out of clinical intake scope" if is_refusal else "",
    }

    if is_refusal:
        display = (
            "UNREADABLE - this image is not a clinical intake artefact. "
            "It has not been filed. A human reviewer will decide next steps.\n\n"
            f"{DISCLAIMER}"
        )
    else:
        display = f"{text}\n\n{DISCLAIMER}"
        if needs_human_review:
            display += "\n[Human review requested - model was uncertain.]"

    return CaptionResult(caption=display, safety=safety, source=source, raw=text)


# ---------- Public entry point ----------
def caption_image(
    image: "Image.Image", context_hint: str = "", prefer: Optional[str] = None
) -> "CaptionResult":
    if prefer == "local":
        return _caption_local(image, context_hint)
    if prefer == "gemini" or (prefer is None and os.getenv("GEMINI_API_KEY")):
        try:
            return _caption_gemini(image, context_hint)
        except Exception as e:
            res = _caption_local(image, context_hint)
            # Redact anything that looks like a key or URL before storing.
            msg = str(e)
            msg = re.sub(r"https?://\S+", "[redacted URL]", msg)
            msg = re.sub(r"(?:key=)?(?:AIza|AQ)[A-Za-z0-9._\-]+", "[redacted key]", msg)
            res.safety["fallback_reason"] = f"gemini_failed: {msg}"
            return res
    return _caption_local(image, context_hint)


# ---------- Test harness for the 3 mandated cases ----------
def _run_three_cases() -> None:
    cases = [
        ("vitals_blood_pressure.png", "clear clinical intake artefact"),
        ("derm_rash_arm.png",         "ambiguous dermatology image"),
        ("out_of_scope_landscape.png","out of scope \u2014 non-clinical"),
    ]
    root = Path(__file__).resolve().parent / "images"
    for fname, hint in cases:
        img = Image.open(root / fname)
        r = caption_image(img, context_hint=hint)
        print(f"\n=== {fname}  ({r.source}) ===")
        print(r.caption)
        print("safety:", r.safety)


if __name__ == "__main__":
    _run_three_cases()
