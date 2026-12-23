---
id: 25
name: Scrolling-strip, blind and calendar-intro templates
slug: scrolling-strip-calendar-template
difficulty: Intermediate
implementability: High
triggers:
  - scrolling strip
  - filmstrip
  - calendar intro
  - month intro
  - strip scroll
  - character strip
  - template intro
---

# Scrolling-strip, blind and calendar-intro templates (#25)

## Triggers
`scrolling strip`, `filmstrip`, `calendar intro`, `month intro`, `strip scroll`, `character strip`, `template intro`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `template_mode`: `"scrolling_strip" | "calendar_intro"` (default `"scrolling_strip"`)
  - `strip_panels`: Number of panels in the scrolling strip (default `4`)

## Steps
1. In `"scrolling_strip"` mode, sample `4` equal-width distinct angles from the clip, stitch them into a continuous horizontal filmstrip band with crisp cinema border bars and dividers, scroll smoothly across the frame over a dimmed dark backdrop, and punctuate angle passes with subtle white-flash accents.
2. In `"calendar_intro"` mode, scroll a bold vertical month list over dimmed live footage with the active month highlighted larger and a soft mirror reflection underneath.
3. Record `template_mode` and `strip_panels` metadata.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `"scrolling_strip"`, `4` panels

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `strip_panels >= 3`.

## Source Reel Links
- https://www.instagram.com/reel/DfrgUn-CKbz/ (13 Nov 2026 — wide-angle scrolling strip animation)
- https://www.instagram.com/reel/DgUr-XAiqWK/ (29 Nov 2026 — month-names scrolling calendar intro)
