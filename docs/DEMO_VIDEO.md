# Demo video — AgriLens AI (ForgeHacks)

`docs/demo.mp4` (2:37, English voice-over with subtitles, works
muted) is the exact cut submitted to ForgeHacks. It is a Remotion
motion-graphics render (source in `docs/video-src/`, script in
`docs/video-src/src/scenes.json`) over real product screenshots:
every grade, price and distance on screen comes from seeding the
demo registry. Demo lots are labeled synthetic in the video and in
their passport notes — never presented as field data.

The earlier captioned cut can still be regenerated from a real
demo run (regenerate after any pipeline change so numbers stay
true):

```bash
python3 tools/make_demo_video.py   # needs ffmpeg
```

## Narration script (if recording a voice-over instead)

1. **AgriLens AI** — a lot passport for smallholder produce trading in
   Vietnam's Mekong Delta. One phone photo becomes a preliminary
   grade, a reuse check, a reference price range and a QR verification
   page. Track: AI for Social Good.
2. **The problem** — lots are sold from phone photos. With no shared
   evidence of quality, price disputes erupt, and a good photo can be
   re-listed for a bad lot, cropped and recompressed so it looks new.
   AgriLens gives both sides the same evidence, with measured numbers
   instead of accusations.
3. **Register a lot** — the passport shows the preliminary grade with
   every indicator behind it, and a transparent reference price range
   whose assumptions are printed on the passport.
4. **The reused photo is flagged** — the same photo, center-cropped
   and recompressed, comes back as a duplicate of the original lot
   with the measured hash distances shown. Never a bare "fraud"
   verdict; a human still decides.
5. **Buyer check + QR passport** — a buyer can analyze the seller's
   photo before money moves, storing nothing. Every passport carries
   a QR code to a public verify page, sealed by SHA-256 hashes:
   editing the stored photo or the grade afterwards breaks the seal.
6. **Measured, not claimed** — 7/7 basic and 10/10 disguised
   transforms detected on synthetic lots with zero false positives;
   17/17 transforms on 11 real market photos, also zero false
   positives. About 84 ms per photo, fully offline, no LLM API.
7. **How the AI works** — a computer-vision pipeline, not an LLM
   wrapper: multi-window dHash/pHash fingerprints, segment hashes,
   HSV histogram, sharpness and dark-spot detection. Classical CV on
   purpose — no pretrained model, no AI API, fully auditable offline.
8. **Honest limits** — the grade is preliminary from one photo, not a
   certification; busy backgrounds can mislead it, so capture
   guidance and a retake gate are built in. The price table is an
   illustrative demo assumption.
9. **Offline CLI** — register, check and verify from the terminal
   with no signal at the weighing point; exit code 2 flags a reused
   photo, `--json` and CSV export serve scripts and cooperatives.
10. **Verify it yourself** — eight reproducible test suites ship in
    the repo; `python tools/run_all_tests.py` passes 8/8, including
    hardening tests that reject hostile uploads from the file header.
11. **Try it** — clone the repo, `python -m agrilens demo`, then
   `python app.py`. All code was written new in the ForgeHacks build
   window; AI coding tools are disclosed in the README.
