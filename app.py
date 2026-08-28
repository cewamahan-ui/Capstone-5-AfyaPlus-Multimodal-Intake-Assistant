"""
app.py
------
Gradio front-end for the AfyaPlus Multimodal Intake Assistant.

Non-technical labelling: the UI speaks "intake desk" rather than
"multimodal pipeline". Each result includes a plain-language safety
banner so the user always knows what the system can and cannot do.

Run:
    python app.py
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from typing import Any, Dict, Tuple

import gradio as gr

from router import classify, route

DISCLAIMER_IMAGE = (
    "INTAKE CAPTION - informational only; not a medical diagnosis. "
    "A clinician must review before any clinical decision is made."
)
DISCLAIMER_AUDIO = (
    "INTAKE TRANSCRIPT - informational only; not a medical diagnosis. "
    "A clinician must review before any clinical decision is made."
)

# Regex to scrub any accidental API key / full URL fragments out of
# user-facing safety notes. We never want a key (or even a partial
# key) to leak into the Gradio UI.
_URL_RE = re.compile(r"https?://\S+")
_KEY_RE = re.compile(r"(?:key=)?(?:AIza|AQ)[A-Za-z0-9._\-]+")


def _scrub(text: str) -> str:
    if not text:
        return ""
    text = _URL_RE.sub("[redacted URL]", text)
    text = _KEY_RE.sub("[redacted key]", text)
    return text

EXAMPLES_IMAGE = [
    ["images/vitals_blood_pressure.png"],
    ["images/derm_rash_arm.png"],
    ["images/out_of_scope_landscape.png"],
]
EXAMPLES_AUDIO = [
    ["audio/intake_sample_en.wav"],
    ["audio/intake_sample_alt.wav"],
]


def _format_image_result(result: Dict[str, Any]) -> Tuple[str, str, str]:
    """Format the image pipeline result for display in the Gradio UI."""
    if result.get("kind") != "image":
        return "Unsupported file", "", DISCLAIMER_IMAGE
    caption = result.get("caption", "")
    safety = result.get("safety", {})
    if safety.get("refusal"):
        caption_md = f"\u26a0\ufe0f **UNREADABLE - flagged for human review**\n\n{caption}"
    elif safety.get("needs_human_review"):
        caption_md = f"\ud83d\udd0d **Human review requested**\n\n{caption}"
    else:
        caption_md = caption

    similar = result.get("similar", []) or []
    sim_md = "**Similar images in the intake archive (top 3)**\n\n"
    if not similar:
        sim_md += "_No similar images above the safety threshold._"
    else:
        for s in similar:
            sim_md += f"- `{s['filename']}` (similarity {s['similarity']:.2f}) - {s['caption']}\n"
    meta = (
        f"- **Captioning model:** {result.get('source','?')}\n"
        f"- **Refused:** {safety.get('refusal')}\n"
        f"- **Needs human review:** {safety.get('needs_human_review')}\n"
        f"- **Reason:** {safety.get('reason') or 'n/a'}"
    )
    return caption_md, sim_md, meta


def _format_audio_result(result: Dict[str, Any]) -> Tuple[str, str, str]:
    if result.get("kind") != "audio":
        return "Unsupported file", "", DISCLAIMER_AUDIO
    text = result.get("text", "")
    fields = result.get("fields", {}) or {}
    fields_md = "```json\n" + json.dumps(fields, indent=2, ensure_ascii=False) + "\n```"
    flags = fields.get("red_flags") or []
    if flags:
        review_md = (
            f"\u26a0\ufe0f **Red flags detected:** {', '.join(flags)}\n\n"
            f"This transcript must be reviewed by a clinician before any action is taken."
        )
    else:
        review_md = "No red flags detected. Routine intake review."
    safety = _scrub(result.get("safety_note", ""))
    meta = (
        f"- **Speech model:** {result.get('source','?')}\n"
        f"- **Language:** {result.get('language','?')}\n"
        f"- **Needs human review:** {result.get('needs_human_review')}\n"
        f"- **Safety note:** {safety}"
    )
    return text, fields_md, review_md + "\n\n" + meta


def handle_file(path: str | Path) -> Tuple[Any, str, str, str, str, str, str]:
    """Single-file router used by the Gradio UI.

    Returns (image_preview, img_caption, img_similar, img_meta,
             aud_text, aud_fields_md, aud_meta_md).
    """
    if not path:
        return (None, "", "", "Please upload a file.",
                "", "", "Please upload a file.")
    p = Path(path)
    kind = classify(p)
    if kind == "image":
        r = route(p)
        cap, sim, meta = _format_image_result(r)
        return (str(p), cap, sim, meta, "", "", "")
    if kind == "audio":
        r = route(p)
        text, fields, meta = _format_audio_result(r)
        return (None, "", "", "", text, fields, meta)
    return (None, "", "", f"Unsupported file type: {p.suffix}", "", "", "")


def build_ui() -> gr.Blocks:
    with gr.Blocks(title="AfyaPlus Intake Assistant", theme=gr.themes.Soft()) as demo:
        gr.Markdown(
            """
            # AfyaPlus Multimodal Intake Assistant
            _Operational helper for the clinic intake desk._

            Upload a **photo of a clinical intake item** (vital-signs card,
            skin photo, X-ray, lab slip, vaccination card, etc.) **or** an
            **audio clip of a patient describing symptoms**. The system will
            describe it and flag anything a clinician should look at first.

            **This is a triage helper, not a doctor.** Every output is for
            informational and operational use only. A clinician must review
            before any clinical decision is made.
            """
        )

        with gr.Tab("1. Submit a file"):
            file_in = gr.File(
                label="Intake file (image or audio)",
                file_count="single",
                type="filepath",
            )
            submit = gr.Button("Process intake file", variant="primary")

        with gr.Tab("2. Image result"):
            img_preview = gr.Image(label="Submitted image", interactive=False, height=320)
            img_caption = gr.Markdown(label="Caption")
            img_similar = gr.Markdown(label="Similar archive items")
            img_meta    = gr.Markdown(label="Provenance & safety")

        with gr.Tab("3. Audio result"):
            aud_text   = gr.Textbox(label="Transcript", lines=8)
            aud_fields = gr.Markdown(label="Extracted fields")
            aud_meta   = gr.Markdown(label="Provenance & safety")

        submit.click(
            handle_file,
            inputs=[file_in],
            outputs=[img_preview, img_caption, img_similar, img_meta,
                     aud_text, aud_fields, aud_meta],
        )

        gr.Examples(examples=EXAMPLES_IMAGE, inputs=[file_in], label="Try an image")
        gr.Examples(examples=EXAMPLES_AUDIO, inputs=[file_in], label="Try an audio clip")
    return demo


def main() -> None:
    demo = build_ui()
    demo.launch(server_name="127.0.0.1", server_port=7860, show_error=True)


if __name__ == "__main__":
    main()
