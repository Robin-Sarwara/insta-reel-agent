---
id: 112
name: Circular-mask tunnel zoom through a wheel/object aperture loop
slug: circular-mask-tunnel-zoom-loop
difficulty: Intermediate
implementability: High
triggers:
  - tunnel zoom
  - wheel aperture
  - circular mask zoom
  - aperture loop
  - wheel zoom transition
  - portal zoom
---

# Circular-mask tunnel zoom through a wheel/object aperture loop (#112)

## Triggers
`tunnel zoom`, `wheel aperture`, `circular mask zoom`, `aperture loop`, `wheel zoom transition`, `portal zoom`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `aperture_transitions`: Number of portal transitions across the Reel (`2..4`, default `3`)
  - `feather_px`: Edge softness of the circular portal matte (`10..28`, default `18`)

## Steps
1. Sample `aperture_transitions` distinct hero shot windows evenly across `input_video`, wrapping the final transition cleanly back to shot `0` for a seamless loop.
2. During the final `45%` of each segment, drive transition progress `u = 1 - (1 - t)^3` (**Cubic Out** easing).
3. Zoom the outgoing shot smoothly toward the aperture hub `(540, 1140)` (`1.00 -> 1.85×`) while revealing the incoming shot inside a feathered circular portal expanding from `r=70px` to `r=1350px` with a subtle glowing silver-cyan ring rim.
4. Crossfade the final `6` frames gently back toward frame `0` and measure `loop_seam_diff`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default transitions: `3`, `feather_px=18`, easing `cubic_out`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `aperture_transitions >= 2` and `loop_seam_diff <= 25.0`.

## Source Reel Links
- https://www.instagram.com/reel/De2Bg7zoQyd/ (@rajxeditx_04, Car wheel circular-mask zoom loop)
