"""One-command demo data so a judge can try AgriLens with no photos.

`python -m agrilens demo` registers a few clearly-labeled SYNTHETIC lots
(seeded, reproducible) plus one deliberately reused photo (cropped +
recompressed copy of the first lot) so the reuse flag, grades, QR/verify
pages and CSV export are all visible immediately. Synthetic lots are
labeled in their notes and never presented as field data.
"""
from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageDraw

from .store import LotStore

_DEMO_LOTS = (
    ("mango", 101, (245, 180, 60), "DEMO synthetic lot — not field data"),
    ("dragon_fruit", 202, (220, 60, 110), "DEMO synthetic lot — not field data"),
    ("pomelo", 303, (170, 210, 90), "DEMO synthetic lot — not field data"),
    ("lime", 404, (90, 180, 70), "DEMO synthetic lot — not field data"),
)


def synthetic_lot(seed: int, base: tuple[int, int, int],
                  size: int = 480) -> Image.Image:
    """Crate-like scene: dark background + many fruit-ish circles."""
    rng = np.random.default_rng(seed)
    # Mid-tone crate and fruit filling the frame, per the capture
    # guidance: a near-black background reads as bruising to the grade
    # pipeline (every demo lot graded C, freshness 0) and would teach
    # judges the opposite of the guidance on the upload page.
    img = Image.new("RGB", (size, size), (148, 128, 92))
    draw = ImageDraw.Draw(img)
    for _ in range(64):
        r = int(rng.integers(34, 66))
        x, y = (int(rng.integers(0, size)) for _ in range(2))
        jitter = rng.integers(-28, 29, size=3)
        color = tuple(int(min(255, max(0, c + j)))
                      for c, j in zip(base, jitter))
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)
        draw.ellipse([x - r // 3, y - r // 2, x, y - r // 5],
                      fill=tuple(min(255, c + 45) for c in color))
    return img


def _jpeg(img: Image.Image, quality: int = 90) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def seed_demo(store: LotStore) -> list[dict]:
    """Register demo lots + one reused-photo example; return passports."""
    passports = []
    first_img = None
    for crop, seed, base, note in _DEMO_LOTS:
        img = synthetic_lot(seed, base)
        if first_img is None:
            first_img = img
        passports.append(store.register(_jpeg(img), crop=crop, note=note))
    # The dispute scenario: the first lot's photo re-listed, center-cropped
    # to 80% and recompressed — must come back flagged, not "new".
    w, h = first_img.size
    reused = first_img.crop((w // 10, h // 10, 9 * w // 10, 9 * h // 10))
    passports.append(store.register(
        _jpeg(reused, quality=60), crop="mango",
        note="DEMO reused photo (crop+recompress of first lot) — "
             "expected to be flagged"))
    return passports
