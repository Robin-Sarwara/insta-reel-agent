---
id: 77
name: Liquid-glass UI/title look
slug: liquid-glass-ui-title
difficulty: Intermediate
implementability: High
triggers:
  - liquid glass
  - glass ui
  - frosted glass
  - glassmorphism
  - glass title
  - apple glass
  - refractive glass
  - glass card
---

# Liquid-glass UI/title look (#77)

## Triggers
`liquid glass`, `glass ui`, `frosted glass`, `glassmorphism`, `glass title`, `apple glass`, `refractive glass`, `glass card`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `plan.title_text`: Primary title inside the glass card (default `"APEX"`)
- `params`:
  - `title_text`: Optional override for card headline
  - `subtitle_text`: Optional small tracked label (default `"EDITION"`)
  - `glass_blur_sigma`: Background frost blur sigma (`12..32`, default `18.0`)
  - `refraction_px`: Edge radial UV refraction displacement in pixels (`6..18`, default `10`)

## Steps
1. Position a `740x210` rounded card (`r=52px`) centered inside the lower IG safe zone (`x=[170..910]`, `y=[1250..1460]`).
2. Animate an eased entrance (`0.0 -> 0.55s` slide-up `24px` + opacity fade, strictly clamped inside safe zones).
3. Sample the live background patch behind the card, apply radial barrel/edge refraction remap (`refraction_px`) with subtle RGB edge dispersion, Gaussian frost blur (`glass_blur_sigma`), `1.16×` saturation lift, and translucent frost tint.
4. Composite soft outer drop shadow, refracted glass interior through an anti-aliased rounded mask, crisp `2px` top-left specular rim highlight, and bold centered `title_text` + tracked `subtitle_text`.
5. Record the card bounding box in `text_bboxes`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default card: `740x210`, `r=52px`, `glass_blur_sigma=18.0`, `refraction_px=10`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `glass_blur_sigma >= 10.0` and `text_bboxes` strictly inside IG safe zone `[100, 180, 980, 1560]`.

## Source Reel Links
- https://www.instagram.com/reel/DLZ92LjuSL7/ (@premiere_gal, liquid-glass UI/title look)
