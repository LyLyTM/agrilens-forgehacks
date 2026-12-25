# AgriLens AI — lot passport for smallholder produce trading

ForgeHacks December 2026 · Track: AI for Social Good

Smallholders and traders in Vietnam's Mekong Delta sell produce lots from
phone photos. Price disputes erupt because there is no shared evidence of
quality, and no way to tell whether a photo was reused or edited.
AgriLens turns one lot photo into a **lot passport**: a preliminary,
explainable quality grade, a duplicate/reuse check against previously
registered lots with measured distances, a transparent reference price
range, and a QR code opening a public verification page.

## How it works (no LLM wrapper)

Everything runs locally with Python + Pillow + numpy — no pretrained
models, no external APIs — so anyone can re-run it offline:

1. **Normalize** — EXIF orientation fix, resize to 512px, strip GPS/EXIF
   from the stored copy, keep SHA-256 of the original.
2. **Fingerprint** — dHash-64 + pHash-64 (DCT) for the whole photo,
   3×3 segment dHash-16 grid (catches partial crops), HSV color
   histogram as a sanity signal.
3. **Match** — Hamming distances with published thresholds; results
   always show the measured distances ("similar to lot X at distance …"),
   never a bare "fraud" verdict.
4. **Preliminary grade** — sharpness (Laplacian variance), dark-spot
   ratio, hue uniformity, exposure → grade A/B/C with every indicator
   shown. Preliminary from photo only, not a certification.

## Origin & AI disclosure

- The AgriLens idea was first presented as a pitch deck (Adaptics
  Round 1, idea stage). **All code in this repository was written new
  during the ForgeHacks build window, starting 2026-12-21 00:00
  Asia/Saigon** (12:00 ET 2026-12-20).
- AI coding tools were used during development and are disclosed here
  and in the Devpost submission. Separately, the product's own AI/ML
  component is the computer-vision pipeline above: multi-window
  perceptual fingerprinting for reused-photo detection plus an
  explainable quality grader whose thresholds were calibrated on
  degradation ladders and adversarial transforms (see Measured
  validation). It is deliberately classical CV — no pretrained model
  and no LLM/API call at runtime — so it runs offline on modest
  hardware and every verdict shows its measured evidence.

## Run it

```bash
pip install -r requirements.txt
python app.py            # http://127.0.0.1:8000 — upload a lot photo
python tools/run_all_tests.py   # all 8 suites, one verdict line each
                                # (--quick skips the timing benchmark)
python tests/test_variants.py    # variant-detection measurements
python tests/test_store_api.py   # registry + pricing + HTTP API checks
python tests/test_adversarial.py # disguised-reuse transforms (flip/crop/rotate…)
python tests/test_quality.py     # grade calibration (bruise/blur/exposure ladders)
python tests/test_benchmark.py   # per-photo runtime benchmark
python tests/test_cli.py         # offline field CLI checks
python tests/test_demo_export.py # demo seeding + CSV export checks
python tests/test_hardening.py   # hostile/degenerate upload + DB-row checks
```

Offline field CLI (same SQLite registry, no server/network — for a
laptop at a collection point):

```bash
python -m agrilens register lot.jpg --crop mango --note "orchard A"
python -m agrilens check seller-photo.jpg --crop mango   # stores nothing
python -m agrilens list
python -m agrilens verify <lot-id>   # recompute integrity seals
python -m agrilens demo              # seed labeled synthetic demo lots
python -m agrilens export --out lots.csv   # cooperative record-keeping
```

`demo` registers four clearly-labeled synthetic lots plus one reused
photo (center-crop + recompress of the first lot) that must come back
flagged — so the reuse check, grades, QR/verify pages and CSV export
are visible in under a minute with no photos of your own. Demo lots
are labeled synthetic in their notes, never field data.

Exit code 2 means reuse was flagged (duplicate/suspicious), so shell
scripts can gate on it; `--json` prints the full passport. Or run the
demo server in Docker: `docker build -t agrilens . && docker run
-p 8000:8000 -v agrilens-data:/app/data agrilens`.

Stdlib HTTP server + SQLite (`./data`, gitignored): `POST /lots`
(raw image bytes, `?crop=mango&note=…`) returns the passport JSON,
`POST /check` analyzes a seller's photo (grade + price + reuse check)
without storing anything — the buyer-side flow before money moves.
`GET /lots/{id}` / `GET /lots` read passports back, `GET /verify/{id}` is
the public verification page, and `GET /lots/{id}/qr.svg` serves a QR
code (SVG) encoding that page's URL (set `AGRILENS_PUBLIC_BASE` when
deployed behind a public host). Nothing leaves the machine.

## Status

Day 1 (2026-12-21): vision pipeline + variant-detection measurements.
Day 2 work pulled forward the same morning: SQLite lot registry with
strongest-match reporting (measured distances, never a bare "fraud"
verdict), transparent reference price ranges (illustrative demo
table, ±15%, assumptions printed on every passport), stdlib API +
upload page + public verify page, all covered by
`tests/test_store_api.py`. QR passport (SVG endpoint + shown on the upload result and verify
page, covered by the API test) was pulled forward the same morning;
buyer-side `/check` mode (analyze without registering) added the
same morning. Integrity seals added 2026-12-21: every passport stores
the SHA-256 of the stored (EXIF-stripped) photo plus a `passport_hash`
sealing all passport fields; `GET /lots/{id}/integrity` recomputes
both, so editing the stored photo or a DB field (grade, price, match)
after registration is detectable — the verify page shows the seal
state. Covered by tamper tests in `tests/test_store_api.py`.
Adversarial hardening 2026-12-21: disguised-reuse transforms first
measured offset crops 0/20, horizontal flip 1/20, 90/180-degree
rotation 0/20 and 60% center crop 6/20 detected; the fingerprint now
also covers corner crops (80%/70%), a 60% center window, the mirrored
photo and quarter turns — all 10 adversarial transforms now detect
20/20 with false positives still 0/190 (`tests/test_adversarial.py`).
Grade calibration 2026-12-21 (`tests/test_quality.py`, degradation
ladders on 10 synthetic lots): first run exposed a sharpness cliff
(66→0 at blur r=1), freshness 0 for a merely underexposed photo, and
grade A at 2.2x brightness. Fixed with a gradient sharpness scale,
scene-relative dark-spot threshold (floored, so heavy bruising cannot
hide itself), freshness-weighted scoring, and a photo-quality gate —
blurry/blown-out/underexposed photos are capped at grade B with a
"retake recommended" reason on the passport and verify page. After
the fix: bruise ladder freshness 100→81→40→0, heavy bruising grades
C 10/10, blur sharpness 76→59→25→10→6, dark-photo freshness stays
100 with retake flagged, blown-out photos never grade A.
Real-photo validation 2026-12-21 (`docs/REAL_PHOTO_VALIDATION.md`):
on 11 public market photos, all 17 reuse transforms (basic +
adversarial) detected 11/11 with false positives 0/55 distinct pairs
(nearest distinct pair distance 15 vs suspicious threshold 12). The
preliminary grade is scene-sensitive on real photos — dark crates/
shadow read as bruising (mango in black crates: grade C), watermelon
stripes score hue uniformity 0, and sharpness saturates at 100 — so
the upload page now gives capture guidance (one crop filling the
frame, even daylight) and the grade stays labeled preliminary.
Offline field CLI (`python -m agrilens register/check/list/show/verify`,
exit 2 on reuse flag, `--json` for scripting) + Dockerfile with health
check and data volume added 2026-12-21, covered by `tests/test_cli.py`.
One-command demo seeding (`demo`, labeled synthetic lots + a reused-
photo example that must flag) and CSV registry export (`export`) for
cooperative record-keeping added 2026-12-21, covered by
`tests/test_demo_export.py`. Upload hardening 2026-12-22
(`tests/test_hardening.py`): photos under 32px/side or over 60 MP are
rejected from the header before decoding (a 1x1 photo previously
produced a NaN score; a small file can still claim gigapixels), a
tampered DB row cannot point the image endpoint outside the images
folder, a hostile Host header is not echoed into the QR code, and a
malformed Content-Length gets a plain 400. Submission deadline
2026-12-28 00:00 Asia/Saigon.

## Measured variant detection (2026-12-21, synthetic lots)

20 seeded synthetic lot images; each variant must be flagged
duplicate/suspicious, distinct lots must stay "new"
(`tests/test_variants.py`, reproducible):

| Variant | Detected | Mean dHash dist | Mean pHash dist |
|---|---|---|---|
| JPEG q60 recompress | 20/20 | 0.0 | 0.0 |
| Resize 50% | 20/20 | 0.0 | 0.0 |
| Center crop 80% | 20/20 | 3.5 | 4.0 |
| Brightness +20% | 20/20 | 0.0 | 0.0 |
| Brightness −20% | 20/20 | 0.0 | 0.0 |
| Rotate 3° | 20/20 | 2.9 | 3.2 |
| Blur (re-photo proxy) | 20/20 | 0.0 | 0.0 |

False positives: 0 / 190 distinct-lot pairs. Note: the first version
missed center-crop entirely (0/20, segment grid misaligns); fixed by
storing center-crop window fingerprints (100% / 85% / 70%) and taking
the best window-pair distance. The same transforms on 11 real market
photos also detected 11/11 each with 0/55 false positives — see
`docs/REAL_PHOTO_VALIDATION.md`, including where the preliminary
grade is weak on real scenes.

## Runtime (2026-12-21, `tests/test_benchmark.py`)

Measured on the build machine, synthetic lots: fingerprint ~56 ms +
quality indicators ~28 ms per 480px photo (~84 ms end to end); a
phone-sized 3000×2000 JPEG (514 KB) takes ~247 ms + ~15 ms. One
pairwise compare costs ~0.5 ms, so checking a seller's photo against
1,000 registered lots is ~0.5 s of compare time with a plain linear
scan — no index or server needed at cooperative scale, and the whole
pipeline runs offline on modest hardware.

## Demo video

`docs/demo.mp4` (2:37, English voice-over with subtitles — the same
cut submitted to ForgeHacks) walks through the problem,
registering a lot, the reused-photo flag with measured distances,
buyer check + QR passport, measured results, how the CV pipeline
works, honest limits, the offline CLI and how judges can re-run
all eight test suites. It is a Remotion motion-graphics render
(source in `docs/video-src/`) over real product screenshots; every
grade, price and distance on screen comes from seeding the demo
registry; narration script in `docs/video-src/src/scenes.json`.
Demo lots are labeled synthetic throughout, never field data. The
synthetic demo scenes follow the capture guidance (fruit filling the
frame, mid-tone crate): an earlier near-black background graded every
demo lot C with freshness 0, teaching the opposite of the guidance.

## Gallery

Devpost gallery images in `docs/gallery/` (lot passport, reused-photo
flag, buyer check + QR, measured validation), rendered from a real
demo run by `tools/make_gallery.py` with the same honesty rule as the
video: numbers come from the seeded demo registry, demo lots labeled
synthetic on every image.

![Lot passport](docs/gallery/01-lot-passport.png)
![Reused photo flagged](docs/gallery/02-reused-photo-flagged.png)
![Buyer check + QR passport](docs/gallery/03-buyer-check-qr.png)
![Measured validation](docs/gallery/04-measured-validation.png)

## License

MIT — see `LICENSE`. Verified 2026-12-22 from a fresh clone with a
clean virtualenv (`pip install -r requirements.txt`): all 8 test
suites pass, `python -m agrilens demo` seeds and flags the reused
photo, and `python app.py` serves HTTP 200.
