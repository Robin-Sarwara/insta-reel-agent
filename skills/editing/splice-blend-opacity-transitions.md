---
id: 5
name: Splice/blend modes and opacity transitions
slug: splice-blend-opacity-transitions
difficulty: Beginner
implementability: High
triggers:
  - splice
  - blend
  - blend mode
  - opacity
  - dissolve
  - overlay blend
  - screen blend
  - lighten
  - darken
  - seamless blend
---

# Splice/blend modes and opacity transitions (#5)

## Triggers
`splice`, `blend`, `blend mode`, `opacity`, `dissolve`, `overlay blend`, `screen blend`, `lighten`, `darken`, `seamless blend`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `target_duration_sec`: Desired duration in seconds (default `8.0s`)
- `params`:
  - `blend_mode`: `"overlay" | "screen" | "lighten" | "darken" | "normal"` (default `"screen"`)
  - `overlap_sec`: Keyframed blend overlap duration (default `0.90`)

## Steps
1. Partition the source video into `4` distinct non-contiguous segments covering `target_duration_sec` plus overlap windows.
2. Across each `0.9s` overlap, compute the chosen blend mode (`overlay`, `screen`, `lighten`, `darken`, or `normal`) between outgoing frame A and incoming frame B.
3. Keyframe the blend opacity smoothly from `0.0 -> 1.0` with smoothstep easing so shots melt together seamlessly without harsh cuts.
4. Record `blend_mode`, `splice_transitions`, and `overlap_sec` for validation.
5. Encode cleanly with trimmed/faded audio.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default overlap: `0.90s` (`27` frames at 30fps); `3` transitions across `4` segments

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `splice_transitions >= 2`.

## Source Reel Links
- https://www.instagram.com/reel/Dd5ttnnzS1B/ (30 Sep 2026 — splice seamless transition)
- https://www.instagram.com/reel/Deqcz_4RPcP/ (18 Oct 2026 — opacity fade slide reveal)
- https://www.instagram.com/reel/Dd8PRLyxFjV/ (30 Sep 2026 — slide/opacity animation)
