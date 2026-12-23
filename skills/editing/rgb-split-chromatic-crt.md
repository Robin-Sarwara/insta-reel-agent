---
id: 30
name: RGB split, chromatic aberration and CRT/mosaic animation
slug: rgb-split-chromatic-crt
difficulty: Intermediate
implementability: High
triggers:
  - rgb split
  - chromatic
  - chromatic aberration
  - crt
  - scanlines
  - mosaic
  - glitch
  - vhs
  - retro screen
---

# RGB split, chromatic aberration and CRT/mosaic animation (#30)

## Triggers
`rgb split`, `chromatic`, `chromatic aberration`, `crt`, `scanlines`, `mosaic`, `glitch`, `vhs`, `retro screen`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `base_shift_px`: Baseline opposite R/B channel shift (default `6`)
  - `beat_shift_px`: Peak R/B shift pulsed on audio beats (default `12`)
  - `scanline_opacity`: Dark CRT scanline opacity every 4px (default `0.16`, max `0.30`)
  - `tilt_deg`: Subtle 3D-feel tilt angle (default `1.5`)

## Steps
1. Detect beat timestamps using `pro_effects.detect_audio_beats` to trigger chromatic glitch pulses right on hits.
2. Shift the Red and Blue channels horizontally in opposite directions using mirrored edge borders (`np.pad` / reflect roll) scaling from `base_shift_px` up to `beat_shift_px` near beats.
3. Overlay fine horizontal CRT scanlines every `4px` at restrained `scanline_opacity=0.16` ("seasoning, not soup").
4. Apply a subtle `1.5°` zoom-tilted polish (`scale=1.04`) with `INTER_CUBIC` and reflect borders.
5. Measure `mean_rgb_delta` against input frames and record `max_channel_shift_px`, `scanline_opacity`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Channel shift: `6px` baseline / `12px` beat pulse; scanlines every `4px` at `0.16` opacity

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `max_channel_shift_px >= 4`, `scanline_opacity <= 0.30`, and `mean_rgb_delta >= 1.5`.

## Source Reel Links
- https://www.instagram.com/reel/Dd4E3-yIgNp/ (29 Sep 2026 — @justinodisho CRT TV screenshot animation, 91K plays)
- https://www.instagram.com/reel/DRaC_w_iZRZ/ (23 Nov 2025 — @justinodisho digital mosaic texture, 395K plays)
- https://www.instagram.com/reel/DRNJZ0JCUp3/ (18 Nov 2025 — @justinodisho RGB Split FX chromatic aberration, 37K plays)
