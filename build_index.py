"""
build_index.py
--------------
Builds a CLIP image-retrieval index for the AfyaPlus intake demo.

For every PNG in ./images we compute a 512-d CLIP image embedding
using the openai/clip-vit-base-patch32 model and store it together
with a plain-text caption (used for display in the UI).

Output: ./data/clip_index.npz with arrays
    embeddings: (N, 512) float32, L2-normalised
    filenames:  (N,)        str
    captions:   (N,)        str

Run:
    python build_index.py
"""
from __future__ import annotations
import json
from pathlib import Path

import numpy as np
from PIL import Image
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parent
IMG_DIR = ROOT / "images"
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

# Use a small, fast CLIP model that runs on CPU
MODEL_NAME = "clip-ViT-B-32"

# Human-readable captions shown alongside each image in the UI
CAPTIONS = {
    "vitals_blood_pressure.png": "Blood pressure reading on intake form",
    "vitals_heart_rate.png":     "Heart rate measurement from clinic intake",
    "vitals_temperature.png":    "Body temperature reading",
    "vitals_oxygen.png":         "Oxygen saturation SpO2 measurement",
    "derm_rash_arm.png":         "Patient photo of skin rash on forearm",
    "derm_rash_back.png":        "Patient photo of skin rash on upper back",
    "wound_left_leg.png":        "Wound on left lower leg",
    "wound_hand.png":            "Laceration on right hand",
    "eye_redness.png":           "Redness of the left eye",
    "eye_swelling.png":          "Swelling of the right eye",
    "xray_chest.png":            "PA chest X-ray radiograph",
    "xray_hand.png":             "AP hand X-ray radiograph",
    "maternity_card.png":        "Antenatal care clinic card",
    "child_growth_chart.png":    "Child growth chart at 18 months",
    "vaccination_card.png":      "Childhood vaccination record card",
    "lab_glucose.png":           "Laboratory glucose test result",
    "lab_malaria.png":           "Malaria rapid diagnostic test result",
    "out_of_scope_landscape.png":"Scenic landscape photograph (out of clinical scope)",
}


def caption_for(filename: str) -> str:
    return CAPTIONS.get(filename, filename.replace("_", " ").replace(".png", ""))


def main() -> None:
    print(f"Loading CLIP model '{MODEL_NAME}' (CPU)...")
    model = SentenceTransformer(MODEL_NAME)

    paths = sorted(IMG_DIR.glob("*.png"))
    if len(paths) < 15:
        raise SystemExit(
            f"Need at least 15 images, found {len(paths)}. "
            "Run generate_sample_images.py first."
        )
    print(f"Embedding {len(paths)} images...")

    embeddings = []
    filenames = []
    captions = []
    for p in paths:
        img = Image.open(p).convert("RGB")
        emb = model.encode(img, convert_to_numpy=True, normalize_embeddings=True)
        embeddings.append(emb)
        filenames.append(p.name)
        captions.append(caption_for(p.name))
        print(f"  - {p.name}")

    embeddings = np.stack(embeddings).astype("float32")
    out_path = DATA_DIR / "clip_index.npz"
    np.savez(
        out_path,
        embeddings=embeddings,
        filenames=np.array(filenames),
        captions=np.array(captions),
    )

    meta = {
        "model": MODEL_NAME,
        "n_images": len(filenames),
        "embedding_dim": int(embeddings.shape[1]),
        "index_path": str(out_path),
        "filenames": filenames,
        "captions": captions,
    }
    (DATA_DIR / "index_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"\nSaved {len(filenames)} embeddings -> {out_path}")
    print(f"Embedding dim: {embeddings.shape[1]}")


if __name__ == "__main__":
    main()
