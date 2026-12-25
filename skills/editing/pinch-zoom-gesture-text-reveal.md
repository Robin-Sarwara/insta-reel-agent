---
id: 116
name: Pinch-zoom gesture text reveal
slug: pinch-zoom-gesture-text-reveal
difficulty: Beginner–Intermediate
implementability: High
triggers:
  - pinch zoom text
  - pinch reveal
  - gesture text
  - scale snap text
  - tactile text
  - pinch zoom
---

# Pinch-zoom gesture text reveal (#116)

## Triggers
`pinch zoom text`, `pinch reveal`, `gesture text`, `scale snap text`, `tactile text`, `pinch zoom`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `plan.title_text`: Hero title manipulated by the pinch gesture (default `"APEX"`)
- `params`:
  - `title_text`: Optional override text
  - `min_scale`: Starting compact pinched scale (`0.22..0.40`, default `0.28`)
  - `max_scale`: Target expanded scale (`0.95..1.08`, default `1.02`)
  - `pinch_sec`: Gesture expansion duration (`0.9..1.8`, default `1.3`)

## Steps
1. Render bold crisp `title_text` auto-fitted within `760px` width at `max_scale` so elastic overshoot stays strictly inside `[120..960, 320..1500]`.
2. Draw two sleek minimal translucent finger-pinch indicator rings spreading diagonally apart from the title center during `0 .. pinch_sec`.
3. Scale the title from `min_scale -> max_scale` with a `2`-frame tactile lag behind the finger rings, finishing with a crisp ease-out elastic settle, subtle drop shadow, and brief white snap accent right at release.
4. Fade the pinch rings cleanly after release while holding the crisp full-size title, and record `text_bboxes`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default pinch: `min_scale=0.28`, `max_scale=1.02`, `pinch_sec=1.3s`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `min_scale <= 0.45`, `max_scale >= 0.95`, `pinch_frames >= 20`, `text_bboxes` strictly inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DeWahNPRUYh/ (@stevenwommack, Pinch-zoom gesture text reveal)
