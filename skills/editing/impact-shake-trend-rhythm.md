---
id: 121
name: Impact shake and trend-rhythm editing
slug: impact-shake-trend-rhythm
difficulty: Beginner
implementability: High
triggers:
  - impact shake
  - shake
  - beat shake
  - punch in
  - camera shake
  - bass shake
  - trend rhythm
  - hit shake
---

# Impact shake and trend-rhythm editing (#121)

## Triggers
`impact shake`, `shake`, `beat shake`, `punch in`, `camera shake`, `bass shake`, `trend rhythm`, `hit shake`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `pre_scale`: Baseline crop scale preventing black edges during kicks (default `1.07`)
  - `punch_scale`: Peak scale hit on beat (default `1.13`)
  - `shake_px`: Alternating directional camera kick in pixels (default `10.0`)

## Steps
1. Detect beat hit timestamps using `pro_effects.detect_audio_beats` (fallback clean `0.55s` beat grid if sparse).
2. Pre-scale every frame to `1.07×` so camera shakes NEVER expose black borders.
3. On every beat hit, trigger a sharp `1.07 -> 1.13×` scale punch + alternating-direction `10px` XY offset decaying cleanly over `4` frames with ease-out.
4. Blend a subtle 2-frame motion trail during peak impact frames so hits feel punchy and expensive.
5. Record `shake_hits` and `pre_scale` metadata.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Pre-scale: `1.07×`; peak punch: `1.13×`; kick: `10px` alternating over `4` frames

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `shake_hits >= 4` and `pre_scale >= 1.05`.

## Source Reel Links
- https://www.instagram.com/reel/DK2LONBt4qJ/ (@lmmoin.editz, 2025-06-13, 1,386,237 plays — shake-it trend editing tutorial)
