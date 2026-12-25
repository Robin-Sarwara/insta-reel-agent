---
id: 111
name: Hand-drawn Order-In stroke as a video matte
slug: hand-drawn-order-in-stroke-matte
difficulty: Intermediate
implementability: High
triggers:
  - order in stroke
  - hand drawn matte
  - brush stroke matte
  - stroke reveal
  - paint stroke video
  - handwriting matte
---

# Hand-drawn Order-In stroke as a video matte (#111)

## Triggers
`order in stroke`, `hand drawn matte`, `brush stroke matte`, `stroke reveal`, `paint stroke video`, `handwriting matte`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `reveal_sec`: Duration for sequential Order-In brush strokes (`1.6..3.2`, default `2.4`)
  - `brush_width_px`: Thickness of each calligraphic matte stroke (`55..110`, default `84`)
  - `stroke_count`: Number of zig-zagging sweep strokes (`3..6`, default `4`)

## Steps
1. Generate `stroke_count` expressive Bezier brush paths sweeping across the hero vehicle band (`x=140..940`, `y=420..1460`).
2. Composite onto a rich dark charcoal studio canvas (`RGB(26, 28, 34)` so frames stay well above black thresholds).
3. Starting at `26%` progress on frame `0`, sequentially paint each stroke in Order-In fashion up to `100%` at `reveal_sec`, adding rounded caps, subtle chalky white edge outlines, and a glowing brush tip.
4. Over the next `0.75s`, smoothly expand the stroke matte to full-frame (`1.0`) and hold the crisp full reveal for the remainder of the Reel.
5. Record `stroke_count`, `reveal_frames`, and `brush_width_px`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default matte: `stroke_count=4`, `brush_width_px=84`, `reveal_sec=2.4s`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `stroke_count >= 3`, `reveal_frames >= 30`, `brush_width_px >= 40`.

## Source Reel Links
- https://www.instagram.com/reel/Dc3sj0hsnpm/ (@rajxeditx_04, Hand-drawn Order-In text video matte)
