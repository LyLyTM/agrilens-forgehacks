#!/usr/bin/env python3
"""AgriLens local server — stdlib only, `python app.py` and it runs.

Routes:
  GET  /                  upload page (EN + VI labels)
  POST /lots?crop=mango&note=...   raw image bytes -> passport JSON
  POST /check?crop=mango          analyze a seller photo, store nothing
  GET  /lots              list passports (JSON)
  GET  /lots/{id}         one passport (JSON)
  GET  /lots/{id}/image   normalized photo (EXIF/GPS stripped)
  GET  /lots/{id}/qr.svg  QR code (SVG) linking to the verify page
  GET  /lots/{id}/integrity  recompute image + passport seals (JSON)
  GET  /verify/{id}       public verification page (QR target)
  GET  /health            {"ok": true}

No accounts, no external calls: SQLite + images stay in ./data.
"""
from __future__ import annotations

import argparse
import html
import json
import io
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import qrcode
import qrcode.image.svg

from agrilens.pricing import CROPS
from agrilens.store import LotStore

BASE = Path(__file__).resolve().parent
STORE = LotStore(os.environ.get("AGRILENS_DB", BASE / "data" / "agrilens.db"),
                 os.environ.get("AGRILENS_DATA", BASE / "data"))

_CROP_OPTIONS = "".join(
    f'<option value="{k}">{v["label_en"]} · {v["label_vi"]}</option>'
    for k, v in CROPS.items())

INDEX_HTML = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AgriLens — lot passport</title>
<style>body{{font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;
padding:0 1rem;line-height:1.5}} .card{{border:1px solid #ccc;border-radius:12px;
padding:1rem;margin:1rem 0}} img{{max-width:100%;border-radius:8px}}
.warn{{color:#8a5a00}} pre{{white-space:pre-wrap;word-break:break-word}}</style>
</head><body>
<h1>🌾 AgriLens — lot passport</h1>
<p>Register a produce-lot photo: get a preliminary, explainable grade,
a reuse check against earlier lots with measured distances, and a
transparent reference price range.<br>
<em>Đăng ký ảnh lô nông sản: hạng sơ bộ có giải thích, kiểm tra ảnh
dùng lại kèm số đo, khoảng giá tham khảo minh bạch.</em></p>
<div class="card">
<label>Crop · Loại hàng <select id="crop">{_CROP_OPTIONS}</select></label><br><br>
<label>Note · Ghi chú <input id="note" size="32"
 placeholder="e.g. orchard A, harvested today"></label><br><br>
<input type="file" id="photo" accept="image/*">
<button id="go">Register lot · Đăng ký lô</button>
<button id="check">Check only, don't register · Chỉ kiểm tra</button>
<p>For a judgeable grade, fill the frame with one crop in even
daylight; dark crates, deep shadow and busy backgrounds are read as
dark spots (measured on real market photos, see
docs/REAL_PHOTO_VALIDATION.md).<br>
<em>Để hạng đọc được: chụp một loại hàng chiếm gần hết khung, sáng
đều; sọt đen, bóng tối sâu và nền rối bị đọc thành vết tối.</em></p>
<p class="warn">Preliminary grade from photo only — not a certification.
Inspect the lot in person before trading.</p>
</div>
<div id="out"></div>
<script>
const out = document.getElementById('out');
const run = async (mode) => {{
  const f = document.getElementById('photo').files[0];
  if (!f) {{ out.textContent = 'Choose a photo first.'; return; }}
  out.textContent = 'Analyzing locally…';
  const q = new URLSearchParams({{crop: crop.value, note: note.value}});
  const r = await fetch('/' + mode + '?' + q, {{method: 'POST', body: f}});
  const p = await r.json();
  if (!r.ok) {{ out.textContent = 'Error: ' + (p.error || r.status); return; }}
  const m = p.best_match;
  const head = mode === 'check'
    ? `<h2>Check only (not registered) — grade ${{p.grade}}</h2>`
    : `<h2>Passport ${{p.id}} — grade ${{p.grade}}</h2><img src="/lots/${{p.id}}/image">`;
  const qr = mode === 'check' ? '' :
    `<p><img src="/lots/${{p.id}}/qr.svg" style="width:160px;height:160px"
    alt="QR to verification page"><br>
    <a href="/verify/${{p.id}}">Public verification page · Trang xác minh</a></p>`;
  out.innerHTML = `<div class="card">${{head}}
    <p>Quality score ${{p.quality.score}}/100 · sharpness ${{p.quality.sharpness}}
    · freshness ${{p.quality.freshness}} · uniformity ${{p.quality.color_uniformity}}
    · exposure ${{p.quality.exposure}}</p>
    ${{p.quality.retake_reasons && p.quality.retake_reasons.length
      ? `<p class="warn">⚠ Retake recommended: ${{p.quality.retake_reasons.join('; ')}}</p>` : ''}}
    <p>Reuse check: ${{m ? m.explain + ' (lot ' + m.lot_id + ')' : 'first lot registered'}}</p>
    <p>Reference price: ${{p.price.low_vnd_per_kg.toLocaleString()}}–${{p.price.high_vnd_per_kg.toLocaleString()}}
    VND/kg<br><small>${{p.price.assumption}}</small></p>
    ${{qr}}</div>`;
}};
document.getElementById('go').onclick = () => run('lots');
document.getElementById('check').onclick = () => run('check');
</script></body></html>"""


def verify_html(p: dict, integrity: dict | None = None) -> str:
    q, price, m = p["quality"], p["price"], p["best_match"]
    seal = ""
    if integrity:
        state = ("✓ seals intact — stored photo and passport fields "
                 "match registration" if integrity.get("ok") else
                 "⚠ seal check failed — record may have been altered "
                 "after registration")
        seal = f"<p><b>Integrity:</b> {html.escape(state)}<br>" \
               f"<small>Passport hash <code>" \
               f"{html.escape((p.get('passport_hash') or '')[:16])}…</code>" \
               f"</small></p>"
    match = (html.escape(m["explain"]) + f' (lot {html.escape(m["lot_id"])})'
             if m else "First lot registered — nothing to compare yet.")
    retake = ""
    if q.get("retake_reasons"):
        retake = ('<p class="warn">⚠ Photo quality: retake recommended — '
                  + html.escape("; ".join(q["retake_reasons"])) + "</p>")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AgriLens verify {html.escape(p['id'])}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:640px;margin:2rem auto;
padding:0 1rem;line-height:1.5}} img{{max-width:100%;border-radius:8px}}
.warn{{color:#8a5a00}}</style></head><body>
<h1>🌾 Lot passport {html.escape(p['id'])}</h1>
<img src="/lots/{html.escape(p['id'])}/image" alt="lot photo">
<p><b>{html.escape(price['label_en'])} · {html.escape(price['label_vi'])}</b>
— preliminary grade <b>{html.escape(p['grade'])}</b> (score {q['score']}/100)<br>
Sharpness {q['sharpness']} · Freshness {q['freshness']} ·
Color uniformity {q['color_uniformity']} · Exposure {q['exposure']}</p>
{retake}
<p>Registered {html.escape(p['created_at'])} (UTC)<br>
Photo SHA-256 <code>{html.escape(p['sha256'][:16])}…</code></p>
<p><b>Reuse check:</b> {match}</p>
{seal}
<p><b>Reference price:</b> {price['low_vnd_per_kg']:,}–{price['high_vnd_per_kg']:,}
VND/kg<br><small>{html.escape(price['assumption'])}</small></p>
<p><img src="/lots/{html.escape(p['id'])}/qr.svg" alt="QR to this page"
style="width:160px;height:160px"><br><small>Scan to open this passport ·
Quét để mở hộ chiếu lô này</small></p>
<p class="warn">Preliminary grade from photo only — not a certification.
Inspect the lot in person before trading.<br>
Hạng sơ bộ từ ảnh — không phải chứng nhận. Kiểm tra lô trực tiếp trước khi giao dịch.</p>
</body></html>"""


def qr_svg(verify_url: str) -> bytes:
    """QR (SVG bytes) encoding the public verification URL."""
    img = qrcode.make(verify_url,
                      image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, allow_nan=False).encode(),
                   "application/json")

    def do_GET(self) -> None:  # noqa: N802 (http.server API)
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path == "/":
            self._send(200, INDEX_HTML.encode(), "text/html; charset=utf-8")
        elif path == "/health":
            self._json(200, {"ok": True})
        elif path == "/lots":
            self._json(200, STORE.list())
        elif path.startswith("/lots/") and path.endswith("/qr.svg"):
            lot_id = path.split("/")[2]
            if STORE.get(lot_id):
                host = self.headers.get("Host", "")
                # Host is attacker-controlled; only echo a plain
                # host[:port] into the QR code, never arbitrary text.
                if not re.fullmatch(r"[A-Za-z0-9.\-]+(:\d{1,5})?", host):
                    host = "127.0.0.1:8000"
                base = os.environ.get(
                    "AGRILENS_PUBLIC_BASE", f"http://{host}")
                self._send(200, qr_svg(f"{base.rstrip('/')}/verify/{lot_id}"),
                           "image/svg+xml")
            else:
                self._json(404, {"error": "lot not found"})
        elif path.startswith("/lots/") and path.endswith("/integrity"):
            result = STORE.verify_integrity(path.split("/")[2])
            self._json(200 if result else 404,
                       result or {"error": "lot not found"})
        elif path.startswith("/lots/") and path.endswith("/image"):
            img = STORE.image_path(path.split("/")[2])
            if img:
                self._send(200, img.read_bytes(), "image/jpeg")
            else:
                self._json(404, {"error": "lot not found"})
        elif path.startswith("/lots/"):
            p = STORE.get(path.split("/")[2])
            self._json(200 if p else 404, p or {"error": "lot not found"})
        elif path.startswith("/verify/"):
            p = STORE.get(path.split("/")[2])
            if p:
                self._send(200, verify_html(
                    p, STORE.verify_integrity(p["id"])).encode(),
                           "text/html; charset=utf-8")
            else:
                self._json(404, {"error": "lot not found"})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        route = parsed.path.rstrip("/")
        if route not in ("/lots", "/check"):
            self._json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._json(400, {"error": "bad Content-Length"})
            return
        if length <= 0 or length > 20 * 1024 * 1024:
            self._json(400, {"error": "send raw image bytes (max 20 MB)"})
            return
        qs = parse_qs(parsed.query)
        try:
            data = self.rfile.read(length)
            crop = (qs.get("crop") or ["generic"])[0]
            passport = (STORE.check(data, crop=crop) if route == "/check"
                        else STORE.register(
                            data, crop=crop,
                            note=(qs.get("note") or [""])[0][:200]))
        except Exception as exc:  # unreadable image etc. — say so plainly
            self._json(422, {"error": f"could not analyze image: {exc}"})
            return
        self._json(200 if route == "/check" else 201, passport)

    def log_message(self, *args) -> None:  # keep demo output clean
        pass


def main() -> None:
    ap = argparse.ArgumentParser(description="AgriLens local server")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    print(f"AgriLens on http://{args.host}:{args.port} (data in ./data)")
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
