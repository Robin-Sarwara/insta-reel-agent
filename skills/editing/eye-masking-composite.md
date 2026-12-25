---
id: 14
name: Eye-masking composite
slug: eye-masking-composite
difficulty: Advanced
implementability: Medium
triggers:
  - eye masking
  - pupil insert
  - world inside eye
  - iris composite
  - golden rays eye
---

# Eye-masking composite (#14)

## Triggers
`eye masking`, `pupil insert`, `world inside eye`, `iris composite`, `golden rays eye`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `pupil_radius_px`: Base pupil aperture radius in pixels (default `185`)
  - `reveal_zoom_sec`: Final smooth aperture expansion into full-screen insert (default `1.2`)

## Steps
1. Attempt eye detection via OpenCV `haarcascade_eye.xml`; otherwise lock onto the hero optical focal center `(W // 2, int(H * 0.48))`.
2. Draw an organic iris bezel ring with radial striations, dark limbal rim, and crisp top-right specular catchlight around the pupil window.
3. Composite a high-contrast B&W time-shifted insert clip strictly inside the feathered circular pupil mask.
4. Apply warm Golden Rays radial light bloom over the full composition and smoothly expand the aperture into a full-screen reveal over the final `reveal_zoom_sec`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `pupil_radius_px=185`, `reveal_zoom_sec=1.2s`, Golden Rays bloom enabled

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `pupil_radius_px >= 80`, `insert_frames >= 30`, `golden_rays_applied == True`, `mean_rgb_delta >= 6.0`.

## Source Reel Links
- https://www.instagram.com/reel/DdXzYfxzSj_/ (@editionbykaush, Day 2 eye-masking composite)
