"""
Generate 15+ domain-appropriate sample images for the AfyaPlus retrieval index.

These are synthetic but representative clinical-intake illustrations
(icons + text labels) used to build and evaluate the CLIP retrieval index.
They stand in for real de-identified intake photos for the offline demo.
"""
from __future__ import annotations
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
IMG_DIR = ROOT / "images"
IMG_DIR.mkdir(parents=True, exist_ok=True)

# (filename, title, subtitle, accent_color)
ITEMS = [
    ("vitals_blood_pressure.png", "Blood Pressure", "120/80 mmHg",   "#e63946"),
    ("vitals_heart_rate.png",     "Heart Rate",     "72 bpm",        "#e63946"),
    ("vitals_temperature.png",    "Temperature",    "36.8 C",        "#e63946"),
    ("vitals_oxygen.png",         "SpO2",           "98 %",          "#e63946"),
    ("derm_rash_arm.png",         "Skin Rash",      "forearm",       "#f4a261"),
    ("derm_rash_back.png",        "Skin Rash",      "upper back",    "#f4a261"),
    ("wound_left_leg.png",        "Wound",          "left leg",      "#bc6c25"),
    ("wound_hand.png",            "Laceration",     "right hand",    "#bc6c25"),
    ("eye_redness.png",           "Eye Redness",    "left eye",      "#2a9d8f"),
    ("eye_swelling.png",          "Eye Swelling",   "right eye",     "#2a9d8f"),
    ("xray_chest.png",            "Chest X-ray",    "PA view",       "#264653"),
    ("xray_hand.png",             "Hand X-ray",     "AP view",       "#264653"),
    ("maternity_card.png",        "Maternity Card", "ANC visit",     "#9d4edd"),
    ("child_growth_chart.png",    "Growth Chart",   "age 18 months", "#9d4edd"),
    ("vaccination_card.png",      "Vaccination",    "DPT booster",   "#9d4edd"),
    ("lab_glucose.png",           "Lab Result",     "glucose 95",    "#457b9d"),
    ("lab_malaria.png",           "Lab Result",     "malaria neg.",  "#457b9d"),
    ("out_of_scope_landscape.png","Scenic Photo",   "mountains",     "#606c38"),
]

W, H = 384, 384


def make_image(path: Path, title: str, subtitle: str, accent: str) -> None:
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    # accent bar
    d.rectangle([(0, 0), (W, 16)], fill=accent)
    # border
    d.rectangle([(8, 24), (W - 8, H - 8)], outline=accent, width=4)
    # title
    try:
        font_title = ImageFont.truetype("arial.ttf", 34)
        font_sub = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font_title = ImageFont.load_default()
        font_sub = ImageFont.load_default()
    # measure & center
    bbox = d.textbbox((0, 0), title, font=font_title)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((W - tw) / 2, H / 2 - th - 10), title, fill="#222", font=font_title)
    bbox2 = d.textbbox((0, 0), subtitle, font=font_sub)
    sw = bbox2[2] - bbox2[0]
    d.text(((W - sw) / 2, H / 2 + 14), subtitle, fill="#555", font=font_sub)
    # small icon stripe
    d.rectangle([(60, H - 60), (W - 60, H - 40)], fill=accent)
    img.save(path)


def main() -> None:
    for fname, title, sub, color in ITEMS:
        make_image(IMG_DIR / fname, title, sub, color)
    print(f"Generated {len(ITEMS)} images in {IMG_DIR}")


if __name__ == "__main__":
    main()
