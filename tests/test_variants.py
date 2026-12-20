"""Variant-detection measurements on synthetic lot photos.

Generates 20 distinct synthetic 'lot' images (seeded, reproducible),
applies the transformations a reused photo typically undergoes, and
reports detection rates + false positives. Run: python tests/test_variants.py
"""
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agrilens.pipeline import compare, fingerprint  # noqa: E402
from agrilens.quality import quality_indicators  # noqa: E402


def synthetic_lot(seed: int, size: int = 480) -> Image.Image:
    """A crate-like scene: background + many fruit-ish circles, seeded."""
    rng = np.random.default_rng(seed)
    base = rng.integers(60, 120, size=3)
    img = np.tile(base, (size, size, 1)).astype(np.float64)
    img += rng.normal(0, 6, img.shape)
    hue = rng.uniform(0, 1)
    for _ in range(90):
        cx, cy = rng.uniform(0, size, 2)
        r = rng.uniform(18, 42)
        yy, xx = np.mgrid[0:size, 0:size]
        mask = (xx - cx) ** 2 + (yy - cy) ** 2 < r ** 2
        color = np.array([
            120 + 110 * np.cos(2 * np.pi * hue),
            120 + 110 * np.cos(2 * np.pi * (hue + 1 / 3)),
            120 + 110 * np.cos(2 * np.pi * (hue + 2 / 3)),
        ]) * rng.uniform(0.75, 1.1)
        shade = 1 - 0.35 * ((xx - cx) ** 2 + (yy - cy) ** 2) / r ** 2
        for ch in range(3):
            img[:, :, ch] = np.where(mask, color[ch] * shade, img[:, :, ch])
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def to_bytes(img: Image.Image, fmt="JPEG", quality=92) -> bytes:
    buf = io.BytesIO()
    img.save(buf, fmt, quality=quality)
    return buf.getvalue()


VARIANTS = {
    "jpeg_q60": lambda im: Image.open(io.BytesIO(to_bytes(im, quality=60))),
    "resize_50": lambda im: im.resize((im.width // 2, im.height // 2)),
    "crop_80": lambda im: im.crop((int(im.width * .1), int(im.height * .1),
                                    int(im.width * .9), int(im.height * .9))),
    "bright_+20": lambda im: ImageEnhance.Brightness(im).enhance(1.2),
    "bright_-20": lambda im: ImageEnhance.Brightness(im).enhance(0.8),
    "rotate_3deg": lambda im: im.rotate(3, resample=Image.BILINEAR, expand=False),
    "blur_rephoto": lambda im: im.filter(ImageFilter.GaussianBlur(1.2)),
}


def main() -> int:
    lots = [synthetic_lot(seed) for seed in range(20)]
    fps = [fingerprint(to_bytes(im))[0] for im in lots]

    print(f"{'variant':<14} {'detected':>9} {'mean dHash':>11} {'mean pHash':>11} {'mean seg/9':>11}")
    failures = 0
    for name, fn in VARIANTS.items():
        detected, dds, pds, segs = 0, [], [], []
        for im, fp in zip(lots, fps):
            vfp, _ = fingerprint(to_bytes(fn(im)))
            m = compare(fp, vfp)
            detected += m.verdict in ("duplicate", "suspicious")
            dds.append(m.dhash_dist); pds.append(m.phash_dist); segs.append(m.segment_matches)
        print(f"{name:<14} {detected:>6}/20 {np.mean(dds):>11.1f} {np.mean(pds):>11.1f} {np.mean(segs):>11.1f}")
        failures += 20 - detected

    fp_count = pairs = 0
    for i in range(20):
        for j in range(i + 1, 20):
            pairs += 1
            fp_count += compare(fps[i], fps[j]).verdict != "new"
    print(f"false positives on {pairs} distinct-lot pairs: {fp_count}")

    q = quality_indicators(lots[0])
    print("quality sample:", q)
    assert failures == 0, f"{failures} variant(s) not detected"
    assert fp_count == 0, f"{fp_count} false positive(s)"
    print("ALL CHECKS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
