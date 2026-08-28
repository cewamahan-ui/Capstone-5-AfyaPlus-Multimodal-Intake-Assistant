# AfyaPlus Multimodal Intake Assistant

## Overview

A small, **multimodal intake helper** for a primary-care clinic front desk.
Staff upload either a **photo of an intake item** (vital-signs card, skin
photo, X-ray printout, lab slip, vaccination card, maternity card, growth
chart, wound photo, eye photo) **or** a **voice clip of a patient
describing symptoms**. The system then:

1. Finds similar past cases from a local CLIP index (`search.py`).
2. Writes a short, neutral, operational description of the image with a
   vision model (`caption_image.py`).
3. Transcribes the audio and pulls key intake fields into JSON
   (`transcribe_audio.py`).
4. Always prints a clear "not a diagnosis" notice, and refuses
   out-of-scope content with a human-review flag.
5. Exposes everything through a single Gradio UI (`app.py`) with
   non-technical labelling.

The domain is the AfyaPlus primary-care scenario from the Week 5
capstone brief. The architecture (retrieval -> captioning / transcription
-> routing -> evaluation) is the same one used in the lab sessions.

## Project structure

```
images/                       # 18 sample intake-style images
audio/                        # 2 sample WAV clips (English + Swahili-rendered)
data/                         # CLIP index files (created by build_index.py)
outputs/                      # evaluation.md, evaluation.json, test logs
screenshots/                  # Gradio UI screenshots (added by reviewer)

generate_sample_images.py     # creates the 18 images in ./images
make_sample_audio.py          # creates the WAVs in ./audio
build_index.py                # builds the CLIP retrieval index
search.py                     # text-to-image search (with threshold)
caption_image.py              # Gemini / local BLIP captioner
transcribe_audio.py           # Gemini / local faster-whisper + extractor
router.py                     # dispatches an uploaded file
app.py                        # Gradio UI
evaluate.py                   # produces outputs/evaluation.md
memo.md                       # one-page stakeholder memo
README.md                     # this file
```

## Models used

- **Image retrieval (CLIP):** `clip-ViT-B-32` via `sentence-transformers`,
  runs **locally on CPU**, no API cost.
- **Image captioning:** Google Gemini (`gemini-3.5-flash`) when
  `GEMINI_API_KEY` is set; otherwise the local
  `Salesforce/blip-image-captioning-base` model.
- **Audio transcription:** `faster-whisper` (model `small`, int8) running
  **locally on CPU**. (The supplied `GEMINI_API_KEY` does not have audio
  upload entitlement, so the code falls back to local Whisper and
  records `source: local-faster-whisper` in every transcript.)
- **Field extraction:** Gemini when the key is set; otherwise a
  deterministic, conservative regex extractor with explicit
  red-flag and symptom keyword lists.

## API vs local fallback

This run was executed with `GEMINI_API_KEY` set for **captioning** and
without paid API access for **transcription** (the available key does not
have the audio-upload entitlement). The local fallback is exercised
in both code paths and is documented in the per-result `source` field.

## How to reproduce

1. **Install dependencies** (use a fresh virtualenv if you can):

       pip install -r requirements.txt

   First run will download the CLIP, BLIP, and Whisper model weights
   (~1.5 GB total) into your HuggingFace cache.

2. **(Optional) Set a Gemini key.** Copy `.env.example` to `.env` and
   paste a real `GEMINI_API_KEY=AIza...`. Without a key, the system
   still runs end-to-end on local models.

3. **Generate the test data** (one-time, only if `images/` or `audio/`
   are empty):

       python generate_sample_images.py
       python make_sample_audio.py

4. **Build the retrieval index:**

       python build_index.py

   This writes `data/clip_index.npz` and `data/index_meta.json`.

5. **Smoke-test each pipeline:**

       python search.py                  # prints top-k hits for 4 example queries
       python caption_image.py           # captions the 3 mandated test images
       python transcribe_audio.py        # transcribes audio/intake_sample_en.wav

6. **Build the before/after evaluation:**

       python evaluate.py

   Writes `outputs/evaluation.md` and `outputs/evaluation.json`.

7. **Launch the Gradio app:**

       python app.py

   Open the printed local URL (default: <http://127.0.0.1:7860>). Use
   the file picker to upload an image or an audio clip, then click
   **Process intake file**. Results appear in the **Image result** or
   **Audio result** tabs. Use the **Try an image** / **Try an audio
   clip** example lists under the submit button for a one-click demo.

8. **Take screenshots** for the submission. The rubric requires at
   least one image result and one audio result visible. Save them in
   `screenshots/` as `image_result.png` and `audio_result.png`. A
   `processing_audio_result.png` of the spinner state is also included
   to show the live processing path.

## Safety note

- **Image captions are for informational and operational purposes only
  and are not a medical diagnosis.** A clinician must review before any
  clinical decision is made. This sentence is appended to every caption.
- **Out-of-scope images are refused.** If an image is not a clinical
  intake artefact, the system returns `UNREADABLE` and a human-review
  flag; it does **not** silently file the image.
- **Audio transcripts with red flags are auto-flagged.** Phrases like
  "chest pain" or "difficulty breathing" cause the system to mark the
  case for clinician review before the front desk sees the rest of the
  form.
- The system has **no write access to the EMR.** A human must copy any
  output across. This is the strongest single safety control and
  should not be removed.

## Deliverable-to-file map

| Rubric deliverable                | Mark | Where it lives |
|-----------------------------------|------|----------------|
| 1. Image retrieval index          | 15   | `build_index.py`, `search.py`, `data/clip_index.npz` |
| 2. Captioning pipeline            | 20   | `caption_image.py`, test run in `outputs/evaluation.md` |
| 3. Transcription pipeline          | 20   | `transcribe_audio.py`, test run in `outputs/evaluation.md` |
| 4. Unified Gradio app             | 20   | `app.py`, `router.py`, `screenshots/` |
| 5. Evaluation & stakeholder memo  | 25   | `outputs/evaluation.md`, `memo.md` |

## Further reading

- Radford et al., 2021 - *Learning Transferable Visual Models from Natural Language Supervision* (CLIP)
- Radford et al., 2022 - *Robust Speech Recognition via Large-Scale Weak Supervision* (Whisper)
- NIST AI Risk Management Framework
- Gradio documentation
