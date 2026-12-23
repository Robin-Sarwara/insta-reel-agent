---
id: 125
name: Seamless loop engineering
slug: seamless-loop-engineering
difficulty: Intermediate
implementability: High
triggers:
  - loop
  - seamless loop
  - infinite loop
  - looping
  - replay loop
  - seam
  - loopable
---

# Seamless loop engineering (#125)

## Triggers
`loop`, `seamless loop`, `infinite loop`, `looping`, `replay loop`, `seam`, `loopable`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `crossfade_frames`: Loop seam crossfade window in frames (default `14`, ~`0.47s` @ 30fps)

## Steps
1. Decode video frames and extract audio from the input clip.
2. Take the first `N = crossfade_frames` frames (`head`) and smoothly blend the final `N` frames (`tail`) toward `head` using smoothstep easing so the final frame converges seamlessly onto frame `0`.
3. Shift the opening frame cleanly to avoid any duplicate-frame stutter when looping back from `last_frame` to `first_frame`.
4. Measure `seam_frame_diff = mean(abs(first_frame - last_frame))` in grayscale/RGB space to prove there is no harsh visual jump at the loop point.
5. Apply matched gentle audio fade/cross-blend at the loop boundary so replays click-free.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Crossfade: `14` frames (`~0.47s`); QC target `seam_frame_diff <= 18.0`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `loop_crossfade_frames >= 6` and `seam_frame_diff <= 18.0`.

## Source Reel Links
- https://www.instagram.com/reel/DQmrhhUD6xj/ (@iamitom, 2025-11-04, 245,171 plays — dynamic looping photo effect)
