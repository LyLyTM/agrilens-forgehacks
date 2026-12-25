#!/bin/bash
set -e
CHROME=$HOME/.cache/ms-playwright/chromium_headless_shell-1259/chrome-headless-shell-linux64/chrome-headless-shell
OUT=$HOME/workspace/your_files/video-demo-hackathon-v2
mkdir -p "$OUT"
declare -A NAMES=( [creditclock-en]=CreditClock-demo-EN-v2.mp4 [creditclock-vi]=CreditClock-demo-VI-v2.mp4 [agrilens-en]=AgriLens-demo-EN-v2.mp4 [agrilens-vi]=AgriLens-demo-VI-v2.mp4 [campusdoc-en]=CampusDoc-demo-EN-v2.mp4 [campusdoc-vi]=CampusDoc-demo-VI-v2.mp4 )
for id in creditclock-en creditclock-vi agrilens-en agrilens-vi campusdoc-en campusdoc-vi; do
  echo "=== $id ==="
  npx remotion render src/index.ts $id "$OUT/${NAMES[$id]}" --browser-executable=$CHROME --concurrency=2 --image-format=jpeg --jpeg-quality=88 --codec=h264 --crf=18 --audio-codec=aac 2>&1 | tail -4
done
ls -lh "$OUT"
