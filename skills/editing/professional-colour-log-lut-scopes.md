---
id: 41
name: Professional colour system (LOG/LUT/scopes)
slug: professional-colour-log-lut-scopes
difficulty: Advanced
implementability: High
triggers:
  - selective colour
  - selective color
  - colour isolation
  - metallic bw
  - log lut
  - scopes
  - hue isolation
  - pro color grade
  - lumetri
---

# Professional colour system (LOG/LUT/scopes) (#41)

## Triggers
`selective colour`, `selective color`, `colour isolation`, `metallic bw`, `log lut`, `scopes`, `hue isolation`, `pro color grade`, `lumetri`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `preset`: `"selective_pop"` | `"metallic_bw"` | `"film_log_rec709"` (default `"selective_pop"`)
  - `target_hue`: Optional OpenCV HSV hue (`0..179`) for selective isolation (auto-detected if omitted)
  - `vignette_strength`: Radial edge darkening (`0.15..0.55`, default `0.34`)
  - `lut_gain`: Creative look blend strength for `film_log_rec709` (`0.15..0.75`, default `0.35`)

## Steps
1. Build a smooth S-curve tone LUT and feathered radial vignette mask `(H, W, 1)`.
2. For `selective_pop`, detect the dominant saturated hue bin (skipping neutrals) if `target_hue` is omitted; preserve saturation (`1.25×`) within `±26` HSV hue units while desaturating remaining hues (`0.15×`), then apply S-curve contrast + vignette.
3. For `metallic_bw`, convert to tonal monochrome with strong S-curve contrast, cool shadows, warm-silver highlights, and vignette.
4. For `film_log_rec709`, run the 3-node Correct (percentile stretch) -> Grade (split-tone S-curve) -> LUT blend at `lut_gain` + vignette.
5. Measure Rec.709 luma scope percentiles (`luma_p05`, `luma_p50`, `luma_p95`) and `mean_rgb_delta` across sampled frames.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default preset: `selective_pop`, `vignette_strength=0.34`, `lut_gain=0.35`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `scopes_checked=True` and `mean_rgb_delta >= 4.0`.

## Source Reel Links
- https://www.instagram.com/reel/DRSLW4ijjHp/ (@justinodisho, LOG/LUT/scopes)
- https://www.instagram.com/reel/DeHphEhIGn8/ (@justinodisho, B&W + colour isolation)
- https://www.instagram.com/reel/Deez0x1IH66/ (@justinodisho, metallic B&W grade)
- https://www.instagram.com/reel/C3GqumjrPWR/ (@adamwienckowski, 3-node Correct/Grade/Log)
