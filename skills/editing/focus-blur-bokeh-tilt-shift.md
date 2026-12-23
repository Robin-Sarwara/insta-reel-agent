---
id: 31
name: Focus blur, bokeh and tilt-shift
slug: focus-blur-bokeh-tilt-shift
difficulty: Intermediate
implementability: High
triggers:
  - focus blur
  - bokeh
  - tilt shift
  - tilt-shift
  - focus pull
  - rack focus
  - shallow depth
  - miniature
---

# Focus blur, bokeh and tilt-shift (#31)

## Triggers
`focus blur`, `bokeh`, `tilt shift`, `tilt-shift`, `focus pull`, `rack focus`, `shallow depth`, `miniature`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `focus_pull_sec`: Opening circular bokeh-to-sharp pull duration (default `1.8`)
  - `band_height_pct`: Sharp horizontal tilt-shift band height `%` (default `28.0`)
  - `feather`: Soft mask feathering value (default `88`)

## Steps
1. During the opening `focus_pull_sec` (`54` frames @ 30fps), perform a smooth circular-disc bokeh focus-pull (`radius 18 -> 0`) boosted slightly on bright highlights to resolve dramatically into tack-sharp footage.
2. For the remainder of the clip, apply a horizontal tilt-shift focus band centered over the car (`band_height_pct=28%`, `feather=88`), keeping the hero car razor-sharp while softly blurring top/bottom borders.
3. Add a subtle chromatic R/B channel shift exclusively inside the blurred zones for authentic lens fringe.
4. Record `focus_pull_frames` and `feather` metadata.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Opening bokeh pull: `1.8s`; tilt-shift band: `28%`, feather: `88`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `focus_pull_frames >= 20` and `feather >= 40`.

## Source Reel Links
- https://www.instagram.com/reel/DQhXfnMCXdO/ (1 Nov 2025 — @justinodisho bokeh blur & focus pull, 17K plays)
- https://www.instagram.com/reel/Dd68m2lIeaR/ (30 Sep 2026 — @justinodisho tilt-shift stylized B&W, 46K plays)
- https://www.instagram.com/reel/DQmapq3DjRR/ (3 Nov 2025 — @justinodisho blurry chromatic aberration, 204K plays)
