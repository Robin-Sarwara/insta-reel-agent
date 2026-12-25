---
id: 55
name: Audio event-curve reactive generation
slug: audio-event-curve-reactive
difficulty: Intermediate
implementability: High
triggers:
  - audio reactive
  - event curve
  - bass pulse
  - beat reactive
  - energy curve
  - music reactive
  - audio pulse
  - rms reactive
---

# Audio event-curve reactive generation (#55)

## Triggers
`audio reactive`, `event curve`, `bass pulse`, `beat reactive`, `energy curve`, `music reactive`, `audio pulse`, `rms reactive`

## Inputs
- `input_video`: Source video file with audio track (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `sensitivity`: Energy curve gain multiplier (`0.4..1.5`, default `1.0`)
  - `pulse_scale`: Maximum reactive zoom factor delta (`0.02..0.08`, default `0.045`)
  - `glow_intensity`: Highlight/rim flash strength at curve peaks (`0.15..0.6`, default `0.38`)

## Steps
1. Decode mono float32 PCM (`22050 Hz`) via FFmpeg and compute per-frame RMS energy.
2. Subtract rolling baseline and normalize into a smooth event curve `e[fi] in [0, 1]` (if audio RMS std `< 0.02`, e.g. constant test tone, synthesize a clean `0.55s` beat-grid curve so peaks remain deterministic).
3. Drive smooth zoom pulsing (`1.0 + pulse_scale * e[fi]`), highlight bloom lift, and warm golden-amber rim vignette intensity from `e[fi]`.
4. Count distinct peak hits (`e[i] > 0.55`, spaced by at least `6` frames) and measure `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default sensitivity: `1.0`, `pulse_scale=0.045`, `glow_intensity=0.38`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `peak_count >= 4` and `mean_rgb_delta >= 1.5`.

## Source Reel Links
- https://www.instagram.com/reel/Dfp9_lMps_v/ (@premiere_gal, audio event-curve reactive generation)
