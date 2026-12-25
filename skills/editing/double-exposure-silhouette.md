---
id: 33
name: Double-exposure silhouette
slug: double-exposure-silhouette
difficulty: Intermediate
implementability: Medium
triggers:
  - double exposure
  - silhouette fill video
  - extract silhouette
  - poster double exposure
  - screen blend silhouette
---

# Double-exposure silhouette (#33)

## Triggers
`double exposure`, `silhouette fill video`, `extract silhouette`, `poster double exposure`, `screen blend silhouette`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `blend_mode`: Fill blend mode (`"screen"` or `"lighten"`, default `"screen"`)
  - `softness_px`: Silhouette edge feather width in pixels (default `12`)

## Steps
1. Segment the hero subject per shot into a crisp feathered silhouette matte (`softness_px=12`).
2. Prepare a slow-drifting cinema-graded secondary fill stream (time-offset, subtle upward drift, warm amber/teal split tone).
3. Composite the fill stream strictly inside the silhouette matte using `screen`/`lighten` blending over a clean deep midnight-charcoal poster canvas (`#0B0E16`).
4. Animate an Extract-style threshold opening reveal (`0.75s`) and subtle closing fade (`0.65s`).

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `blend_mode="screen"`, `softness_px=12`, poster canvas `#0B0E16`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `silhouette_pct >= 8.0`, `fill_frames >= 30`, `mean_rgb_delta >= 8.0`.

## Source Reel Links
- https://www.instagram.com/reel/DdzLZaEom4H/ (@justinodisho, #34 double-exposure video effect)
