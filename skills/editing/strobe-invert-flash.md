---
id: 27
name: Strobe and invert-flash editing
slug: strobe-invert-flash
difficulty: Beginner
implementability: High
triggers:
  - strobe
  - invert
  - invert flash
  - strobe flash
  - negative flash
  - strobe cut
  - flash burst
  - club flash
---

# Strobe and invert-flash editing (#27)

## Triggers
`strobe`, `invert`, `invert flash`, `strobe flash`, `negative flash`, `strobe cut`, `flash burst`, `club flash`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `strobe_duration_sec`: Inverted flash duration per pulse (default `0.10`, i.e. 3 frames @ 30fps)
  - `strobe_period_sec`: Full pulse cycle (default `0.20`, 1:2 ratio)
  - `max_burst_sec`: Max length per burst window (default `0.85` for visual safety)
  - `scale_punch`: Slight zoom punch during inverted frames (default `1.04`)

## Steps
1. Detect audio beats via `pro_effects.detect_audio_beats` and select 2 energetic drop burst windows (defaulting around `25%` and `65%` of clip duration if sparse).
2. Clamp each burst to `<= 0.85s` so overall `strobe_ratio <= 0.25` (accessibility-friendly, never excessive flashing).
3. Inside each burst window, toggle frames on a `1:2` `duration:period` duty cycle (`0.10s` inverted / `0.10s` normal).
4. Apply a subtle `1.04×` scale punch + clean RGB invert (`255 - frame`) blended slightly (`0.88` strength) on active strobe frames.
5. Record `strobe_frames`, `strobe_ratio`, and `burst_count`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Duty cycle: `0.10s / 0.20s` (Justin's `1:2` ratio); safety cap `strobe_ratio <= 0.30`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `strobe_frames >= 4` and `strobe_ratio <= 0.30`.

## Source Reel Links
- https://www.instagram.com/reel/DSalaLzid0L/ (18 Dec 2025 — @justinodisho invert + strobe flash, 121K plays)
- https://www.instagram.com/reel/DgtZULohJUF/ (8 Dec 2026 — @justinodisho trending strobe cut)
