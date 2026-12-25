---
id: 115
name: Camera/body tracking anchored overlay
slug: camera-tracking-anchored-callout
difficulty: Intermediate
implementability: Medium
triggers:
  - camera tracking overlay
  - tracked callout
  - anchored spec tag
  - optical flow callout
  - body tracking hud
---

# Camera/body tracking anchored overlay (#115)

## Triggers
`camera tracking overlay`, `tracked callout`, `anchored spec tag`, `optical flow callout`, `body tracking hud`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `callout_label`: Short spec/HUD label inside the anchored pill (defaults to `f"{subject} · TRACKED SPEC"`)

## Steps
1. Seed a crisp high-corner tracking point inside the neural `rembg` hero mask (`cv2.goodFeaturesToTrack`).
2. Track frame-to-frame with real pyramidal Lucas-Kanade optical flow (`cv2.calcOpticalFlowPyrLK`), smoothly filtering drift and re-locking across shot cuts.
3. Draw a glowing precision anchor ring locked onto the moving point, an anti-aliased bent leader line (`cv2.LINE_AA`), and a frosted glass spec callout pill strictly inside `[120..960, 320..1500]`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Tracker: `calcOpticalFlowPyrLK` re-locked per cut, inner safe zone

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `tracked_frames >= 30`, `optical_flow_locked == True`, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/De6rxk_MpIQ/ (viral50, #115 Camera/body tracking anchored overlay)
- https://www.instagram.com/reel/DfNRpdHsF7j/ (viral50, #115 Anchored spec callout)
