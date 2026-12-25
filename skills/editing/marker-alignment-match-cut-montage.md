---
id: 47
name: Marker-based alignment montage (head-X / eye-dot registration)
slug: marker-alignment-match-cut-montage
difficulty: Medium
implementability: Medium
triggers:
  - marker alignment
  - match cut montage
  - head locked montage
  - anchor align cuts
  - eye dot registration
---

# Marker-based alignment montage (head-X / eye-dot registration) (#47)

## Triggers
`marker alignment`, `match cut montage`, `head locked montage`, `anchor align cuts`, `eye dot registration`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `target_x_pct`: Target horizontal anchor position (`0.50` default)
  - `target_y_pct`: Target vertical anchor position (`0.64` default)

## Steps
1. Detect shots across the input clip and extract each shot's hero bounding box from neural `rembg` matting (or Haar face center if present).
2. Compute the exact per-shot affine transform `(scale, dx, dy)` locking every shot's anchor precisely onto `(W * target_x_pct, H * target_y_pct)` while matching apparent subject scale.
3. Re-sequence cuts tightly on audio beats and keep the temporary registration marker hidden in final export (`marker_hidden: true`).
4. Add subtle `1.00 → 1.04` momentum push inside each locked cut.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Anchor target: `(50%, 64%)`, drift `<= 8px`, marker hidden

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `aligned_cuts >= 3`, `max_anchor_drift_px <= 12.0`, `marker_hidden == True`.

## Source Reel Links
- https://www.instagram.com/reel/DgCsD2mSzdK/ (@stevenwommack, #36 Head-locked walking montage)
- https://www.instagram.com/reel/DfU8ri-x_rD/ (@stevenwommack, #64 Eye-aligned montage)
