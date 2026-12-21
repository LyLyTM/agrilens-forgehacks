"""SQLite lot registry: register a photo, get a passport, verify later.

Local-first by design: one SQLite file + normalized images on disk
(EXIF/GPS stripped by the pipeline), no accounts, nothing leaves the
machine. Registration compares the new photo against every earlier
lot and stores the strongest match *with its measured distances* —
the passport says "similar to lot X at distance …", never "fraud".
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .pipeline import Fingerprint, compare, fingerprint
from .pricing import price_range
from .quality import quality_indicators

SCHEMA = """
CREATE TABLE IF NOT EXISTS lots (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    crop TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    quality TEXT NOT NULL,
    grade TEXT NOT NULL,
    price TEXT NOT NULL,
    best_match TEXT,
    image_file TEXT NOT NULL,
    stored_image_sha256 TEXT,
    passport_hash TEXT
);
CREATE INDEX IF NOT EXISTS idx_lots_sha ON lots(sha256);
"""

_VERDICT_RANK = {"duplicate": 2, "suspicious": 1, "new": 0}

# Fields sealed by passport_hash: editing any of them in the DB (grade,
# price, match, timestamps...) breaks the hash, so a passport shown in a
# dispute can be checked against what was registered.
_SEALED_FIELDS = ("id", "created_at", "crop", "note", "sha256",
                  "fingerprint", "quality", "grade", "price",
                  "best_match", "image_file", "stored_image_sha256")


def passport_hash(passport: dict) -> str:
    core = {k: passport.get(k) for k in _SEALED_FIELDS}
    blob = json.dumps(core, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()


def _fp_from_dict(d: dict) -> Fingerprint:
    return Fingerprint(
        sha256=d["sha256"],
        dhash=int(d["dhash"], 16),
        phash=int(d["phash"], 16),
        segments=[int(s, 16) for s in d["segments"]],
        histogram=d.get("histogram", []),
        windows=[(int(a, 16), int(b, 16)) for a, b in d.get("windows", [])],
    )


class LotStore:
    def __init__(self, db_path: str | Path, data_dir: str | Path):
        self.db_path = Path(db_path)
        self.data_dir = Path(data_dir)
        (self.data_dir / "images").mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)
            cols = {r[1] for r in c.execute("PRAGMA table_info(lots)")}
            for col in ("stored_image_sha256", "passport_hash"):
                if col not in cols:  # pre-integrity DB: migrate in place
                    c.execute(f"ALTER TABLE lots ADD COLUMN {col} TEXT")

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.execute("PRAGMA busy_timeout=10000")
        conn.row_factory = sqlite3.Row
        return conn

    def _best_match(self, fp) -> dict | None:
        """Strongest match against registered lots, distances included."""
        best = None
        with self._conn() as c:
            rows = c.execute(
                "SELECT id, fingerprint FROM lots ORDER BY created_at"
            ).fetchall()
        for row in rows:
            m = compare(_fp_from_dict(json.loads(row["fingerprint"])), fp)
            cand = {"lot_id": row["id"], **asdict(m), "explain": m.explain()}
            if best is None or (
                _VERDICT_RANK[m.verdict], -(m.dhash_dist + m.phash_dist)
            ) > (
                _VERDICT_RANK[best["verdict"]],
                -(best["dhash_dist"] + best["phash_dist"]),
            ):
                best = cand
        if best is not None and best["verdict"] == "new":
            best = {**best, "note": "Closest earlier lot is still 'new' "
                    "(no reuse signal); distances kept for transparency."}
        return best

    def check(self, data: bytes, crop: str = "generic") -> dict:
        """Analyze a seller's photo WITHOUT registering it.

        The buyer-side flow: paste a photo from a chat listing and see
        the preliminary grade, price range and reuse check before any
        money moves. Nothing is stored.
        """
        fp, img = fingerprint(data)
        quality = quality_indicators(img)
        return {
            "stored": False,
            "sha256": fp.sha256,
            "quality": quality,
            "grade": quality["grade"],
            "price": price_range(crop, quality["grade"]),
            "best_match": self._best_match(fp),
        }

    def register(self, data: bytes, crop: str = "generic",
                 note: str = "") -> dict:
        """Analyze + compare + store one lot photo; return its passport."""
        fp, img = fingerprint(data)
        quality = quality_indicators(img)
        price = price_range(crop, quality["grade"])
        best = self._best_match(fp)

        lot_id = secrets.token_hex(6)
        created = datetime.now(timezone.utc).isoformat(timespec="seconds")
        image_file = f"{fp.sha256[:16]}-{lot_id}.jpg"
        # Normalized copy only: re-encoded fresh, so no EXIF/GPS survives.
        img_path = self.data_dir / "images" / image_file
        img.save(img_path, "JPEG", quality=88)
        stored_sha = hashlib.sha256(img_path.read_bytes()).hexdigest()

        passport = {
            "id": lot_id,
            "created_at": created,
            "crop": price["crop"],
            "note": note,
            "sha256": fp.sha256,
            "fingerprint": fp.to_dict(),
            "quality": quality,
            "grade": quality["grade"],
            "price": price,
            "best_match": best,
            "image_file": image_file,
            "stored_image_sha256": stored_sha,
        }
        passport["passport_hash"] = passport_hash(passport)
        with self._conn() as c:
            c.execute(
                "INSERT INTO lots (id, created_at, crop, note, sha256,"
                " fingerprint, quality, grade, price, best_match,"
                " image_file, stored_image_sha256, passport_hash)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (lot_id, created, passport["crop"], note, fp.sha256,
                 json.dumps(passport["fingerprint"]), json.dumps(quality),
                 quality["grade"], json.dumps(price),
                 json.dumps(best) if best else None, image_file,
                 stored_sha, passport["passport_hash"]),
            )
        return passport

    def verify_integrity(self, lot_id: str) -> dict | None:
        """Recompute both seals; tampering with image or DB breaks one."""
        p = self.get(lot_id)
        if not p:
            return None
        if not p.get("passport_hash") or not p.get("stored_image_sha256"):
            return {"lot_id": lot_id, "ok": False,
                    "reason": "legacy passport registered before "
                              "integrity sealing; cannot verify"}
        img = self.image_path(lot_id)
        image_ok = bool(img) and hashlib.sha256(
            img.read_bytes()).hexdigest() == p["stored_image_sha256"]
        hash_ok = passport_hash(p) == p["passport_hash"]
        return {"lot_id": lot_id, "ok": image_ok and hash_ok,
                "stored_image_ok": image_ok,
                "passport_hash_ok": hash_ok,
                "stored_image_sha256": p["stored_image_sha256"],
                "passport_hash": p["passport_hash"]}

    def get(self, lot_id: str) -> dict | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM lots WHERE id=?",
                            (lot_id,)).fetchone()
        return self._row_to_passport(row) if row else None

    def list(self, limit: int = 100) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM lots ORDER BY created_at DESC LIMIT ?",
                (limit,)).fetchall()
        return [self._row_to_passport(r) for r in rows]

    def image_path(self, lot_id: str) -> Path | None:
        p = self.get(lot_id)
        if not p:
            return None
        # image_file comes from the DB: a tampered row must not turn
        # /lots/{id}/image into an arbitrary-file read.
        images = (self.data_dir / "images").resolve()
        path = (images / p["image_file"]).resolve()
        if path.parent != images:
            return None
        return path if path.exists() else None

    @staticmethod
    def _row_to_passport(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "crop": row["crop"],
            "note": row["note"],
            "sha256": row["sha256"],
            "fingerprint": json.loads(row["fingerprint"]),
            "quality": json.loads(row["quality"]),
            "grade": row["grade"],
            "price": json.loads(row["price"]),
            "best_match": json.loads(row["best_match"])
            if row["best_match"] else None,
            "image_file": row["image_file"],
            "stored_image_sha256": row["stored_image_sha256"],
            "passport_hash": row["passport_hash"],
        }
