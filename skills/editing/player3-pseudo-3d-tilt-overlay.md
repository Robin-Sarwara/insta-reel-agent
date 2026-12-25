---
id: 108
name: Player 3 pseudo-3D tilt for flat overlays
slug: player3-pseudo-3d-tilt-overlay
difficulty: Beginner
implementability: Medium
triggers:
  - player 3 tilt
  - pseudo 3d overlay
  - 3d perspective card
  - tilted music card
  - perspective flat overlay
---

# Player 3 pseudo-3D tilt for flat overlays (#108)

## Triggers
`player 3 tilt`, `pseudo 3d overlay`, `3d perspective card`, `tilted music card`, `perspective flat overlay`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `tilt_deg`: Base yaw perspective tilt angle in degrees (default `18.0`)

## Steps
1. Render a clean flat **Player 3 music/photo card** with `Texture=0` (zero noisy overlay texture): rounded frosted glass card, square hero thumbnail, title, subtitle, and animated playback progress bar.
2. Apply genuine 3D perspective warping (`cv2.getPerspectiveTransform` + `cv2.warpPerspective`) at `tilt_deg` with gentle floating rock (`±4°`) and a matching soft perspective drop shadow.
3. Compute the exact warped quad bounding box and verify it sits strictly inside the inner safe zone (`[120..960, 320..1500]`).

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `tilt_deg=18.0°`, `texture_level=0`, inner safe zone

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `tilt_deg >= 8.0`, `texture_level == 0`, `perspective_warped == True`, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DgiAMyKzli9/ (@rajxeditx_04, #2 Player 3 pseudo-3D flat overlay)
- https://www.instagram.com/reel/DfhrR4ksp5a/ (@rajxeditx_04, #2 Multi-panel photo reel + Player 3)
