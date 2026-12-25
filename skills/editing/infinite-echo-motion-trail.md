---
id: 97
name: Infinite-echo motion trail
slug: infinite-echo-motion-trail
difficulty: Easy
implementability: High
triggers:
  - infinite echo
  - motion trail
  - echo trail
  - ghost trail
  - afterimage
  - frame trail
  - echo effect
---

# Infinite-echo motion trail (#97)

## Triggers
`infinite echo`, `motion trail`, `echo trail`, `ghost trail`, `afterimage`, `frame trail`, `echo effect`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `echo_count`: Number of delayed fading copies (`3..7`, default `5`)
  - `echo_spacing_frames`: Frame interval between consecutive echoes (`2..5`, default `3`)
  - `decay`: Exponential opacity falloff per echo (`0.50..0.78`, default `0.64`)

## Steps
1. Apply smooth subtle lateral/zoom camera flow (`1.00 -> 1.08` eased wave) so even still-image sequences generate visible kinetic motion trails.
2. Keep a ring buffer of recent transformed frames.
3. Composite `echo_count` delayed copies spaced by `echo_spacing_frames` with exponential opacity falloff (`0.55 * decay^k`), light cool/cyan tint on outer echoes, and edge-weighted lighten blending.
4. Keep the live foreground frame crisp on top so subject readability stays sharp.
5. Record `echo_count`, `echo_spacing_frames`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default echoes: `5`, spacing: `3` frames, decay: `0.64`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `echo_count >= 3` and `mean_rgb_delta >= 2.0`.

## Source Reel Links
- https://www.instagram.com/reel/DhNq0uZxEQS/ (@sanjay_editx7, Infinity Echo Effects Tutorial)
