"""Preliminary, explainable quality indicators from a single photo.

Every indicator is reported separately (0-100) so a buyer/seller can see
*why* a grade was suggested. This is a photo-based preliminary grade,
never a certification: the UI and README say so everywhere.
"""
from __future__ import annotations

import numpy as np
from PIL import Image


def _laplacian_variance(gray: np.ndarray) -> float:
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0  # too small to judge; empty slice var() would be NaN
    lap = (-4 * gray[1:-1, 1:-1] + gray[:-2, 1:-1] + gray[2:, 1:-1]
           + gray[1:-1, :-2] + gray[1:-1, 2:])
    return float(lap.var())


def quality_indicators(img: Image.Image) -> dict:
    """Return indicators + preliminary grade A/B/C with reasons."""
    rgb = np.asarray(img, dtype=np.float64)
    hsv = np.asarray(img.convert("HSV"), dtype=np.float64)
    gray = rgb.mean(axis=2)

    # Sharpness: variance of Laplacian, log-scaled. Measured on synthetic
    # lots: sharp var ~150-650, blur r=0.5 ~50, r=1 ~5, r=2 ~1, so
    # log10(var+1)/3*100 gives a gradient (~75/57/27/10) with no cliff.
    sharp_raw = _laplacian_variance(gray)
    sharpness = float(np.clip(np.log10(sharp_raw + 1) / 3.0 * 100, 0, 100))

    # Dark/bruised spots: dark AND desaturated pixels (rot/bruise proxy),
    # dark *relative to the scene median* so a merely underexposed photo
    # is not read as one giant bruise (absolute V<70 gave freshness 0 at
    # 0.6x brightness in calibration tests).
    median_v = float(np.median(hsv[:, :, 2]))
    # Floor at 45: when bruising covers much of the frame the median
    # itself drops, and an unfloored relative threshold stops counting
    # the bruises (freshness bounced back to 95 at heavy bruising).
    dark_threshold = float(np.clip(0.5 * median_v, 45.0, 90.0))
    dark_spot_ratio = float(((hsv[:, :, 2] < dark_threshold)
                             & (hsv[:, :, 1] < 90)).mean())
    freshness = float(np.clip(100 - dark_spot_ratio * 500, 0, 100))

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
    exposure = float(np.clip(100 - abs(median_v - 140) / 1.4, 0, 100))

    # Freshness carries the most weight: bruising is the lot-quality
    # signal; the rest mostly measure photo quality.
    score = 0.40 * freshness + 0.20 * uniformity + 0.20 * sharpness + 0.20 * exposure
    grade = "A" if score >= 75 else ("B" if score >= 55 else "C")

    # Photo-quality gate: a blown-out or badly blurred photo must not
    # earn grade A (calibration: 2.2x brightness scored A before this).
    # Cap at B and say why, so the seller retakes instead of trading on
    # a photo nobody can judge.
    retake_reasons = []
    if exposure < 65:  # median V outside ~[90, 190]: color not judgeable
        retake_reasons.append("exposure too " + ("low" if median_v < 140 else "high")
                              + " to judge color — retake in even daylight")
    if sharpness < 20:
        retake_reasons.append("photo too blurry to judge surface — retake steady, closer")
    grade_capped = bool(retake_reasons) and grade == "A"
    if grade_capped:
        grade = "B"

    return {
        "sharpness": round(sharpness, 1),
        "freshness": round(freshness, 1),
        "color_uniformity": round(uniformity, 1),
        "exposure": round(exposure, 1),
        "dark_spot_ratio": round(dark_spot_ratio, 4),
        "score": round(float(score), 1),
        "grade": grade,
        "grade_capped": grade_capped,
        "photo_quality": "retake_recommended" if retake_reasons else "ok",
        "retake_reasons": retake_reasons,
        "note": "Preliminary grade from photo only — not a certification. "
                "Inspect the lot in person before trading.",
    }
