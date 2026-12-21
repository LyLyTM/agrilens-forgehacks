"""Adversarial reuse transforms: how a seller disguises a reused photo.

Measured 2026-12-21 against the first fingerprint (center-crop windows
only): offset crops 0/20, horizontal flip 1/20, 90/180-degree rotation
0/20, 60% center crop 6/20 detected. The fingerprint now also covers
corner crops, the mirrored photo and quarter turns; this test keeps
those holes closed and re-measures false positives for the enlarged
window set. Run: python tests/test_adversarial.py
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agrilens.pipeline import compare, fingerprint  # noqa: E402
from test_variants import synthetic_lot, to_bytes  # noqa: E402


def _watermark(im: Image.Image) -> Image.Image:
    im = im.copy()
    d = ImageDraw.Draw(im)
    d.rectangle([0, im.height - 40, im.width, im.height], fill=(255, 255, 255))
    d.text((10, im.height - 30), "SHOP ABC 0909", fill=(0, 0, 0))
    return im


TRANSFORMS = {
    "crop_offset_80": lambda im: im.crop(
        (0, 0, int(im.width * .8), int(im.height * .8))),
    "crop_offset_70": lambda im: im.crop(
        (int(im.width * .3), int(im.height * .3), im.width, im.height)),
    "crop_60_center": lambda im: im.crop(
        (int(im.width * .2), int(im.height * .2),
         int(im.width * .8), int(im.height * .8))),
    "flip_horizontal": ImageOps.mirror,
    "rotate_90": lambda im: im.rotate(90, expand=True),
    "rotate_180": lambda im: im.rotate(180),
    "watermark_bar": _watermark,
    "screenshot_border": lambda im: ImageOps.expand(im, border=40,
                                                    fill=(20, 20, 20)),
    "saturation_150": lambda im: ImageEnhance.Color(im).enhance(1.5),
    "contrast_130": lambda im: ImageEnhance.Contrast(im).enhance(1.3),
}


def main() -> int:
    lots = [synthetic_lot(seed) for seed in range(20)]
    fps = [fingerprint(to_bytes(im))[0] for im in lots]

    print(f"{'transform':<18} {'detected':>9} {'mean dHash':>11} {'mean pHash':>11}")
    failures = 0
    for name, fn in TRANSFORMS.items():
        detected, dds, pds = 0, [], []
        for im, fp in zip(lots, fps):
            m = compare(fp, fingerprint(to_bytes(fn(im)))[0])
            detected += m.verdict in ("duplicate", "suspicious")
            dds.append(m.dhash_dist)
            pds.append(m.phash_dist)
        print(f"{name:<18} {detected:>6}/20 {np.mean(dds):>11.1f} "
              f"{np.mean(pds):>11.1f}")
        failures += 20 - detected

    fp_count = pairs = 0
    for i in range(20):
        for j in range(i + 1, 20):
            pairs += 1
            fp_count += compare(fps[i], fps[j]).verdict != "new"
    print(f"false positives on {pairs} distinct-lot pairs: {fp_count}")

    assert failures == 0, f"{failures} adversarial transform(s) not detected"
    assert fp_count == 0, f"{fp_count} false positive(s)"
    print("ALL CHECKS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
