"""Transparent reference price ranges (illustrative, editable).

The table below is a *demonstration* assumption, not market data: it
exists so a passport can show a range with its assumptions stated,
instead of one magic number. Every passport carries the disclaimer
and the exact table row used, so a trader can replace the table with
their own local prices (edit CROPS or pass a custom table).
"""
from __future__ import annotations

# Illustrative VND/kg by crop and preliminary grade (demo assumptions,
# Mekong Delta farm-gate order of magnitude; NOT a price feed).
CROPS: dict[str, dict] = {
    "mango":        {"label_en": "Mango",        "label_vi": "Xoài",
                     "A": 45000, "B": 32000, "C": 20000},
    "dragon_fruit": {"label_en": "Dragon fruit", "label_vi": "Thanh long",
                     "A": 28000, "B": 20000, "C": 12000},
    "pomelo":       {"label_en": "Pomelo",       "label_vi": "Bưởi",
                     "A": 38000, "B": 27000, "C": 16000},
    "lime":         {"label_en": "Lime",         "label_vi": "Chanh",
                     "A": 22000, "B": 15000, "C": 9000},
    "generic":      {"label_en": "Produce (generic)", "label_vi": "Nông sản (chung)",
                     "A": 30000, "B": 21000, "C": 13000},
}

RANGE_FRACTION = 0.15  # ±15% around the grade price, never a single figure


def price_range(crop: str, grade: str, table: dict | None = None) -> dict:
    """Return the reference range for a crop/grade with assumptions."""
    table = table or CROPS
    key = crop if crop in table else "generic"
    row = table[key]
    grade = grade if grade in ("A", "B", "C") else "C"
    mid = int(row[grade])
    lo = int(round(mid * (1 - RANGE_FRACTION) / 500) * 500)
    hi = int(round(mid * (1 + RANGE_FRACTION) / 500) * 500)
    return {
        "crop": key,
        "label_en": row["label_en"],
        "label_vi": row["label_vi"],
        "grade": grade,
        "currency": "VND",
        "unit": "kg",
        "mid_vnd_per_kg": mid,
        "low_vnd_per_kg": lo,
        "high_vnd_per_kg": hi,
        "assumption": (
            f"Illustrative demo table: {row['label_en']} grade {grade} = "
            f"{mid:,} VND/kg, range ±{int(RANGE_FRACTION * 100)}%. "
            "Not market data — replace with local prices before trading."
        ),
    }
