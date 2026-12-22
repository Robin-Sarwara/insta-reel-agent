---
id: 4
name: Masking and feathered reveals
slug: masking-feathered-reveals
difficulty: Intermediate
implementability: High
triggers:
  - mask
  - masking
  - feather
  - feathered
  - reveal
  - wipe
  - circle mask
  - mirror mask
  - diagonal wipe
---

# Masking and feathered reveals (#4)

## Triggers
`mask`, `masking`, `feather`, `feathered`, `reveal`, `wipe`, `circle mask`, `mirror mask`, `diagonal wipe`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `target_duration_sec`: Desired length in seconds (default `8.0s`)
- `params`:
  - `mask_shape`: `"horizontal" | "diagonal" | "circle" | "mirror"` (default `"diagonal"`)
  - `feather_px`: Soft Gaussian feather radius in pixels (default `70`, min `10`)

## Steps
1. Build two visually distinct temporal layers from the source video: Layer A (`0..T`) and Layer B (offset later window with subtle colour/contrast separation so the reveal reads clearly).
2. Generate a smooth float32 alpha mask matching `mask_shape` (`horizontal`, `diagonal`, `circle`, or `mirror`).
3. Apply Gaussian blur proportional to `feather_px` to eliminate harsh seams.
4. Animate the mask reveal smoothly across two keyframe windows (`0.8s..3.2s` reveal in, `4.2s..6.8s` alternate sweep/reveal) using smoothstep easing.
5. Alpha-composite Layer B over Layer A per frame and encode with synced audio.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default feather: `70px` (soft blend; `20px` for crisp edges)
- Mask angle for diagonal wipe: `~27°`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `feather_px >= 10` and `reveal_frames >= 10`.

## Source Reel Links
- https://www.instagram.com/reel/Dda96Qhi6JM/ (18 Sep 2026 — mask feature types & feathered reveals)
- https://www.instagram.com/reel/DdV0PFVx6QR/ (16 Sep 2026 — Ganpati panel masks)
- https://www.instagram.com/reel/DfJmUolRuLU/ (31 Oct 2026 — beat-sync diagonal mask reveal)
- https://www.instagram.com/reel/De3gV58xZpn/ (23 Oct 2026 — beat-sync mask reveal)
- https://www.instagram.com/reel/Dei1FyQxo-o/ (15 Oct 2026 — beat-sync mask reveal)
