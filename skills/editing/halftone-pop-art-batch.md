---
id: 34
name: Halftone pop-art and batch frame processing
slug: halftone-pop-art-batch
difficulty: Intermediate
implementability: High
triggers:
  - halftone
  - pop art
  - pop-art
  - comic book
  - dot screen
  - spider verse
  - poster print
  - batch frame
---

# Halftone pop-art and batch frame processing (#34)

## Triggers
`halftone`, `pop art`, `pop-art`, `comic book`, `dot screen`, `spider verse`, `poster print`, `batch frame`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `dot_cell_px`: Halftone dot-grid cell size in pixels (default `8`)
  - `effective_fps`: Print-style frame-hold sampling rate (default `10`, holding 3 frames @ 30fps)
  - `colour_blend`: Original colour detail preserved (default `0.35`)

## Steps
1. Process frames on a punchy print-style `10 fps` cadence (repeating each stylized frame for 3 output frames @ 30fps, avoiding noisy flicker).
2. Build a vectorized diagonal dot-screen halftone mask (`dot_cell_px=8`) driven by frame luminance.
3. Combine crisp duotone ink-and-cream comic poster dots with `35%` original car colour detail so the subject pops unmistakably like a graphic novel panel.
4. Measure `mean_rgb_delta` against input frames and record `dot_cell_px`, `effective_fps`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Dot cell: `8px`; cadence: `10 fps` effective; colour retain: `35%`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `dot_cell_px >= 4`, `effective_fps <= 15`, and `mean_rgb_delta >= 5.0`.

## Source Reel Links
- https://www.instagram.com/reel/DUgvI2cCJUq/ (8 Feb 2026 — @justinodisho halftone pop-art cutout, 47K plays)
- https://www.instagram.com/reel/DRSxouREpUo/ (20 Nov 2025 — @justinodisho batch halftone workflow, 148K plays)
- https://www.instagram.com/reel/DQ4c-oCDvRK/ (10 Nov 2025 — @justinodisho batch frame processing, 21K plays)
