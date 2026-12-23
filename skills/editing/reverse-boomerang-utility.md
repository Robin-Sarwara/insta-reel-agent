---
id: 17
name: Reverse and unlink utilities
slug: reverse-boomerang-utility
difficulty: Beginner
implementability: High
triggers:
  - reverse
  - boomerang
  - rewind
  - backwards
  - ping pong
  - forward reverse
---

# Reverse and unlink utilities (#17)

## Triggers
`reverse`, `boomerang`, `rewind`, `backwards`, `ping pong`, `forward reverse`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `mode`: `"boomerang" | "reverse"` (default `"boomerang"`)

## Steps
1. Decode bounded frames from the target duration window of the input clip.
2. In `"boomerang"` mode, construct a smooth forward → reverse → forward sequence (skipping duplicate turnaround frames for silky bounce). In `"reverse"` mode, play the full sequence backwards.
3. Trim or fit smoothly to `target_duration_sec` and record `mode` and `reversed_frames`.
4. Mux trimmed/faded audio track cleanly.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default mode: `"boomerang"`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `reversed_frames >= 30`.

## Source Reel Links
- https://www.instagram.com/reel/DeVk00bv0IH/ (10 Oct 2026 — 3 secret features: motion blur, reverse, unlink)
