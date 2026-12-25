---
id: 118
name: Action-sequence freeze composite
slug: action-sequence-freeze-composite
difficulty: Intermediate
implementability: Medium
triggers:
  - action freeze composite
  - multi pose freeze
  - stroboscopic freeze trail
  - pose stack flash
  - frozen clones action
---

# Action-sequence freeze composite (#118)

## Triggers
`action freeze composite`, `multi pose freeze`, `stroboscopic freeze trail`, `pose stack flash`, `frozen clones action`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `pose_count`: Number of frozen hero cutouts stacked into the arc (`3..5`, default `4`)

## Steps
1. Select `pose_count` distinct high-contrast poses evenly across the clip and extract razor-sharp hero cutouts using neural `rembg` matting.
2. Composite each frozen pose sequentially in staggered depth/horizontal offsets with soft drop shadows and subtle cyan/gold rim accents.
3. Fire crisp 2-frame impact flash pops as each frozen pose lands on the canvas, finishing on a bold full-composite hold.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `4` staggered neural cutouts, 2-frame flash pops

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `pose_count >= 3`, `flash_hits >= 3`, `neural_cutout_used == True`, `mean_rgb_delta >= 5.0`.

## Source Reel Links
- https://www.instagram.com/reel/DeYx-urM9eu/ (@stevenwommack, #118 Multi-jump flash composite, 3.19M plays)
