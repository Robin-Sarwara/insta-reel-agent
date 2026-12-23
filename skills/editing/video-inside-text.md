---
id: 7
name: Video-inside-text (text as a mask)
slug: video-inside-text
difficulty: Intermediate
implementability: High
triggers:
  - video inside text
  - text mask
  - text as mask
  - matte title
  - letter window
  - cutout text
  - intro title mask
  - hollow text
---

# Video-inside-text (text as a mask) (#7)

## Triggers
`video inside text`, `text mask`, `text as mask`, `matte title`, `letter window`, `cutout text`, `intro title mask`, `hollow text`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `title_text`: Short bold 1–2 word title (default `"JESKO"`)
- `params`:
  - `hold_sec`: Seconds footage plays strictly inside letters (default `2.2`)
  - `zoom_sec`: Seconds for Quad-In scale zoom reveal opening into full video (default `1.0`)
  - `max_zoom_scale`: Final matte zoom multiplier (default `6.5`)

## Steps
1. Render a bold oversized word mask (`Pillow` alpha bitmap) centered strictly within Instagram safe zone bounds (`x in [120..960]`, `y in [320..1500]`).
2. Composite the moving video footage *inside* the letter shapes over a deep dark charcoal backdrop (`luma ~18–26` so opening frames stay sleek and never trigger pure-black detection).
3. Add a crisp faint rim outline around the letters so the word reads unmistakably immediately on frame 0.
4. From `hold_sec` to `hold_sec + zoom_sec`, scale the text matte smoothly (`Quad-In`) up to `6.5×` while crossfading alpha open into full-frame moving footage.
5. Hold clean full-frame footage for the remainder and record `text_bboxes`, `mask_frames`, and `title_text`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Initial matte bbox strictly inside `[120..960, 320..1500]`
- Zoom curve: `Quad-In`, `1.0× -> 6.5×`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames, safe zones.
- Skill-specific: `mask_frames >= 15` and `text_bboxes` non-empty & inside IG safe zones.

## Source Reel Links
- https://www.instagram.com/reel/DgZKKqixTSD/ (30 Nov 2026 — NATURE video-inside-text)
- https://www.instagram.com/reel/DedrexDzpks/ (13 Oct 2026 — OCEAN video-inside-text)
- https://www.instagram.com/reel/DeODqEAxlJu/ (7 Oct 2026 — Cinematic text matte)
- https://www.instagram.com/reel/DevqTDLRVDX/ (20 Oct 2026 — green-text title mask)
- https://www.instagram.com/reel/DebYGUnxqOs/ (13 Oct 2026 — Mexico green-text title)
- https://www.instagram.com/reel/DeL8IPCi6nn/ (7 Oct 2026 — green-text title reveal)
