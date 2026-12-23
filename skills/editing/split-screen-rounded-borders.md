---
id: 39
name: Split-screen and rounded-border layouts
slug: split-screen-rounded-borders
difficulty: Beginner
implementability: High
triggers:
  - split screen
  - split-screen
  - rounded border
  - rounded crop
  - multi panel
  - film frame
  - triptych
  - collage layout
---

# Split-screen and rounded-border layouts (#39)

## Triggers
`split screen`, `split-screen`, `rounded border`, `rounded crop`, `multi panel`, `film frame`, `triptych`, `collage layout`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `panel_count`: Number of simultaneous live panels (`2` or `3`, default `3`)
  - `corner_radius_px`: Rounded corner radius (default `34`)
  - `gutter_px`: Dark charcoal film gutter spacing (default `18`)

## Steps
1. Partition the `1080×1920` canvas into `3` rounded rectangles (1 wide hero panel on top + 2 side-by-side detail panels below) with `18px` dark charcoal film gutters.
2. Pull `3` distinct non-contiguous live temporal angles from the source clip so every panel displays different framing simultaneously.
3. Cover-crop each panel cleanly (NEVER stretch aspect ratio) and composite through crisp anti-aliased rounded alpha masks (`corner_radius_px=34`).
4. Breathe the top/bottom split ratio subtly across time for organic motion.
5. Record `panel_count` and `corner_radius_px`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Panels: `3`; corner radius: `34px`; gutter: `18px`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `panel_count >= 2` and `corner_radius_px >= 12`.

## Source Reel Links
- https://www.instagram.com/reel/DZvB3AcoKTT/ (18 Jun 2026 — @justinodisho split-screen video effects, 71K plays)
- https://www.instagram.com/reel/DfPpCRMoxh5/ (2 Nov 2026 — @justinodisho rounded border Reel layouts, 27K plays)
- https://www.instagram.com/reel/Ddt1XCgo9TH/ (25 Sep 2026 — @justinodisho rounded crop borders, 21K plays)
