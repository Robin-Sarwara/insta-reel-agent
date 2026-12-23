---
id: 16
name: Motion blur
slug: motion-blur-polish
difficulty: Beginner
implementability: High
triggers:
  - motion blur
  - blur polish
  - trail blur
  - shutter blur
  - smooth motion
  - directional blur
  - speed blur
---

# Motion blur (#16)

## Triggers
`motion blur`, `blur polish`, `trail blur`, `shutter blur`, `smooth motion`, `directional blur`, `speed blur`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `blur_strength`: Motion blur intensity scale (`0–100`, default `50`)
  - `blend_amount`: Temporal frame-trail blend (`0–100`, default `20`)

## Steps
1. Compute per-frame motion magnitude (`mean(absdiff(curr, prev))`) across consecutive frames.
2. Blend a weighted 3-frame temporal trail scaled by `blend_amount / 100` (Kaushal's `blur=50, blend=20` polish feel) proportional to scene motion so static frames remain tack-sharp.
3. Apply a subtle horizontal directional motion-blur kernel on higher-motion frames proportional to `blur_strength`.
4. Record `blur_strength`, `blend_amount`, `processed_frames`, and `mean_frame_delta`.
5. Encode cleanly with preserved audio track.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Defaults: `blur_strength=50`, `blend_amount=20`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `processed_frames >= 60` and `mean_frame_delta >= 0.3`.

## Source Reel Links
- https://www.instagram.com/reel/DeVk00bv0IH/ (10 Oct 2026 — 3 secret features: motion blur, reverse, unlink)
- https://www.instagram.com/reel/DgDT6yiznSl/ (22 Nov 2026 — beat-sync montage motion blur 50 / blend 20)
