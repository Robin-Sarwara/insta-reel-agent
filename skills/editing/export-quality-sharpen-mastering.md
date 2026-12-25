---
id: 20
name: Export quality and AI enhancement/upscaling
slug: export-quality-sharpen-mastering
difficulty: Beginner
implementability: Medium
triggers:
  - export quality
  - ai upscale enhance
  - sharpen master
  - smart hdr export
  - instagram quality master
---

# Export quality and AI enhancement/upscaling (#20)

## Triggers
`export quality`, `ai upscale enhance`, `sharpen master`, `smart hdr export`, `instagram quality master`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `sharpen_amount`: Unsharp-mask detail boost (default `0.65`)
  - `clahe_clip`: Gentle local micro-contrast limit (default `1.5`)
  - `crf`: High-bitrate mastering CRF (default `17`)

## Steps
1. Apply light edge-preserving bilateral debanding on smooth sky/wall regions to survive Instagram H.264 re-compression.
2. Enhance micro-contrast detail using LAB L-channel CLAHE (`clipLimit=1.5`, `tileGridSize=(8,8)`).
3. Apply clean unsharp-mask crispness (`amount=0.65, sigma=1.5`) with soft highlight rolloff so headlights/text never clip.
4. Encode mastering output at `1080x1920 @ 30fps`, `crf=17`, `high` profile, `yuv420p`, `+faststart`, and verify `sharpness_gain >= 1.15`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-crf 17 -profile:v high -pix_fmt yuv420p`), `aac 160k`, `+faststart`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `sharpness_gain >= 1.15`, `crf <= 18`.

## Source Reel Links
- https://www.instagram.com/reel/DdoHjNMPenV/ (@editionbykaush, High-quality car edit: filters + enhancer)
- https://www.instagram.com/reel/Dd3PeduqY9X/ (@editionbykaush, Viral cloud edit: grade + glow + enhancer)
- https://www.instagram.com/reel/Ddd6uYnz9kC/ (@editionbykaush, Smooth slow motion + enhancer)
