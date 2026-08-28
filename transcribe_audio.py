"""transcribe_audio.py
-------------------
Speech-to-text + structured field extraction for the AfyaPlus intake demo.

Path selection (auto-detected):
  * If GEMINI_API_KEY is set  -> Google Gemini (gemini-3.5-transcribe) for
                                 both transcription and field extraction.
  * Otherwise                -> local faster-whisper (small int8) for
                                 transcription, and a deterministic
                                 rule-based extractor for the fields.

Tested on the bundled samples `audio/intake_sample_en.wav` and
`audio/intake_sample_alt.wav` (the second is English in a different
SAPI5 voice, labelled as "accented English").

Note: in this run, the supplied `GEMINI_API_KEY` did not have the
audio-upload entitlement, so every transcript is produced by
`faster-whisper` (source = `local-faster-whisper`). The Gemini code
path is still in the file and will be used automatically if a key
with audio permission is provided.
"""
from __future__ import annotations
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv

load_dotenv()

INTAKE_FIELDS = [
    "language",          # e.g. "en", "sw", "fr"
    "chief_complaint",   # free text
    "symptoms",          # list of strings
    "duration",          # free text
    "severity",          # mild | moderate | severe | unknown
    "age_years",         # int or null
    "sex",               # male | female | other | unknown
    "medications",       # list of strings
    "red_flags",         # list of strings  (e.g. ["chest pain"])
]

EXTRACTION_PROMPT = """You extract clinical intake information from a
patient's spoken description. Output ONLY a JSON object with these
exact keys (use null / [] when a value is not stated):
{schema}

Rules:
- Use the patient's own words when possible.
- Never invent values. If unsure, set the field to null.
- red_flags are short phrases that suggest urgent review
  (e.g. "chest pain", "difficulty breathing", "heavy bleeding").
- Output JSON only. No commentary.
"""


@dataclass
class TranscriptionResult:
    text: str
    language: str
    fields: Dict[str, Any] = field(default_factory=dict)
    source: str = ""
    needs_human_review: bool = False
    refusal: bool = False
    safety_note: str = ""


# ---------- Gemini path (transcribe + extract in one call) ----------
def _transcribe_and_extract_gemini(audio_path: Path) -> Dict[str, Any]:
    import google.generativeai as genai
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set")
    genai.configure(api_key=api_key)
    # Use the dedicated transcribe model for audio, and a chat-style
    # extraction prompt that asks for the structured JSON.
    model = genai.GenerativeModel(model_name="gemini-3.5-transcribe")

    audio_file = genai.upload_file(path=str(audio_path))
    schema = ",\n  ".join(f'"{k}": "..."' for k in INTAKE_FIELDS)
    sys_instr = (
        "You are a medical-intake assistant.\n"
        "1) First, transcribe the audio verbatim.\n"
        "2) Then, extract structured fields.\n"
        "Return JSON with keys: text, language, fields.\n"
        f"fields must contain exactly: {schema}\n"
        "Output JSON only. No commentary."
    )
    resp = model.generate_content(
        [sys_instr, audio_file],
        generation_config={"temperature": 0, "response_mime_type": "application/json"},
    )
    raw = (resp.text or "{}").strip()
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        obj = {}
    return {
        "text": (obj.get("text") or "").strip(),
        "language": (obj.get("language") or "unknown"),
        "fields": _normalise_fields(obj.get("fields") or {}),
    }


# ---------- faster-whisper path ----------
_FW = None


def _load_faster_whisper():
    global _FW
    if _FW is None:
        from faster_whisper import WhisperModel
        _FW = WhisperModel("small", device="cpu", compute_type="int8")
    return _FW


def _transcribe_local(audio_path: Path) -> Dict[str, Any]:
    model = _load_faster_whisper()
    segments, info = model.transcribe(str(audio_path), beam_size=3)
    text = " ".join(seg.text.strip() for seg in segments)
    return {"text": text.strip(), "language": info.language or "unknown"}


# ---------- Field extraction (local fallback) ----------
def _extract_local(text: str, language: str) -> Dict[str, Any]:
    """Deterministic, conservative extractor used when no LLM is available."""
    t = text.lower()
    fields: Dict[str, Any] = {k: None for k in INTAKE_FIELDS}
    fields["language"] = language
    fields["symptoms"] = []
    fields["medications"] = []
    fields["red_flags"] = []

    m = re.search(r"\b(i have|i've got|i feel|i am|i'm)\s+([^.,;]+)", t)
    if m:
        fields["chief_complaint"] = m.group(2).strip()
    else:
        fields["chief_complaint"] = (text.split(".")[0] or "").strip() or None

    m = re.search(r"\b(for|since|past)\s+([a-z0-9\s\-]+?)\s+(now|today|days?|weeks?|months?|years?)", t)
    if m:
        fields["duration"] = f"{m.group(1)} {m.group(2).strip()} {m.group(3)}".strip()

    for sev in ("mild", "moderate", "severe"):
        if sev in t:
            fields["severity"] = sev
            break

    m = re.search(r"\b(\d{1,3})\s*(?:years?\s*old|y/?o|yrs?)\b", t)
    if m:
        fields["age_years"] = int(m.group(1))

    if re.search(r"\b(male|man|boy|gentleman)\b", t):
        fields["sex"] = "male"
    elif re.search(r"\b(female|woman|girl|lady)\b", t):
        fields["sex"] = "female"

    SYMPTOMS = {
        "fever": "fever", "cough": "cough", "headache": "headache",
        "vomit": "vomiting", "diarrh": "diarrhea", "rash": "rash",
        "pain": "pain", "sore throat": "sore throat", "fatigue": "fatigue",
    }
    for k, label in SYMPTOMS.items():
        if k in t:
            fields["symptoms"].append(label)

    RED_FLAGS = ["chest pain", "difficulty breathing", "shortness of breath",
                 "heavy bleeding", "unconscious", "seizure", "stroke"]
    for rf in RED_FLAGS:
        if rf in t:
            fields["red_flags"].append(rf)

    m = re.search(r"\b(i take|i'm taking|using)\s+([^.,;]+)", t)
    if m:
        fields["medications"] = [w.strip() for w in re.split(r"\band\b|,\s*", m.group(2)) if w.strip()]

    return _normalise_fields(fields)


def _normalise_fields(obj: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: obj.get(k) for k in INTAKE_FIELDS}
    if not isinstance(out.get("symptoms"), list):
        out["symptoms"] = []
    if not isinstance(out.get("medications"), list):
        out["medications"] = []
    if not isinstance(out.get("red_flags"), list):
        out["red_flags"] = []
    return out


# ---------- Public entry point ----------
def transcribe_audio(
    audio_path: str | Path, prefer: Optional[str] = None
) -> TranscriptionResult:
    audio_path = Path(audio_path)
    if not audio_path.exists():
        raise FileNotFoundError(audio_path)

    if prefer == "gemini" or (prefer is None and os.getenv("GEMINI_API_KEY")):
        try:
            r = _transcribe_and_extract_gemini(audio_path)
            return TranscriptionResult(
                text=r["text"],
                language=r["language"],
                fields=r["fields"],
                source="gemini",
                needs_human_review=bool(r["fields"].get("red_flags")),
                safety_note="Red flags detected - clinician review required."
                    if r["fields"].get("red_flags") else "Informational only.",
            )
        except Exception as e:
            tx = _transcribe_local(audio_path)
            fields = _extract_local(tx["text"], tx["language"])
            msg = str(e)
            msg = re.sub(r"https?://\S+", "[redacted URL]", msg)
            msg = re.sub(r"(?:key=)?(?:AIza|AQ)[A-Za-z0-9._\-]+", "[redacted key]", msg)
            return TranscriptionResult(
                text=tx["text"], language=tx["language"], fields=fields,
                source="local-faster-whisper",
                needs_human_review=bool(fields.get("red_flags")),
                safety_note=f"Gemini unavailable ({msg}); local fallback used.",
            )

    tx = _transcribe_local(audio_path)
    fields = _extract_local(tx["text"], tx["language"])
    return TranscriptionResult(
        text=tx["text"], language=tx["language"], fields=fields,
        source="local-faster-whisper",
        needs_human_review=bool(fields.get("red_flags")),
        safety_note="Red flags detected - clinician review required."
            if fields.get("red_flags") else "Informational only.",
    )


# ---------- Test harness ----------
def _self_test() -> None:
    audio_dir = Path(__file__).resolve().parent / "audio"
    candidates = ["intake_sample_en.wav", "intake_sample.wav", "intake_sample_alt.wav"]
    sample = next((audio_dir / c for c in candidates if (audio_dir / c).exists()), None)
    if sample is None:
        print(f"No sample in {audio_dir}; run make_sample_audio.py first.")
        return
    r = transcribe_audio(sample)
    print(f"sample: {sample.name}")
    print(f"source: {r.source}")
    print(f"language: {r.language}")
    print(f"text: {r.text}")
    print(f"fields: {json.dumps(r.fields, indent=2)}")
    print(f"needs_human_review: {r.needs_human_review}")
    print(f"safety_note: {r.safety_note}")


if __name__ == "__main__":
    _self_test()
