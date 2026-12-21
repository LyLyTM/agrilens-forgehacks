"""Quality-grade calibration on synthetic degradation ladders.

The grade must move the right way when a lot photo gets worse, and a
bad *photo* (blurry, blown out, underexposed) must not be read as a
bad *lot* — or earn grade A. First calibration run found all three
failures: sharpness cliff 66->0 at blur r=1, freshness 0 for a merely
dark photo, grade A at 2.2x brightness. Run: python tests/test_quality.py
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agrilens.quality import quality_indicators  # noqa: E402
from test_variants import synthetic_lot  # noqa: E402

LOTS = [synthetic_lot(seed) for seed in range(10)]


def bruised(img: Image.Image, n_spots: int, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    a = np.asarray(img).astype(float)
    size = img.width
    yy, xx = np.mgrid[0:size, 0:size]
    for _ in range(n_spots):
        cx, cy = rng.uniform(0, size, 2)
        r = rng.uniform(10, 30)
        mask = (xx - cx) ** 2 + (yy - cy) ** 2 < r ** 2
        a[mask] = a[mask] * 0.15 + 20  # dark, desaturated rot proxy
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def mean_q(fn, key):
    return float(np.mean([quality_indicators(fn(im, i))[key]
                          for i, im in enumerate(LOTS)]))


def main() -> int:
    # Clean lots: no C grades, photo quality ok.
    clean = [quality_indicators(im) for im in LOTS]
    print("clean grades:", "".join(q["grade"] for q in clean),
          "mean score", round(np.mean([q["score"] for q in clean]), 1))
    assert all(q["grade"] in "AB" for q in clean)
    assert all(q["photo_quality"] == "ok" for q in clean)

    # Bruise ladder: freshness and score strictly decrease.
    fresh = [mean_q(lambda im, i, n=n: bruised(im, n, 100 + i), "freshness")
             for n in (0, 20, 60, 150)]
    scores = [mean_q(lambda im, i, n=n: bruised(im, n, 100 + i), "score")
              for n in (0, 20, 60, 150)]
    print("bruise freshness:", [round(x, 1) for x in fresh],
          "score:", [round(x, 1) for x in scores])
    assert all(a > b for a, b in zip(fresh, fresh[1:])), fresh
    assert all(a > b for a, b in zip(scores, scores[1:])), scores
    heavy = [quality_indicators(bruised(im, 150, 100 + i))["grade"]
             for i, im in enumerate(LOTS)]
    print("heavy-bruise grades:", "".join(heavy))
    assert heavy.count("C") >= 8, heavy

    # Blur ladder: sharpness strictly decreases, no cliff to 0 at r=1.
    sharp = [mean_q(lambda im, i, r=r: im.filter(ImageFilter.GaussianBlur(r))
                    if r else im, "sharpness") for r in (0, 0.5, 1, 2, 4)]
    print("blur sharpness:", [round(x, 1) for x in sharp])
    assert all(a > b for a, b in zip(sharp, sharp[1:])), sharp
    assert sharp[2] > 10, sharp  # r=1 still measurable, not a cliff

    # Underexposed photo: freshness must not collapse (dark != bruised),
    # but retake must be recommended and grade A withheld.
    dark = [quality_indicators(ImageEnhance.Brightness(im).enhance(0.6))
            for im in LOTS]
    print("dark 0.6x freshness mean",
          round(np.mean([q["freshness"] for q in dark]), 1),
          "grades:", "".join(q["grade"] for q in dark))
    assert np.mean([q["freshness"] for q in dark]) > 50
    # Most dark photos need a retake and lose grade A; a lot whose
    # median started high can still be judgeable at 0.6x.
    assert sum(q["photo_quality"] == "retake_recommended"
               for q in dark) >= 8
    assert sum(q["grade"] != "A" for q in dark) >= 8

    # Blown-out photo: never grade A, retake recommended.
    blown = [quality_indicators(ImageEnhance.Brightness(im).enhance(2.2))
             for im in LOTS]
    print("blown 2.2x grades:", "".join(q["grade"] for q in blown))
    assert all(q["grade"] != "A" for q in blown)
    assert all(q["retake_reasons"] for q in blown)

    print("ALL CHECKS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
