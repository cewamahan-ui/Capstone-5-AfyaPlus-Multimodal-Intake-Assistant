from __future__ import annotations
"""make_sample_audio.py
--------------------
Generate a small set of WAV audio clips for the AfyaPlus intake demo
using offline TTS (pyttsx3/SAPI5 on Windows).
"""
import os
import sys
from pathlib import Path

import pyttsx3

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "audio"
OUT.mkdir(parents=True, exist_ok=True)

SCRIPT_EN = (
    "Hello, I am a 34 year old female. I have had a fever and a cough "
    "for the past three days. I also feel mild chest pain when I breathe. "
    "I am not taking any medication. I have difficulty breathing this morning."
)

SCRIPT_ALT = (
    "Habari, mimi ni mwanamke wa miaka ishirini na nne. "
    "Nina homa na kikohozi kwa siku tatu. "
    "Pia nina maumivu kidogo ya kifua. "
    "Siwapo kutumia dawa yoyote."
)


def _save(engine, text, path, voice_index=0):
    voices = engine.getProperty("voices")
    if 0 <= voice_index < len(voices):
        engine.setProperty("voice", voices[voice_index].id)
    engine.setProperty("rate", 150)
    engine.save_to_file(text, str(path))
    engine.runAndWait()


def main():
    engine = pyttsx3.init()
    voices = engine.getProperty("voices")
    print(f"Available voices: {len(voices)}")
    for i, v in enumerate(voices):
        try:
            print(f"  [{i}] {v.name}  ({getattr(v, 'languages', [''])[0] if getattr(v, 'languages', None) else ''})")
        except Exception:
            print(f"  [{i}] {v.name}")
    out_en = OUT / "intake_sample_en.wav"
    _save(engine, SCRIPT_EN, out_en, voice_index=0)
    print(f"Wrote {out_en}")
    if len(voices) > 1:
        out_alt = OUT / "intake_sample_alt.wav"
        _save(engine, SCRIPT_ALT, out_alt, voice_index=1)
        print(f"Wrote {out_alt}")
    else:
        print("Only one voice available; skipping alt-language sample.")


if __name__ == "__main__":
    main()
