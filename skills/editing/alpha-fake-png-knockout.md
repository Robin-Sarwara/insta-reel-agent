---
id: 70
name: Alpha effect removal of fake-PNG / solid backgrounds
slug: alpha-fake-png-knockout
difficulty: Beginner
implementability: High
triggers:
  - fake png
  - alpha knockout
  - checkerboard removal
  - remove solid background
  - transparent logo
  - alpha effect
  - badge knockout
---

# Alpha effect removal of fake-PNG / solid backgrounds (#70)

## Triggers
`fake png`, `alpha knockout`, `checkerboard removal`, `remove solid background`, `transparent logo`, `alpha effect`, `badge knockout`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `plan.title_text`: Optional emblem text when generating a synthetic fake-PNG badge (default `"APEX"`)
- `params`:
  - `overlay_image_path`: Optional external image path with solid/checkerboard background
  - `badge_text`: Optional override for procedural winged-shield emblem label
  - `feather_px`: Edge soften feather radius (`1..5`, default `2`)

## Steps
1. Load `overlay_image_path` if supplied and present, or generate a crisp `420x220` metallic emblem drawn over a `16px` alternating white/gray fake-PNG checkerboard.
2. Convert to HSV/grayscale and identify low-saturation background pixels (`S < 28`) matching white/gray checkerboard (`V > 175`) or pure black (`V < 18`).
3. Run border-seeded `cv2.connectedComponents` so only background regions connected to the image edges are knocked out (protecting interior white lettering/highlights).
4. Gently choke and feather edges (`GaussianBlur sigma=1.1`) to remove any 1px fringe, and composite the floating emblem inside the upper-center safe zone (`x=540, y=340`) with a soft drop shadow.
5. Record `knockout_mode`, `removed_bg_pct`, and `edge_feathered`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default badge: `420x220`, `feather_px=2`, float hover `±8px`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `removed_bg_pct >= 25.0` and `edge_feathered=True`.

## Source Reel Links
- https://www.instagram.com/reel/DRASh21ift9/ (@premiere_gal, Alpha effect removal of fake-PNG / solid backgrounds)
