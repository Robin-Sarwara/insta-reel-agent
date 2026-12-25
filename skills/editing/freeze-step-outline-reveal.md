---
id: 46
name: Freeze-step reveal with hand-drawn outline
slug: freeze-step-outline-reveal
difficulty: Medium
implementability: Medium
triggers:
  - freeze step outline
  - hand drawn outline reveal
  - freeze frame trace
  - neon outline reveal
  - sketch to real reveal
---

# Freeze-step reveal with hand-drawn outline (#46)

## Triggers
`freeze step outline`, `hand drawn outline reveal`, `freeze frame trace`, `neon outline reveal`, `sketch to real reveal`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `step_count`: Number of freeze-step outline reveals (default `3`)
  - `freeze_sec`: Duration of each freeze-outline beat (default `0.72`)

## Steps
1. Detect `step_count` shot-cut timestamps across the clip.
2. On each step, hold a crisp darkened freeze frame for `freeze_sec` and extract the exact neural `rembg` outer contour (`cv2.findContours` + `cv2.approxPolyDP`).
3. Progressively trace (`0% → 100%`) a colour-sampled glowing neon outline with subtle organic hand-drawn jitter and additive bloom.
4. Snap cleanly back into live motion with a crisp 2-frame brightness pop.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `3` freeze steps, `0.72s` trace, neural `rembg` outer contour

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `freeze_steps >= 2`, `contour_points >= 20`, `neon_trace_applied == True`, `mean_rgb_delta >= 2.0`.

## Source Reel Links
- https://www.instagram.com/reel/DfhHv3WRsOD/ (@stevenwommack, N4 Freeze-step reveal with hand-drawn outline)
