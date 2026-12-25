---
id: 113
name: Replace-media slot cloning for photo montages
slug: replace-media-slot-cloning-montage
difficulty: Beginner–Intermediate
implementability: High
triggers:
  - slot cloning
  - replace media
  - photo montage template
  - smooth fade slideshow
  - cloned slots
  - horizontal fade montage
---

# Replace-media slot cloning for photo montages (#113)

## Triggers
`slot cloning`, `replace media`, `photo montage template`, `smooth fade slideshow`, `cloned slots`, `horizontal fade montage`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `slot_count`: Number of cloned media slots (`4..8`, default `6`)
  - `overlap_ratio`: Half-slot crossfade overlap fraction (`0.4..0.6`, default `0.5`)
  - `zoom_boost`: Identical master zoom delta applied per slot (`0.04..0.10`, default `0.07`)

## Steps
1. Sample `slot_count` distinct hero stills evenly across `input_video`.
2. Define ONE reusable master slot animation curve: eased zoom (`1.00 -> 1.00 + zoom_boost`), horizontal pan (`-32px -> +32px`), and raised-cosine fade envelope (`0 -> 1 -> 0`).
3. Clone that identical motion curve across all `slot_count` media slots overlapped by `overlap_ratio=0.5` for a buttery continuous montage.
4. Record `slot_count`, `slot_sec`, `overlap_ratio`, and `identical_motion_curve=True`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `slot_count=6`, `overlap_ratio=0.5`, `zoom_boost=0.07`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `slot_count >= 4`, `0.35 <= overlap_ratio <= 0.65`, `identical_motion_curve=True`.

## Source Reel Links
- https://www.instagram.com/reel/DfxHjZks7fK/ (@rajxeditx_04, Horizontal fade replace-slot photo montage)
