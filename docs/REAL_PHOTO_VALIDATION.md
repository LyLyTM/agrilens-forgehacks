# Real-photo validation — 2026-12-21

First check of the pipeline on real market photographs instead of the
seeded synthetic lots used in `tests/`. Eleven public produce-lot
photos (banana ×2, durian, mango, orange ×2, pineapple, rambutan,
tomato, watermelon ×2; mostly Vietnamese market scenes) were
downloaded for local measurement only — the images are **not**
redistributed in this repository. Source image URLs are listed at the
end so the run can be repeated.

## Reuse detection: holds on real photos

Each photo was transformed the way a reused seller photo arrives, and
the transform had to be flagged `duplicate`/`suspicious` against the
original fingerprint:

| Transform group | Result |
|---|---|
| JPEG q50, resize 50%, center crop 80%, brightness ±20%, rotate 3°, blur r=1 | 7/7 transforms, 11/11 photos each |
| Offset crop 80%/70%, center crop 60%, horizontal flip, rotate 90°/180°, watermark bar, screenshot border, saturation 150%, contrast 130% | 10/10 transforms, 11/11 photos each |

False positives: **0 / 55** distinct-photo pairs. The nearest
distinct pair still measured min(dHash, pHash) distance 15, above the
suspicious threshold of 12 — a real but thin margin, so thresholds
were left unchanged rather than tightened on 11 photos.

## Preliminary grade: scene-sensitive, treat with care

Grades on the same 11 photos: A ×3 (durian, rambutan, tomato),
B ×6, C ×2 (mango, watermelon). Three measured weaknesses:

1. **Dark-scene elements read as bruising.** Green mangoes in black
   crates scored freshness 8.7 and grade C; banana stalls with deep
   shadow scored freshness 35–46. The dark-spot proxy cannot yet tell
   a crate/shadow from rot. Center-cropping to 60–80% did not fix it
   (mango freshness stayed ≤11.2).
2. **Hue uniformity punishes patterned produce.** Watermelon rind
   stripes scored uniformity 0.0 and grade C despite a sound lot.
3. **Sharpness saturates on real photos.** Laplacian variance was
   990–5,706 on the sharp originals (score 100 for all 11) and still
   68–318 after blur r=1, versus 150–650 sharp / ~5 at blur r=1 on
   synthetic lots. The blur-retake gate calibrated on synthetic lots
   therefore rarely fires on real photos; recalibrating it needs a
   larger real set, not 11 photos.

Consequences shipped with this note: the upload page now tells the
seller to fill the frame with one crop in even daylight and warns
that dark crates/shadow/busy backgrounds are read as dark spots. The
grade stays labeled preliminary everywhere. Next validation step is
field photos of single lots filling the frame (the intended capture
protocol), plus a produce-segmentation mask before the dark-spot
proxy is trusted for pricing.

## Source images (measurement only, not redistributed)

- banana: https://ntv.1cdn.vn/2024/07/15/api.nongthonviet.com.vn-media-2024-07-15-_6694d02790a031439a104cd8_chuoi_5_high.jpg
- banana: https://ntv.1cdn.vn/2024/07/15/api.nongthonviet.com.vn-media-2024-07-15-_6694ce9690a031439a102385_1_cho_chuoi_high.jpg
- durian: https://kenh14cdn.com/203336854389633024/2023/5/29/photo-2-16853355794291078524453.jpeg
- mango: https://vietseafarm.com.vn/storage/uploads/noidung/mango-412.jpg
- orange: https://danviet.ex-cdn.com/files/f1/296231569849192448/2024/2/13/hoi-nong-dan-ha-giang-1707816687387866972043-107-0-857-1200-crop-17078168244861502446699.jpg
- orange: https://blog.kakaocdn.net/dn/bnj0Jq/btqBIIiixMs/YumQZ41ZoS7mXVLgNTZsE0/img.jpg
- pineapple: https://cafebiz.cafebizcdn.vn/thumb_w/1200/162123310254002176/2022/3/21/photo1647849032386-16478490324931512431782.jpeg
- rambutan: https://ilovecreamcheese.com/wp-content/uploads/2024/09/Rambutan-1024x683.jpg
- tomato: https://images.stockcake.com/public/9/5/b/95bfcf37-dd75-4723-abf1-aaa4cfedf23a_large/fresh-tomato-market-stockcake.jpg
- watermelon: https://image.vietstock.vn/2020/02/03/dua-hau-2.jpg
- watermelon: https://danviet.ex-cdn.com/files/f1/2021/2/3/img20210125161042-1612334395719-16123343972231511336659.jpg
