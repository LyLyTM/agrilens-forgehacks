"""Store + pricing + HTTP API checks. Run: python tests/test_store_api.py"""
import io
import json
import os
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_variants import synthetic_lot, to_bytes  # noqa: E402
from agrilens.pricing import price_range  # noqa: E402
from agrilens.store import LotStore  # noqa: E402


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        store = LotStore(Path(tmp) / "t.db", Path(tmp) / "data")
        img_a, img_b = synthetic_lot(101), synthetic_lot(202)

        p1 = store.register(to_bytes(img_a), crop="mango", note="orchard A")
        assert p1["best_match"] is None, p1
        assert p1["grade"] in "ABC" and p1["price"]["crop"] == "mango"
        assert p1["price"]["low_vnd_per_kg"] < p1["price"]["high_vnd_per_kg"]

        # Same photo, recompressed + cropped: must flag against lot 1.
        variant = img_a.crop((48, 48, 432, 432))
        p2 = store.register(to_bytes(variant, quality=60), crop="mango")
        assert p2["best_match"]["lot_id"] == p1["id"], p2["best_match"]
        assert p2["best_match"]["verdict"] in ("duplicate", "suspicious"), p2

        # A different lot stays "new" (distances still reported).
        p3 = store.register(to_bytes(img_b), crop="pomelo")
        assert p3["best_match"]["verdict"] == "new", p3["best_match"]

        # Buyer-side check: flags reuse, stores nothing.
        chk = store.check(to_bytes(variant, quality=55), crop="mango")
        assert chk["stored"] is False
        assert chk["best_match"]["verdict"] in ("duplicate", "suspicious"), chk
        assert len(store.list()) == 3

        # Integrity seals: intact at registration, break on tampering.
        assert store.verify_integrity(p1["id"])["ok"] is True
        assert store.verify_integrity("nope") is None
        img_path = store.image_path(p3["id"])
        original = img_path.read_bytes()
        img_path.write_bytes(original + b"tamper")
        broken = store.verify_integrity(p3["id"])
        assert broken["ok"] is False and broken["stored_image_ok"] is False
        assert broken["passport_hash_ok"] is True
        img_path.write_bytes(original)
        assert store.verify_integrity(p3["id"])["ok"] is True
        import sqlite3
        with sqlite3.connect(store.db_path) as c:
            forged_grade = "C" if p2["grade"] != "C" else "A"
            c.execute("UPDATE lots SET grade=? WHERE id=?",
                      (forged_grade, p2["id"]))
        forged = store.verify_integrity(p2["id"])
        assert forged["ok"] is False and forged["passport_hash_ok"] is False
        assert forged["stored_image_ok"] is True

        assert store.get(p1["id"])["sha256"] == p1["sha256"]
        assert len(store.list()) == 3
        assert store.image_path(p1["id"]).exists()
        assert store.get("nope") is None

        # Unknown crop falls back to generic, never crashes.
        assert price_range("durian?", "A")["crop"] == "generic"

        # HTTP layer against the same store via env-pointed app module.
        os.environ["AGRILENS_DB"] = str(Path(tmp) / "api.db")
        os.environ["AGRILENS_DATA"] = str(Path(tmp) / "api-data")
        import app as app_module
        server = ThreadingHTTPServer(("127.0.0.1", 0), app_module.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            assert json.load(urllib.request.urlopen(base + "/health"))["ok"]
            req = urllib.request.Request(
                base + "/lots?crop=lime&note=api-test",
                data=to_bytes(synthetic_lot(303)), method="POST")
            with urllib.request.urlopen(req) as r:
                assert r.status == 201
                created = json.load(r)
            with urllib.request.urlopen(f"{base}/lots/{created['id']}") as r:
                assert json.load(r)["id"] == created["id"]
            with urllib.request.urlopen(f"{base}/verify/{created['id']}") as r:
                page = r.read().decode()
            assert "not a certification" in page and created["id"] in page
            assert "seals intact" in page
            with urllib.request.urlopen(
                    f"{base}/lots/{created['id']}/integrity") as r:
                seal = json.load(r)
            assert seal["ok"] is True and seal["passport_hash"]
            with urllib.request.urlopen(
                    f"{base}/lots/{created['id']}/image") as r:
                assert r.headers.get_content_type() == "image/jpeg"
                assert len(r.read()) > 1000
            # QR passport: SVG linking to the verify page; 404 unknown.
            with urllib.request.urlopen(
                    f"{base}/lots/{created['id']}/qr.svg") as r:
                assert r.headers.get_content_type() == "image/svg+xml"
                svg = r.read().decode()
            assert "<svg" in svg and "<path" in svg, svg[:200]
            assert f"/lots/{created['id']}/qr.svg" in page
            try:
                urllib.request.urlopen(base + "/lots/nope/qr.svg")
                raise AssertionError("QR for unknown lot was served")
            except urllib.error.HTTPError as e:
                assert e.code == 404
            # /check over HTTP: same photo flags itself, nothing stored.
            req = urllib.request.Request(
                base + "/check?crop=lime",
                data=to_bytes(synthetic_lot(303), quality=60), method="POST")
            with urllib.request.urlopen(req) as r:
                assert r.status == 200
                checked = json.load(r)
            assert checked["stored"] is False
            assert checked["best_match"]["lot_id"] == created["id"]
            assert checked["best_match"]["verdict"] in (
                "duplicate", "suspicious"), checked
            with urllib.request.urlopen(base + "/lots") as r:
                assert len(json.load(r)) == 1
            # Garbage bytes are rejected plainly, not stored.
            bad = urllib.request.Request(base + "/lots", data=b"not-an-image",
                                         method="POST")
            try:
                urllib.request.urlopen(bad)
                raise AssertionError("garbage upload was accepted")
            except urllib.error.HTTPError as e:
                assert e.code == 422
        finally:
            server.shutdown()
    print("STORE + PRICING + API CHECKS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
