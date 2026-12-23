---
id: 23
name: Lyrics and kinetic-typography edits
slug: lyrics-kinetic-typography
difficulty: Intermediate
implementability: High
triggers:
  - lyrics
  - lyric edit
  - kinetic typography
  - typography
  - kinetic text
  - lyric cards
  - hook phrases
  - song lyrics
  - shayari
---

# Lyrics and kinetic-typography edits (#23)

## Triggers
`lyrics`, `lyric edit`, `kinetic typography`, `typography`, `kinetic text`, `lyric cards`, `hook phrases`, `song lyrics`, `shayari`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `caption_text`: Multi-phrase lyric/hook lines separated by `.`, `!`, `?`, or `|`
- `params`:
  - `accent_color_hex`: Emphasis colour (default `"#FF3B30"`)
  - `font_size`: Display size (default `64`)

## Steps
1. Split `caption_text` on sentence boundaries (`(?<=[.!?|])\s+`) into concise punchy lyric cards (default 3–4 hype lines if omitted).
2. Detect audio beats via `pro_effects.detect_audio_beats` and snap phrase entrances cleanly across the clip timeline.
3. Render each bold lyric card with crisp dark outline, subtle translucent backdrop glow, fade + scale-pop entrance (`0.82 -> 1.00`), and alternating emphasis word colour.
4. Keep every lyric card strictly inside IG bottom safe zones (`x in [120..960]`, `y in [1160..1460]`).
5. Record `phrase_count` and exact `text_bboxes` for validation.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Safe zone bounds: `x0 >= 120`, `x1 <= 960`, `y0 >= 1160`, `y1 <= 1460`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames, safe zones.
- Skill-specific: `phrase_count >= 3` and `text_bboxes` non-empty & inside IG safe zones.

## Source Reel Links
- https://www.instagram.com/reel/DfYsypXTPj4/ (5 Nov 2026 — lyric edit with speed curves)
- https://www.instagram.com/reel/DfzBNefyJUH/ (16 Nov 2026 — lyric text over photo stack)
