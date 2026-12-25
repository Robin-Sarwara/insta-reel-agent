---
id: 105
name: Bake-and-reimport effected layer + mask/chroma composite
slug: bake-reimport-mask-composite
difficulty: Medium
implementability: High
triggers:
  - bake reimport
  - negative stripe
  - negative sweep
  - diagonal negative
  - effected mask
  - invert sweep
  - selective negative
---

# Bake-and-reimport effected layer + mask/chroma composite (#105)

## Triggers
`bake reimport`, `negative stripe`, `negative sweep`, `diagonal negative`, `effected mask`, `invert sweep`, `selective negative`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `effect_layer`: `"negative_cyber"` | `"thermal"` | `"bw_high_contrast"` (default `"negative_cyber"`)
  - `sweep_cycles`: Number of diagonal sweep passes (`1..3`, default `2`)
  - `band_width_px`: Width of the sweeping masked stripe (`160..380`, default `280`)
  - `feather_px`: Soft rolloff feather width along stripe edges (`14..45`, default `28`)

## Steps
1. Precompute a `30°` diagonal coordinate grid across the `1080x1920` frame.
2. Render the full-frame effected layer directly in memory (skipping GUI bake/re-import overhead): cyber-tinted inverted negative (`negative_cyber`), false-color heat map (`thermal`), or punchy high-contrast B&W (`bw_high_contrast`).
3. Animate a diagonal feathered stripe sweeping smoothly across the frame over `sweep_cycles` passes.
4. Composite the effected layer through the feathered band alpha plus subtle glowing cyan-white neon edge lines along both stripe boundaries.
5. Record `effect_layer`, `sweep_cycles`, `feather_px`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default layer: `negative_cyber`, `sweep_cycles=2`, `band_width_px=280`, `feather_px=28`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `sweep_cycles >= 1`, `feather_px >= 10`, `mean_rgb_delta >= 3.0`.

## Source Reel Links
- https://www.instagram.com/reel/DeW9JajBY2g/ (@sanjay_editx7, Negative Background Effects Tutorial)
- https://www.instagram.com/reel/DctLzL6B_4a/ (@sanjay_editx7, Overlay Text Animation Tutorial)
