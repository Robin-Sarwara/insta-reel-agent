---
id: 109
name: "Template pre-conditioning: pre-crop and pre-trim before applying a trending template"
slug: template-pre-conditioning-crop-trim
difficulty: Beginner
implementability: High
triggers:
  - template pre-conditioning
  - pre crop
  - 3:4 crop
  - pre trim
  - template prep
  - aspect pre-crop
  - template framing
---

# Template pre-conditioning: pre-crop and pre-trim before applying a trending template (#109)

## Triggers
`template pre-conditioning`, `pre crop`, `3:4 crop`, `pre trim`, `template prep`, `aspect pre-crop`, `template framing`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `pre_crop_ratio`: Target template slot aspect ratio (default `"3:4"`)
  - `border_px`: Crisp metallic hairline border thickness (`2..6`, default `3`)

## Steps
1. Locate the hero subject center `(sx, sy)` on mid-frame via saturation + Sobel saliency prior.
2. Crop a centered `3:4` (`840x1120`) window clamped safely inside `1080x1920`.
3. Mount the crisp `3:4` pre-conditioned window centered at `(120, 400)` over a softly blurred darkened ambient backdrop (`sigma=28`, `0.48×` luma) with a subtle drop shadow and `border_px` metallic hairline frame.
4. Record `pre_crop_ratio`, `crop_box`, `trimmed_sec`, and `subject_centered=True`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default window: `840x1120` (`3:4`), `border_px=3`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `pre_crop_ratio=="3:4"`, `subject_centered=True`, `trimmed_sec >= 3.0`.

## Source Reel Links
- https://www.instagram.com/reel/Dg5LieYTL8-/ (@rajxeditx_04, 2026/2027 template with 3:4 pre-crop)
