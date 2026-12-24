#!/usr/bin/env python3
"""Render the ForgeHacks demo video (docs/demo.mp4) from a real demo run.

Every number shown comes from actually seeding the demo registry and
registering the reused photo in this process — nothing is typed in by
hand except the measured validation summary already published in the
README. Slides are captioned (no voice track) so the video works muted;
docs/DEMO_VIDEO.md carries the matching narration script.

Usage: python3 tools/make_demo_video.py   (needs ffmpeg on PATH)
"""
from __future__ import annotations

import json
import subprocess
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
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_DIRS[0] if bold else FONT_DIRS[1]
    return ImageFont.truetype(path, size)


def slide(title: str, lines: list[str], seconds: float,
          image: Image.Image | None = None,
          title_color=ACCENT) -> tuple[Image.Image, float]:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    text_w = 760 if image else 1120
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
        thumb = image.resize((400, 400))
        img.paste(thumb, (810, 150))
        d.rectangle([810, 150, 1210, 550], outline=ACCENT, width=3)
    d.text((70, H - 52), "AgriLens AI · ForgeHacks Dec 2026 · "
           "demo lots are labeled synthetic",
           font=font(20), fill=(160, 175, 160))
    return img, seconds


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="agrilens-video-"))
    store = LotStore(tmp / "db.sqlite", tmp)
    passports = seed_demo(store)
    first, reused = passports[0], passports[-1]
    match = reused.get("best_match") or {}
    price = first.get("price") or {}
    quality = first.get("quality") or {}

    lot_imgs = [synthetic_lot(seed, base) for _, seed, base in
                [(None, 101, (245, 180, 60)), (None, 202, (220, 60, 110)),
                 (None, 303, (170, 210, 90)), (None, 404, (90, 180, 70))]]

    slides = [
        slide("AgriLens AI", [
            "A lot passport for smallholder produce trading",
            "in Vietnam's Mekong Delta.",
            "",
            "One phone photo -> preliminary grade, reuse check,",
            "reference price range, QR verification page.",
            "",
            "Track: AI for Social Good",
        ], 9),
        slide("The problem", [
            "Lots are sold from phone photos.",
            "No shared evidence of quality -> price disputes.",
            "A good photo can be re-listed for a bad lot,",
            "cropped and recompressed so it looks new.",
            "",
            "AgriLens gives both sides the same evidence,",
            "with measured numbers instead of accusations.",
        ], 11),
        slide("Register a lot", [
            f"Lot {first['id']} · {first['crop']}",
            f"Preliminary grade: {first.get('grade')}",
            f"Freshness {quality.get('freshness')} · "
            f"sharpness {quality.get('sharpness')}",
            f"Reference price: {price.get('low_vnd_per_kg'):,}–"
            f"{price.get('high_vnd_per_kg'):,} VND/kg "
            f"(illustrative, ±15%)",
            "",
            "Fingerprint: dHash + pHash, multi-window,",
            "mirrored and quarter-turn variants included.",
        ], 12, image=lot_imgs[0]),
        slide("The reused photo is flagged", [
            "Same lot photo, center-cropped to 80%",
            "and recompressed at JPEG q60, re-registered:",
            "",
            f"Verdict: {match.get('verdict')}",
            f"Closest match: lot {match.get('lot_id')}",
            f"dHash distance {match.get('dhash_dist')}/64 · "
            f"pHash {match.get('phash_dist')}/64",
            "",
            "Distances are always shown — never a bare",
            "'fraud' verdict. A human still decides.",
        ], 13, image=lot_imgs[0].crop((48, 48, 432, 432)),
            title_color=WARN),
        slide("Buyer check + QR passport", [
            "POST /check: a buyer analyzes the seller's photo",
            "before money moves — nothing is stored.",
            "",
            "Every passport gets a QR code opening a public",
            "verify page, sealed by SHA-256 hashes of the",
            "stored photo and all passport fields.",
            "Edit the photo or the grade later -> seal breaks.",
        ], 12, image=lot_imgs[1]),
        slide("Measured, not claimed", [
            "7/7 basic transforms detected 20/20 lots,",
            "10/10 disguised transforms (offset crop, flip,",
            "90/180° rotation...) 20/20, false positives 0/190.",
            "",
            "11 real market photos: 17/17 transforms 11/11,",
            "false positives 0/55.",
            "",
            "~84 ms per photo, fully offline, no LLM API.",
        ], 13),
        slide("How the AI works", [
            "A computer-vision pipeline, not an LLM wrapper:",
            "multi-window dHash/pHash fingerprints, 3x3 segment",
            "hashes, HSV histogram, Laplacian sharpness and",
            "relative dark-spot detection.",
            "",
            "Classical CV on purpose: no pretrained model,",
            "no AI API — anyone can re-run it offline on a",
            "modest laptop and audit every number it prints.",
        ], 15),
        slide("Honest limits", [
            "Grade is preliminary from one photo —",
            "not a certification. Busy backgrounds and",
            "dark crates can mislead it; capture guidance",
            "and a retake gate are built in.",
            "",
            "Price table is an illustrative demo assumption,",
            "printed on every passport.",
        ], 11, image=lot_imgs[2]),
        slide("Offline CLI for the field", [
            "No signal at the weighing point? The same checks",
            "run from the terminal:",
            "",
            "python -m agrilens register photo.jpg --crop mango",
            "python -m agrilens check seller-photo.jpg",
            "python -m agrilens verify <lot-id>",
            "",
            "Exit code 2 when a reused photo is flagged,",
            "--json for scripts, CSV export for cooperatives.",
        ], 14),
        slide("Verify it yourself", [
            "Eight reproducible test suites ship in the repo:",
            "variants, adversarial disguises, quality ladders,",
            "store/API, CLI, demo/export, hardening, benchmark.",
            "",
            "python tools/run_all_tests.py",
            "",
            "Latest full run: 8/8 PASS. Hostile uploads (tiny or",
            "decompression-bomb photos) are rejected from the",
            "file header, before any decoding happens.",
        ], 15),
        slide("Try it in one minute", [
            "git clone github.com/LyLyTM/agrilens-forgehacks",
            "pip install -r requirements.txt",
            "python -m agrilens demo",
            "python app.py",
            "",
            "Offline CLI, Docker, CSV export for cooperatives.",
            "All code written new in the ForgeHacks window;",
            "AI coding tools disclosed in the README.",
        ], 11, image=lot_imgs[3]),
    ]

    frames = tmp / "frames"
    frames.mkdir()
    concat = []
    for i, (img, seconds) in enumerate(slides):
        p = frames / f"slide{i:02d}.png"
        img.save(p)
        concat.append(f"file '{p}'\nduration {seconds}")
    concat.append(f"file '{frames}/slide{len(slides)-1:02d}.png'")
    listing = tmp / "concat.txt"
    listing.write_text("\n".join(concat) + "\n")

    out = Path(__file__).resolve().parent.parent / "docs" / "demo.mp4"
    out.parent.mkdir(exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
         "-vf", "fps=30,format=yuv420p", "-c:v", "libx264",
         "-preset", "medium", "-crf", "23", "-movflags", "+faststart",
         str(out)],
        check=True, capture_output=True, text=True)
    total = sum(s for _, s in slides)
    print(f"wrote {out} ({out.stat().st_size/1e6:.1f} MB, ~{total:.0f}s)")
    print("reused verdict:", match.get("verdict"),
          "match:", json.dumps(match))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
