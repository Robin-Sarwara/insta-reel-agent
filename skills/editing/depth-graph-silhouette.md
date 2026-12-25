---
id: 24
name: Depth-graph silhouette effect
slug: depth-graph-silhouette
difficulty: Advanced
implementability: Medium
triggers:
  - depth graph silhouette
  - black silhouette smoke
  - black flash silhouette
  - high contrast silhouette
  - smoky silhouette
---

# Depth-graph silhouette effect (#24)

## Triggers
`depth graph silhouette`, `black silhouette smoke`, `black flash silhouette`, `high contrast silhouette`, `smoky silhouette`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `smoke_opacity`: Drifting smoke plume intensity (`0.2..0.85`, default `0.58`)
  - `flash_count`: Minimum beat-synced Black Flash 2 hits (default `3`)

## Steps
1. Segment the hero subject per shot cut offline and crush its luminance into a stark obsidian-black silhouette (`luma <= 18`) against a bright high-key silver-white backdrop (`luma >= 220`), matching brightness `-50` + white-up/black-down Graphs curves.
2. Synthesize drifting multi-layer fractal smoke plumes feathered around the silhouette boundary.
3. Fire beat-synced **Black Flash 2** rapid dark-invert pulse hits detected from the audio track (falling back to evenly spaced hits if no beats are detected).

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Contrast: obsidian black (`<= 18`) vs high-key white (`>= 220`), drifting smoke + Black Flash 2

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `silhouette_coverage_pct >= 8.0`, `smoke_applied == True`, `flash_count >= 2`, `contrast_ratio >= 3.0`.

## Source Reel Links
- https://www.instagram.com/reel/DdgAVHARwb8/ (@editionbykaush, Day 5 depth-graph silhouette)
