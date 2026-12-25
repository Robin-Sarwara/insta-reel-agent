---
id: 11
name: Cutout, background removal/replacement and stroke outlines
slug: cutout-background-stroke-outline
difficulty: Intermediate
implementability: Medium
triggers:
  - cutout stroke
  - background replacement
  - subject cutout outline
  - poster cutout
  - remove background stroke
---

# Cutout, background removal/replacement and stroke outlines (#11)

## Triggers
`cutout stroke`, `background replacement`, `subject cutout outline`, `poster cutout`, `remove background stroke`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `bg_style`: Replacement backdrop style (`"cyber_sunset"`, `"neon_grid"`, or `"dark_studio"`, default `"cyber_sunset"`)
  - `stroke_width_px`: Solid cutout outline width in pixels (default `8`)
  - `stroke_color_hex`: Outline colour hex (default `"#00E5FF"`)

## Steps
1. Segment the hero subject per shot cut using fast offline OpenCV GrabCut with connected-component cleanup and deterministic saliency/superellipse fallback.
2. Generate the stylized replacement backdrop blended with a heavily blurred source frame for organic lighting harmony.
3. Extract a crisp outer stroke outline via morphological dilation (`dilate(hard_mask, k) - hard_mask`) with subtle outer glow.
4. Composite with subtle opposing parallax (`fg: 1.00 → 1.04`, `bg: 1.05 → 1.00`).

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default stroke: `8px` `#00E5FF`, backdrop: `"cyber_sunset"`, offline GrabCut cached per shot

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `fg_coverage_pct >= 8.0`, `stroke_width_px >= 3`, `mean_rgb_delta >= 8.0`.

## Source Reel Links
- https://www.instagram.com/reel/Den-RoXxe8A/ (@editionbykaush, background change via auto removal)
- https://www.instagram.com/reel/DgDT6yiznSl/ (@editionbykaush, beat-sync montage with cutout/stroke)
- https://www.instagram.com/reel/DeJTWDtxHLv/ (@editionbykaush, cutout layered edit)
- https://www.instagram.com/reel/Dgb4y-OxZcE/ (@editionbykaush, carousel cutout with coloured stroke)
