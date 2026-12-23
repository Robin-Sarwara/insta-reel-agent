---
id: 10
name: Movie carousel and curved panel compositions
slug: movie-carousel-curved-panels
difficulty: Intermediate
implementability: High
triggers:
  - carousel
  - movie carousel
  - curved panel
  - curved panels
  - panoramic
  - poster wall
  - reflection floor
  - wave reflection
---

# Movie carousel and curved panel compositions (#10)

## Triggers
`carousel`, `movie carousel`, `curved panel`, `curved panels`, `panoramic`, `poster wall`, `reflection floor`, `wave reflection`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `target_duration_sec`: Desired duration in seconds (default `10.0s`)
- `params`:
  - `panel_count`: Number of side-by-side panels (default `3`, min `3`)
  - `has_reflection`: Add glossy rippled floor reflection (default `true`)

## Steps
1. Pull `3` distinct non-contiguous temporal angles from the source video.
2. Arrange panels side-by-side across a curved cinema-display arc over a sleek dark charcoal stage (`luma >= 22`, never pure black).
3. Apply subtle perspective taper to outer panels and gently pan the panoramic wall horizontally across `target_duration_sec`.
4. Render a glossy vertically flipped wave-rippled reflection directly beneath the carousel floor with soft fadeout.
5. Record `panel_count` and `has_reflection` metadata for validation.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Panels: `3`; glossy rippled reflection enabled

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `panel_count >= 3` and `has_reflection == true`.

## Source Reel Links
- https://www.instagram.com/reel/DghqVVqx0Vm/ (4 Dec 2026 — curved movie carousel)
- https://www.instagram.com/reel/Dgb4y-OxZcE/ (1 Dec 2026 — photo movie carousel + wave reflection)
- https://www.instagram.com/reel/DeY0ZjAxRVy/ (12 Oct 2026 — symmetrical movie carousel)
