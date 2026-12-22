---
id: 18
name: Speed ramping and smooth slow motion
slug: speed-ramping-slow-motion
difficulty: Intermediate
implementability: High
triggers:
  - speed
  - speed ramp
  - slowmo
  - slow motion
  - slow-mo
  - velocity
  - curve
  - ramp
  - smooth
---

# Speed ramping and smooth slow motion (#18)

## Triggers
`speed`, `speed ramp`, `slowmo`, `slow motion`, `velocity`, `curve`, `ramp`, `smooth`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `target_duration_sec`: Desired output duration in seconds (default `8.0s`)
- `params`:
  - `fast_speed` (default `1.75`)
  - `slow_speed` (default `0.35`)
  - `exit_speed` (default `1.65`)

## Steps
1. Read source video frames into memory (bounded to `<= 450` frames from the target clip window for safe memory use).
2. Build a smoothstep velocity curve across output duration: fast approach (`~1.75x`) → silky slow-motion hero center (`~0.35x`) → fast exit (`~1.65x`).
3. Integrate the speed curve over time to map each output frame index to a fractional source frame index.
4. For slow-motion frames (`speed < 0.85`), compute sub-frame linear frame blending between neighboring frames to eliminate stutter.
5. For fast-ramp frames (`speed > 1.35`), blend a subtle trailing frame for directional motion-blur energy.
6. Record `min_speed` and `max_speed` metadata and mux trimmed/faded audio.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Velocity envelope: `1.75x -> 0.35x -> 1.65x` (smoothstep eased)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `min_speed < 0.7` and `max_speed > 1.2`.

## Source Reel Links
- https://www.instagram.com/reel/Ddd6uYnz9kC/ (19 Sep 2026 — smooth slow motion + enhancer)
- https://www.instagram.com/reel/DfYsypXTPj4/ (5 Nov 2026 — lyric edit speed curves)
- https://www.instagram.com/reel/DgKNugmxTkF/ (25 Nov 2026 — Jatayu custom slow-motion curve)
