---
id: 6
name: Text animation presets
slug: text-animation-presets
difficulty: Beginner
implementability: High
triggers:
  - text
  - title
  - text animation
  - preset
  - kinetic title
  - jumping note
  - arrow split
  - word zoom
  - annular roll
  - headline
---

# Text animation presets (#6)

## Triggers
`text`, `title`, `text animation`, `preset`, `kinetic title`, `jumping note`, `arrow split`, `word zoom`, `annular roll`, `headline`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `title_text`: Short bold title (1–4 words; default `"APEX MOTION"`)
- `params`:
  - `preset`: `"jumping_note" | "arrow_split" | "word_zoom" | "annular_roll"` (default `"jumping_note"`)
  - `start_sec` (default `0.4`)
  - `end_sec` (default `4.5`)
  - `color_hex` (default `"#FFFFFF"`)

## Steps
1. Select a bold sans-serif font from `assets/fonts/` (fallback to system/default) sized to fit safely within `x in [120, 960]` (~10% side margins).
2. Position the title strictly inside the Instagram vertical safe zone (`y in [320, 1380]`).
3. Render the title overlay with dark shadow/outline for legibility across bright and dark frames.
4. Animate each frame according to the selected preset:
   - `jumping_note`: staggered per-letter vertical bounce + spring settle
   - `arrow_split`: left/right half split-slide inward from center seam with fade
   - `word_zoom`: Quad-In easing scale punch (`0.55 -> 1.00 -> 1.05`)
   - `annular_roll`: fanned per-letter rotation roll-in settling flat
5. Composite RGBA overlay onto video frames and record exact pixel `text_bboxes` for safe-zone validation.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Safe zone bounds: `x0 >= 120`, `x1 <= 960`, `y0 >= 320`, `y1 <= 1380`
- Entrance duration: `0.6–1.0s`; short hold for readability

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames, safe zones.
- Skill-specific: `text_bboxes` non-empty and every bbox inside safe zone bounds (`x in [100, 980]`, `y in [180, 1560]`).

## Source Reel Links
- https://www.instagram.com/reel/DhFW_xfxb_B/ (18 Dec 2026 — text animation presets)
- https://www.instagram.com/reel/Dfd_3x1Rp2B/ (7 Nov 2026 — Day 36 text animation)
- https://www.instagram.com/reel/DedrexDzpks/ (13 Oct 2026 — text scale-up with graph easing)
- https://www.instagram.com/reel/DeODqEAxlJu/ (7 Oct 2026 — cinematic text entrance)
