"""Preliminary, explainable quality indicators from a single photo.

Every indicator is reported separately (0-100) so a buyer/seller can see
*why* a grade was suggested. This is a photo-based preliminary grade,
never a certification: the UI and README say so everywhere.
"""
from __future__ import annotations

import numpy as np
from PIL import Image


def _laplacian_variance(gray: np.ndarray) -> float:
    lap = (-4 * gray[1:-1, 1:-1] + gray[:-2, 1:-1] + gray[2:, 1:-1]
           + gray[1:-1, :-2] + gray[1:-1, 2:])
    return float(lap.var())


def quality_indicators(img: Image.Image) -> dict:
    """Return indicators + preliminary grade A/B/C with reasons."""
    rgb = np.asarray(img, dtype=np.float64)
    hsv = np.asarray(img.convert("HSV"), dtype=np.float64)
    gray = rgb.mean(axis=2)

    # Sharpness: variance of Laplacian, log-scaled (blurry < ~50, sharp > ~500).
    sharp_raw = _laplacian_variance(gray)
    sharpness = float(np.clip((np.log10(sharp_raw + 1) - 1.0) / 2.0 * 100, 0, 100))

    # Dark/bruised spots: dark AND desaturated pixels (rot/bruise proxy).
    dark_spot_ratio = float(((hsv[:, :, 2] < 70) & (hsv[:, :, 1] < 90)).mean())
    freshness = float(np.clip(100 - dark_spot_ratio * 400, 0, 100))

    # Color uniformity: circular std of hue over saturated pixels only.
    sat_mask = hsv[:, :, 1] > 80
    if sat_mask.sum() > 100:
        angles = hsv[:, :, 0][sat_mask] / 255.0 * 2 * np.pi
        r = np.abs(np.exp(1j * angles).mean())
        hue_std_deg = float(np.degrees(np.sqrt(max(0.0, -2 * np.log(max(r, 1e-9))))))
    else:
        hue_std_deg = 90.0
    uniformity = float(np.clip(100 - hue_std_deg * 1.5, 0, 100))

    # Exposure: median brightness near mid-range is best for judging color.
    median_v = float(np.median(hsv[:, :, 2]))
    exposure = float(np.clip(100 - abs(median_v - 140) / 1.4, 0, 100))

    score = 0.30 * freshness + 0.25 * uniformity + 0.25 * sharpness + 0.20 * exposure
    grade = "A" if score >= 75 else ("B" if score >= 55 else "C")

    return {
        "sharpness": round(sharpness, 1),
        "freshness": round(freshness, 1),
        "color_uniformity": round(uniformity, 1),
        "exposure": round(exposure, 1),
        "dark_spot_ratio": round(dark_spot_ratio, 4),
        "score": round(float(score), 1),
        "grade": grade,
        "note": "Preliminary grade from photo only — not a certification. "
                "Inspect the lot in person before trading.",
    }
