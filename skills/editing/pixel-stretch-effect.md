---
id: 28
name: Pixel-stretch effect
slug: pixel-stretch-effect
difficulty: Beginner
implementability: High
triggers:
  - pixel stretch
  - pixel-stretch
  - streak
  - light streaks
  - slit scan
  - stretched background
  - smear
---

# Pixel-stretch effect (#28)

## Triggers
`pixel stretch`, `pixel-stretch`, `streak`, `light streaks`, `slit scan`, `stretched background`, `smear`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `strip_width_pct`: Vertical column width as `%` of frame width (default `2.0`, range `0.5–6.0`)

## Steps
1. Select a vibrant vertical sliver (`~2%` wide) sweeping gently across the middle third of each source frame.
2. Stretch that sliver horizontally across the full `1080×1920` canvas with bilinear smoothing and slight horizontal blur to produce abstract coloured streaks.
3. Float a crisp rounded-corner hero card (`74%` width) of the live unstretched car centered over the streaked background with a soft drop shadow.
4. Measure `mean_rgb_delta` against the original frames and record `strip_width_pct` and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Strip width: `2.0%`; hero card width: `74%`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `0.5 <= strip_width_pct <= 6.0` and `mean_rgb_delta >= 3.0`.

## Source Reel Links
- https://www.instagram.com/reel/DfaAN2voo_8/ (6 Nov 2026 — @justinodisho pixel stretch effect, 19K plays)
- https://www.instagram.com/reel/DZVLNPQoNGx/ (8 Jun 2026 — @justinodisho trending pixel stretch, 89K plays)
