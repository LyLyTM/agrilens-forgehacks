"""Hardening checks (22/12): hostile / degenerate uploads and DB rows.

Run: python tests/test_hardening.py
Found by stress-testing, not by reading: a 1x1 photo produced a NaN
score (invalid JSON for the browser), and a 20 MB upload could still
decode to gigapixels before the 512px thumbnail.
"""
import io
import json
import os
import socket
import sqlite3
import struct
import sys
import tempfile
import threading
import urllib.request
import zlib
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_variants import synthetic_lot, to_bytes  # noqa: E402
from PIL import Image  # noqa: E402
from agrilens.pipeline import fingerprint, load_normalized  # noqa: E402
from agrilens.quality import quality_indicators  # noqa: E402
from agrilens.store import LotStore  # noqa: E402


def png_claiming(w: int, h: int) -> bytes:
    """A real 64x64 PNG whose IHDR is patched to claim w x h.

    The pixel data stays 64x64, so a rejection can only have come
    from reading the header dimensions before decoding.
    """
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (10, 20, 30)).save(buf, "PNG")
    data = bytearray(buf.getvalue())
    struct.pack_into(">II", data, 16, w, h)  # IHDR width/height
    crc = zlib.crc32(bytes(data[12:29])) & 0xFFFFFFFF
    struct.pack_into(">I", data, 29, crc)
    return bytes(data)


def main() -> int:
    # Tiny photos: rejected with a plain reason, never a NaN passport.
    for size in [(1, 1), (2, 2), (31, 200), (200, 8)]:
        buf = io.BytesIO()
        Image.new("RGB", size, (200, 100, 50)).save(buf, "PNG")
        try:
            load_normalized(buf.getvalue())
            raise AssertionError(f"{size} photo was accepted")
        except ValueError as exc:
            assert "too small" in str(exc), exc
    # Quality math itself must stay finite even if called directly.
    q = quality_indicators(Image.new("RGB", (1, 1), (200, 100, 50)))
    json.dumps(q, allow_nan=False)  # raises on NaN/inf
    assert q["sharpness"] == 0.0

    # Decompression bomb: rejected from the header, before decode
    # (pixel data is really 64x64, yet the reason given is size).
    # Above Pillow's own ~179 MP bomb limit the error is normalized
    # to the same plain ValueError instead of a Pillow exception.
    try:
        load_normalized(png_claiming(20000, 20000))
        raise AssertionError("400 MP header was accepted")
    except ValueError as exc:
        assert "too large" in str(exc), exc
    try:
        load_normalized(png_claiming(10000, 10000))
        raise AssertionError("100 MP header was accepted")
    except ValueError as exc:
        assert "MP" in str(exc), exc

    # A normal phone-size photo still works end to end.
    fp, img = fingerprint(to_bytes(synthetic_lot(777)))
    assert max(img.size) <= 512

    with tempfile.TemporaryDirectory() as tmp:
        store = LotStore(Path(tmp) / "t.db", Path(tmp) / "data")
        p = store.register(to_bytes(synthetic_lot(888)), crop="mango")
        assert store.verify_integrity(p["id"])["ok"] is True
        # Tampered DB row pointing outside images/: no file served,
        # integrity reports broken instead of reading the target.
        secret = Path(tmp) / "secret.txt"
        secret.write_text("not a lot photo")
        with sqlite3.connect(store.db_path) as c:
            c.execute("UPDATE lots SET image_file=? WHERE id=?",
                      ("../../secret.txt", p["id"]))
        assert store.image_path(p["id"]) is None
        assert store.verify_integrity(p["id"])["ok"] is False

        # HTTP: malformed Content-Length gets a 400, not a dead thread;
        # a hostile Host header is not echoed into the QR code.
        os.environ["AGRILENS_DB"] = str(Path(tmp) / "api.db")
        os.environ["AGRILENS_DATA"] = str(Path(tmp) / "api-data")
        import app as app_module
        server = ThreadingHTTPServer(("127.0.0.1", 0), app_module.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.server_address[1]
        base = f"http://127.0.0.1:{port}"
        try:
            req = urllib.request.Request(
                base + "/lots?crop=lime",
                data=to_bytes(synthetic_lot(999)), method="POST")
            with urllib.request.urlopen(req) as r:
                created = json.load(r)
            with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
                s.sendall(b"POST /lots HTTP/1.1\r\nHost: x\r\n"
                          b"Connection: close\r\n"
                          b"Content-Length: not-a-number\r\n\r\n")
                chunks = []
                while True:
                    chunk = s.recv(4096)
                    if not chunk:
                        break
                    chunks.append(chunk)
                resp = b"".join(chunks).decode(errors="replace")
            assert " 400 " in resp.splitlines()[0], resp.splitlines()[0]
            assert "bad Content-Length" in resp
            # Server still alive after the malformed request.
            assert json.load(urllib.request.urlopen(base + "/health"))["ok"]
            req = urllib.request.Request(
                f"{base}/lots/{created['id']}/qr.svg",
                headers={"Host": "evil.example@attacker.test"})
            with urllib.request.urlopen(req) as r:
                svg = r.read().decode()
            assert "attacker" not in svg and "<svg" in svg
            # Tiny upload over HTTP: plain 422, nothing stored.
            buf = io.BytesIO()
            Image.new("RGB", (4, 4)).save(buf, "PNG")
            bad = urllib.request.Request(base + "/lots", data=buf.getvalue(),
                                         method="POST")
            try:
                urllib.request.urlopen(bad)
                raise AssertionError("tiny upload was accepted")
            except urllib.error.HTTPError as e:
                assert e.code == 422
                assert "too small" in e.read().decode()
            with urllib.request.urlopen(base + "/lots") as r:
                assert len(json.load(r)) == 1
        finally:
            server.shutdown()
    print("HARDENING CHECKS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
