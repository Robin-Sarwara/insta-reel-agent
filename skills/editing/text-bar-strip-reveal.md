---
id: 8
name: Text-bar strip reveal
slug: text-bar-strip-reveal
difficulty: Beginner
implementability: High
triggers:
  - strip reveal
  - text bar
  - bar reveal
  - blind reveal
  - vertical bars
  - slice reveal
  - shutter reveal
  - strips
---

# Text-bar strip reveal (#8)

## Triggers
`strip reveal`, `text bar`, `bar reveal`, `blind reveal`, `vertical bars`, `slice reveal`, `shutter reveal`, `strips`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `bar_count`: Number of vertical strips (default `10`, min `8`)
  - `reveal_preset`: `"wave_cascade" | "random_typewriter" | "center_out"` (default `"wave_cascade"`)
  - `reveal_sec`: Total reveal duration (default `2.2`)

## Steps
1. Divide the `1080×1920` frame into `10` equal vertical strips (`108px` each).
2. Create a rich dimmed/blurred dark backdrop (`luma > 20`) behind unrevealed strips so the opening feels cinematic and never renders pure black.
3. Animate each strip's reveal height/opacity sequentially using `wave_cascade`, `random_typewriter`, or `center_out` ordering, starting with 2 strips partially open on frame 0 for an instant visual hook.
4. Hold the clean full-frame car video after all strips lock in.
5. Record `bar_count`, `reveal_preset`, and `reveal_frames` for validation.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default bars: `10` vertical strips; reveal span: `2.2s` (`66` frames)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `bar_count >= 8` and `reveal_frames >= 15`.

## Source Reel Links
- https://www.instagram.com/reel/DhFW_xfxb_B/ (18 Dec 2026 — Day 51 text-bar strip reveal)
- https://www.instagram.com/reel/Dfd_3x1Rp2B/ (7 Nov 2026 — Day 36 text-bar strip reveal)
