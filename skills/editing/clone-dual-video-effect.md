---
id: 13
name: Clone / dual-video effect
slug: clone-dual-video-effect
difficulty: Intermediate
implementability: Medium
triggers:
  - clone effect
  - dual video clone
  - two of me
  - duplicate subject frame
  - self duet composite
---

# Clone / dual-video effect (#13)

## Triggers
`clone effect`, `dual video clone`, `two of me`, `duplicate subject frame`, `self duet composite`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `time_offset_sec`: Offset between base take and cloned take (default `2.5`)
  - `clone_shift_px`: Horizontal offset separating the two clones (default `220`)
  - `entrance_sec`: Smooth slide/fade-in duration for the clone (default `0.55`)

## Steps
1. Pair each base frame `fi` with a time-offset take `(fi + offset_f) % total_f`.
2. Segment the offset take's hero subject offline with GrabCut + saliency fallback, mirror horizontally, and translate into the complementary horizontal lane.
3. Colour/luminance-match the clone to the base frame and cast a soft ground contact shadow underneath.
4. Animate a smooth slide/fade entrance over `entrance_sec`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `clone_count=2`, `time_offset_sec=2.5s`, `clone_shift_px=220`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `clone_count >= 2`, `clone_area_pct >= 5.0`, `mean_rgb_delta >= 3.0`.

## Source Reel Links
- https://www.instagram.com/reel/DfUciaWzH6T/ (@editionbykaush, clone / dual-video effect)
