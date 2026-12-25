---
id: 40
name: GTA-style sliver track-matte intro
slug: gta-sliver-track-matte-intro
difficulty: Advanced
implementability: Medium
triggers:
  - gta intro
  - sliver track matte
  - angled slivers reveal
  - san andreas intro
  - hold keyframe slivers
---

# GTA-style sliver track-matte intro (#40)

## Triggers
`gta intro`, `sliver track matte`, `angled slivers reveal`, `san andreas intro`, `hold keyframe slivers`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `sliver_count`: Number of slanted full-height polygon slivers (`5..9`, default `7`)
  - `stagger_sec`: Hold-keyframe pop interval between slivers (default `0.38`)

## Steps
1. Partition the `1080x1920` frame into `sliver_count` angled diagonal polygon slivers separated by crisp `10px` black gutters over pure black.
2. Reveal each sliver strictly via **Toggle Hold** step keyframes (zero easing, instant pop every `stagger_sec`) with distinct time-remapped frame offsets per sliver.
3. After all slivers are revealed, hold briefly (`0.7s`) and snap cleanly into the full-frame video.
4. Overlay a bold GTA-style title badge strictly inside the inner safe zone (`[120..960, 320..1500]`).

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `7` slivers, `stagger_sec=0.38s`, `10px` black gutters, Toggle Hold keyframes

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `5 <= sliver_count <= 9`, `hold_keyframes_used == True`, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DgDVzJ0uSXF/ (@justinodisho, #8 GTA-style intro)
