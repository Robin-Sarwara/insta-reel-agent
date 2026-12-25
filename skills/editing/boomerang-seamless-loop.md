---
id: 100
name: Boomerang seamless loop
slug: boomerang-seamless-loop
difficulty: Easy
implementability: High
triggers:
  - boomerang
  - boomerang loop
  - ping pong loop
  - bounce loop
  - reverse repeat
  - hypnotic loop
---

# Boomerang seamless loop (#100)

## Triggers
`boomerang`, `boomerang loop`, `ping pong loop`, `bounce loop`, `reverse repeat`, `hypnotic loop`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `segment_sec`: Length of the short reversible core clip (`0.4..1.0`, default `0.65`)
  - `cycles`: Number of alternating forward/reverse passes (`3..7`, default `5`)
  - `zoom_pulse`: Subtle forward-reverse micro-zoom added so still sequences bounce visibly (`0.02..0.08`, default `0.045`)

## Steps
1. Extract a crisp `segment_sec` core clip from the hero mid-section of `input_video` with a smooth `1.00 -> 1.00 + zoom_pulse` ramp.
2. Build alternating forward/reverse cycles (`fwd`, `rev`, `fwd`, `rev`, `fwd`), stripping duplicate turnaround frames (`rev = reversed(fwd[1:-1])`) for stutter-free bounces.
3. Fit cycles cleanly to `target_duration_sec` while ending adjacent to frame `0` so replays loop smoothly.
4. Compute `seam_frame_diff` between the final frame and frame `0`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default segment: `0.65s`, `cycles=5`, `zoom_pulse=0.045`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `cycles >= 3`, `reversed_cycles >= 2`, `seam_frame_diff <= 25.0`.

## Source Reel Links
- https://www.instagram.com/reel/DgAWhSIBpII/ (@sanjay_editx7, Boomerang Effects Tutorial)
