#!/usr/bin/env python3
"""Render Devpost gallery PNGs (docs/gallery/) from a real demo run.

Same honesty rule as the demo video: every grade, price and distance
shown comes from seeding the demo registry in this process; demo lots
are labeled synthetic on every image. Validation totals are the ones
already published in the README / docs/REAL_PHOTO_VALIDATION.md.

Usage: python3 tools/make_gallery.py
"""
from __future__ import annotations

import sys
import tempfile
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw, ImageFont

from agrilens.demo import seed_demo, synthetic_lot
from agrilens.store import LotStore

W, H = 1280, 720
BG = (18, 32, 24)
FG = (240, 246, 238)
ACCENT = (126, 211, 129)
WARN = (255, 183, 77)
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(BOLD if bold else REG, size)


def card(title: str, lines: list[str],
         image: Image.Image | None = None,
         title_color=ACCENT) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    y = 70
    for chunk in textwrap.wrap(title, width=34 if image else 46):
        d.text((70, y), chunk, font=font(46, True), fill=title_color)
        y += 58
    y += 18
    for line in lines:
        if not line:
            y += 16
            continue
        for chunk in textwrap.wrap(line, width=44 if image else 72):
            d.text((70, y), chunk, font=font(30), fill=FG)
            y += 42
    if image is not None:
        img.paste(image.resize((400, 400)), (810, 150))
        d.rectangle([810, 150, 1210, 550], outline=ACCENT, width=3)
    d.text((70, H - 52),
           "AgriLens AI · ForgeHacks Dec 2026 · demo lots are labeled synthetic",
           font=font(20), fill=(160, 175, 160))
    return img


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="agrilens-gallery-"))
    store = LotStore(tmp / "db.sqlite", tmp)
    passports = seed_demo(store)
    first, reused = passports[0], passports[-1]
    match = reused.get("best_match") or {}
    price = first.get("price") or {}
    quality = first.get("quality") or {}
    if match.get("verdict") not in ("duplicate", "suspicious"):
        raise SystemExit(f"demo reuse not flagged: {match!r}")

    mango = synthetic_lot(101, (245, 180, 60))
    dragon = synthetic_lot(202, (220, 60, 110))
    cards = {
        "01-lot-passport.png": card("One photo, one lot passport", [
            f"Lot {first['id']} · {first['crop']}",
            f"Preliminary grade: {first.get('grade')} "
            f"(freshness {quality.get('freshness')}, "
            f"sharpness {quality.get('sharpness')})",
            f"Reference price: {price.get('low_vnd_per_kg'):,}–"
            f"{price.get('high_vnd_per_kg'):,} VND/kg",
            "(illustrative ±15% table, printed on the passport)",
            "",
            "Explainable indicators, never a bare verdict.",
            "QR opens a public verify page.",
        ], image=mango),
        "02-reused-photo-flagged.png": card("Reused photo? Flagged, measured", [
            "First lot's photo re-listed: center-cropped",
            "to 80%, recompressed at JPEG q60.",
            "",
            f"Verdict: {match.get('verdict')}",
            f"Closest match: lot {match.get('lot_id')}",
            f"dHash distance {match.get('dhash_dist')}/64 · "
            f"pHash {match.get('phash_dist')}/64",
            "",
            "Distances shown — a human still decides.",
        ], image=mango.crop((48, 48, 432, 432)), title_color=WARN),
        "03-buyer-check-qr.png": card("Buyer check + QR passport", [
            "POST /check analyzes the seller's photo",
            "before money moves — nothing is stored.",
            "",
            "Every passport is sealed with SHA-256 of",
            "the stored photo + a hash over all fields.",
            "Edit the photo or grade later -> seal breaks.",
            "",
            "Runs fully offline: stdlib server + SQLite.",
        ], image=dragon),
        "04-measured-validation.png": card("Measured, not claimed", [
            "7/7 basic transforms detected 20/20 lots;",
            "10/10 disguised transforms (offset crop, flip,",
            "90/180° rotation, watermark…) 20/20;",
            "false positives 0/190 distinct-lot pairs.",
            "",
            "11 real market photos: 17/17 transforms 11/11,",
            "false positives 0/55.",
            "",
            "~84 ms per photo, no pretrained model, no API.",
        ]),
    }
    out = Path(__file__).resolve().parent.parent / "docs" / "gallery"
    out.mkdir(parents=True, exist_ok=True)
    for name, img in cards.items():
        img.save(out / name)
        print("wrote", out / name)
    print("reused verdict:", match.get("verdict"), match)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
