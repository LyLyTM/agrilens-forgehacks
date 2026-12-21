"""AgriLens vision pipeline — classical, local, explainable.

No pretrained models, no external APIs: Pillow + numpy only, so judges
can re-run everything offline. Build started 2026-12-21 00:00 Asia/Saigon
(ForgeHacks December 2026 build window).
"""
from __future__ import annotations

import hashlib
import io
import math
import warnings
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageOps
from PIL.Image import DecompressionBombError, DecompressionBombWarning


# A 20 MB upload can still decode to gigapixels (decompression bomb)
# and a 1x1 icon cannot be graded. Reject both from the header, before
# any pixel decode: phone photos are <= ~50 MP, a judgeable lot photo
# is at least a few dozen pixels on each side.
MAX_PIXELS = 60_000_000
MIN_SIDE = 32


def load_normalized(data: bytes) -> tuple[Image.Image, str]:
    """Open image bytes, fix EXIF orientation, drop metadata, resize.

    Returns (RGB image with long side <= 512, sha256 of original bytes).
    The stored copy carries no EXIF/GPS because it is re-encoded fresh.
    Raises ValueError with a plain reason for unusable photos.
    """
    sha = hashlib.sha256(data).hexdigest()
    try:
        # Our MAX_PIXELS check below is the gate; Pillow's warning at
        # its own lower limit would only alarm the CLI user.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DecompressionBombWarning)
            img = Image.open(io.BytesIO(data))  # header only; size known
    except DecompressionBombError as exc:
        raise ValueError(f"photo too large to decode safely: {exc}") from exc
    w, h = img.size
    if w * h > MAX_PIXELS:
        raise ValueError(
            f"photo is {w}x{h} ({w * h // 1_000_000} MP); "
            f"send at most {MAX_PIXELS // 1_000_000} MP")
    if min(w, h) < MIN_SIDE:
        raise ValueError(
            f"photo is {w}x{h}, too small to grade; "
            f"send at least {MIN_SIDE}px on each side")
    img.draft("RGB", (1024, 1024))  # JPEG: decode near target size
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((512, 512), Image.LANCZOS)
    return img, sha


def _gray(img: Image.Image, size: tuple[int, int]) -> np.ndarray:
    return np.asarray(img.convert("L").resize(size, Image.LANCZOS), dtype=np.float64)


def dhash(img: Image.Image, hash_size: int = 8) -> int:
    """Difference hash: horizontal gradient, hash_size^2 bits."""
    g = _gray(img, (hash_size + 1, hash_size))
    diff = g[:, 1:] > g[:, :-1]
    value = 0
    for bit in diff.flatten():
        value = (value << 1) | int(bit)
    return value


def phash(img: Image.Image, hash_size: int = 8, highfreq: int = 4) -> int:
    """Perceptual hash: 2D DCT of 32x32 grayscale, low-freq 8x8 vs median."""
    size = hash_size * highfreq
    g = _gray(img, (size, size))
    # DCT-II via matrix multiply (32x32 is tiny).
    n = size
    k = np.arange(n).reshape(-1, 1)
    basis = np.cos((2 * np.arange(n) + 1) * k * math.pi / (2 * n))
    dct = basis @ g @ basis.T
    low = dct[:hash_size, :hash_size]
    med = np.median(low[1:, 1:])  # exclude DC term influence on median
    value = 0
    for bit in (low > med).flatten():
        value = (value << 1) | int(bit)
    return value


def segment_hashes(img: Image.Image, grid: int = 3) -> list[int]:
    """dHash-16 of each grid cell — catches partially cropped re-use."""
    w, h = img.size
    out = []
    for row in range(grid):
        for col in range(grid):
            cell = img.crop((col * w // grid, row * h // grid,
                             (col + 1) * w // grid, (row + 1) * h // grid))
            out.append(dhash(cell, hash_size=4))
    return out


def hsv_histogram(img: Image.Image, h_bins: int = 12, s_bins: int = 4) -> list[float]:
    """Normalized HxS histogram (48 values) as a color sanity signal."""
    hsv = np.asarray(img.convert("HSV"), dtype=np.float64)
    h = (hsv[:, :, 0] / 256 * h_bins).astype(int).clip(0, h_bins - 1)
    s = (hsv[:, :, 1] / 256 * s_bins).astype(int).clip(0, s_bins - 1)
    hist = np.bincount((h * s_bins + s).ravel(), minlength=h_bins * s_bins)
    hist = hist.astype(np.float64)
    total = hist.sum()
    return (hist / total).tolist() if total else hist.tolist()


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def histogram_similarity(a: list[float], b: list[float]) -> float:
    """Histogram intersection in [0, 1]."""
    return float(sum(min(x, y) for x, y in zip(a, b)))


WINDOW_FRACTIONS = (1.0, 0.85, 0.7, 0.6)


def _center_crop(img: Image.Image, fraction: float) -> Image.Image:
    w, h = img.size
    cw, ch = int(w * fraction), int(h * fraction)
    x, y = (w - cw) // 2, (h - ch) // 2
    return img.crop((x, y, x + cw, y + ch))


def _window_images(img: Image.Image) -> list[Image.Image]:
    """Views a reused photo commonly arrives in (measured 2026-12-21).

    Center crops alone missed offset crops (0/20), horizontal flips
    (1/20) and 90/180-degree rotations (0/20) in adversarial tests, so
    the fingerprint also covers corner crops at 80%/70%, the mirrored
    photo, and quarter turns. Each view contributes one (dHash, pHash)
    pair; compare() takes the best pair distance, and the false-
    positive rate of the enlarged set is measured in the tests.
    """
    w, h = img.size
    views = [img if f == 1.0 else _center_crop(img, f)
             for f in WINDOW_FRACTIONS]
    for fraction in (0.8, 0.7):
        cw, ch = int(w * fraction), int(h * fraction)
        for x in (0, w - cw):
            for y in (0, h - ch):
                views.append(img.crop((x, y, x + cw, y + ch)))
    views.append(ImageOps.mirror(img))
    views.extend(img.rotate(angle, expand=True) for angle in (90, 180, 270))
    return views


@dataclass
class Fingerprint:
    sha256: str
    dhash: int
    phash: int
    segments: list[int]
    histogram: list[float] = field(default_factory=list)
    # (dhash, phash) of center-crop windows. A reused photo is often
    # cropped; storing windows of the original lets a cropped copy match
    # the corresponding window (measured: plain grid segments miss this).
    windows: list[tuple[int, int]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "sha256": self.sha256,
            "dhash": format(self.dhash, "016x"),
            "phash": format(self.phash, "016x"),
            "segments": [format(s, "04x") for s in self.segments],
            "histogram": [round(v, 4) for v in self.histogram],
            "windows": [[format(d, "016x"), format(p, "016x")]
                        for d, p in self.windows],
        }


def fingerprint(data: bytes) -> tuple[Fingerprint, Image.Image]:
    img, sha = load_normalized(data)
    windows = [(dhash(win), phash(win)) for win in _window_images(img)]
    fp = Fingerprint(
        sha256=sha,
        dhash=windows[0][0],
        phash=windows[0][1],
        segments=segment_hashes(img),
        histogram=hsv_histogram(img),
        windows=windows,
    )
    return fp, img


@dataclass
class MatchResult:
    verdict: str  # "duplicate" | "suspicious" | "new"
    dhash_dist: int
    phash_dist: int
    segment_matches: int  # of 9, cells within <=3 bits
    color_similarity: float

    def explain(self) -> str:
        return (
            f"{self.verdict}: dHash distance {self.dhash_dist}/64, "
            f"pHash distance {self.phash_dist}/64, "
            f"{self.segment_matches}/9 segments match, "
            f"color similarity {self.color_similarity:.2f}"
        )


# Initial thresholds from design; tuned against measured variant tests
# during the build window (see tests/ and README measurement table).
DUP_DHASH, DUP_PHASH = 6, 10
SUSPECT_DIST = 12
SEGMENT_BIT_TOLERANCE, SEGMENT_MIN_MATCHES = 3, 6


def compare(a: Fingerprint, b: Fingerprint) -> MatchResult:
    # Best distance over all window pairs (full / 85% / 70% center crops).
    pairs = [(hamming(ad, bd), hamming(ap, bp))
             for ad, ap in (a.windows or [(a.dhash, a.phash)])
             for bd, bp in (b.windows or [(b.dhash, b.phash)])]
    dd = min(p[0] for p in pairs)
    pd = min(p[1] for p in pairs)
    seg = sum(1 for x, y in zip(a.segments, b.segments)
              if hamming(x, y) <= SEGMENT_BIT_TOLERANCE)
    color = histogram_similarity(a.histogram, b.histogram)
    if a.sha256 == b.sha256 or (dd <= DUP_DHASH and pd <= DUP_PHASH):
        verdict = "duplicate"
    elif dd <= SUSPECT_DIST or pd <= SUSPECT_DIST or seg >= SEGMENT_MIN_MATCHES:
        verdict = "suspicious"
    else:
        verdict = "new"
    return MatchResult(verdict, dd, pd, seg, color)
