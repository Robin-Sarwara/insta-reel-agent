---
id: 9
name: Slide, zoom and photo-movement animation
slug: slide-zoom-photo-movement
difficulty: Beginner
implementability: High
triggers:
  - photo movement
  - diary frame
  - scrapbook
  - zoom chain
  - slide zoom
  - collage
  - framed card
  - ken burns
  - floating photo
---

# Slide, zoom and photo-movement animation (#9)

## Triggers
`photo movement`, `diary frame`, `scrapbook`, `zoom chain`, `slide zoom`, `collage`, `framed card`, `ken burns`, `floating photo`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `target_duration_sec`: Desired duration in seconds (default `8.0s`)
- `params`:
  - `border_px`: Diary-frame card border thickness in px (default `16`)
  - `overlap_sec`: Continuous zoom dissolve duration (default `0.45`)

## Steps
1. Partition the source video into `4` distinct temporal segments covering `target_duration_sec`.
2. Render a dimmed, Gaussian-blurred full-screen background layer derived from the active segment.
3. Place the crisp foreground card (`78%` frame width, centered) inside a `16px` white diary-frame border with soft dark drop shadow.
4. Animate continuous zoom-in (`1.00 -> 1.22`) across each shot with gentle vertical drift, crossfading smoothly over `0.45s` into the next angle.
5. Record `zoom_segments` and `diary_border` metadata.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Segments: `4`; card border: `16px` white; dissolve: `0.45s`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `zoom_segments >= 3`.

## Source Reel Links
- https://www.instagram.com/reel/DfzBNefyJUH/ (16 Nov 2026 — diary-frame photo stack)
- https://www.instagram.com/reel/Deqcz_4RPcP/ (18 Oct 2026 — slide/zoom opacity animation)
- https://www.instagram.com/reel/Dd8PRLyxFjV/ (30 Sep 2026 — Day 12 smooth slide/zoom)
- https://www.instagram.com/reel/DeBTXV7iwnV/ (2 Oct 2026 — mask reveal collage)
