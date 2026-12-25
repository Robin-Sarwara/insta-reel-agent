---
id: 98
name: Localized detail isolation & enhancement (logo / wheel)
slug: localized-detail-isolation-enhance
difficulty: Medium
implementability: High
triggers:
  - detail isolation
  - logo glow
  - logo shine
  - light sweep
  - neon wheel
  - emblem shine
  - wheel highlight
  - badge glow
---

# Localized detail isolation & enhancement (logo / wheel) (#98)

## Triggers
`detail isolation`, `logo glow`, `logo shine`, `light sweep`, `neon wheel`, `emblem shine`, `wheel highlight`, `badge glow`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `mode`: `"shine_neon"` | `"light_sweep"` | `"neon_contour"` (default `"shine_neon"`)
  - `sweep_sec`: Duration per diagonal chrome light sweep (`0.7..2.0`, default `1.2`)
  - `zoom_boost`: Micro-zoom applied inside isolated detail (`1.03..1.10`, default `1.06`)

## Steps
1. Locate the highest-detail focal cluster inside the hero center-lower band (`x in [25%..75%]`, `y in [35%..78%]`) via smoothed Sobel gradient energy.
2. Build a feathered soft elliptical isolation mask (`rx=250, ry=200`) centered on `(cx, cy)`.
3. Gently darken and cool the surrounding frame (`0.80×`) so the isolated badge/wheel pops like a commercial macro shot.
4. Inside the mask, apply eased micro-zoom (`1.00 -> zoom_boost`), subtle sharpening, an animated diagonal specular chrome light sweep, and glowing amber/gold Canny neon contours.
5. Record `detail_center`, `sweep_frames`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default mode: `shine_neon`, `sweep_sec=1.2s`, `zoom_boost=1.06`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `sweep_frames >= 20` and `mean_rgb_delta >= 2.0`.

## Source Reel Links
- https://www.instagram.com/reel/DhDdIakRpA6/ (@sanjay_editx7, Neon Wheel Transition)
- https://www.instagram.com/reel/DhA6rGxxA_I/ (@sanjay_editx7, Logo shining Effects)
- https://www.instagram.com/reel/DfAEtpcB82M/ (@sanjay_editx7, Logo Glowing Effects)
