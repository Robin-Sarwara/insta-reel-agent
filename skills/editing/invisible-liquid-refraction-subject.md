---
id: 104
name: Invisible / liquid-refraction subject
slug: invisible-liquid-refraction-subject
difficulty: Easy
implementability: Medium
triggers:
  - invisible subject
  - liquid refraction
  - predator cloak
  - watery silhouette
  - liquid glass subject
---

# Invisible / liquid-refraction subject (#104)

## Triggers
`invisible subject`, `liquid refraction`, `predator cloak`, `watery silhouette`, `liquid glass subject`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `refraction_strength_px`: Liquid displacement amplitude in pixels (default `26.0`)

## Steps
1. Segment the hero subject per shot cut offline with GrabCut + saliency fallback.
2. Reconstruct clean background plates beneath the subject using fast downscaled `cv2.inpaint(..., cv2.INPAINT_TELEA)`.
3. Apply an animated dual-wave sinusoidal liquid-refraction warp (`cv2.remap`) inside the subject silhouette with crisp chromatic Fresnel rim contour highlights so the Predator/liquid-glass shape stays unmistakably readable.
4. Ramp cleanly from full invisible liquid cloak (`0–72%`) back to the solid crisp hero reveal payoff over the final `28%`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `refraction_strength_px=26.0`, cloak `0–72%`, solid reveal payoff `72–100%`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `refraction_strength_px >= 10.0`, `refraction_frames >= 30`, `reveal_payoff_applied == True`, `mean_rgb_delta >= 3.0`.

## Source Reel Links
- https://www.instagram.com/reel/DejxxRsoQFH/ (@sanjay_editx7, #28 Invisible character effect)
