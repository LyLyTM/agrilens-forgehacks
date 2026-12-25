# Hackathon demo videos v2 — Remotion (React + TypeScript)

Remake of the CreditClock / AgriLens AI / CampusDoc AI demo videos as
1920×1080 motion graphics rendered with **Remotion** (React + TypeScript,
Vite tooling in the same project), real product UI screenshots, English and
Vietnamese neural voice-over (edge-tts: en-US-AriaNeural / vi-VN-HoaiMyNeural),
matching subtitles (CampusDoc VI keeps English subtitles per Cosmo rules),
and a soft synthesized background pad.

- `src/scenes.json` — script, on-screen copy, EN/VI narration per scene
- `scripts/tts.py` — generates per-scene voice MP3s + `src/timings.json`
  (scene length = longer narration + 1.1s, so visuals match both voices)
- `src/Video.tsx` — composition; `src/Root.tsx` — 6 compositions
- `scripts/render.sh` — renders all 6 MP4s

Render one: `npx remotion render src/index.ts agrilens-en out.mp4 --browser-executable=<chrome-headless-shell>`
(Remotion's own Chrome download stalled on this VM, so the cached Playwright
Chromium headless shell is passed explicitly.)

Remotion is free for individuals and small teams; check remotion.dev/license
before commercial use at scale. GPUI / Rust renderers were considered and
skipped: Remotion rendered fine and matched the React/TypeScript workflow.

Final render path used: Remotion `renderStill` per scene (56 stills, bundle
once) + ffmpeg slow-pan/fade segments + voice/music mix (`scripts/stills.mjs`,
`scripts/compose.py`). Full frame-by-frame Remotion render also works via
`scripts/render.sh` but was ~20 min/video on this 1.5-CPU VM with browser
crashes, so stills+ffmpeg produced the shipped MP4s.
