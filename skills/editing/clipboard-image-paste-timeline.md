---
id: 64
name: Clipboard image paste straight to timeline
slug: clipboard-image-paste-timeline
difficulty: Beginner
implementability: High
triggers:
  - clipboard paste
  - paste image timeline
  - reference card overlay
  - polaroid paste
  - quick image insert
---

# Clipboard image paste straight to timeline (#64)

## Triggers
`clipboard paste`, `paste image timeline`, `reference card overlay`, `polaroid paste`, `quick image insert`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `clipboard_image_path`: Optional local path to an image asset to paste onto the timeline; if omitted or missing, extracts a hero frame from ~55% of the video
  - `insert_at_sec`: Timeline insertion timestamp in seconds (default `0.6`)
  - `hold_sec`: Duration the pasted reference card stays on screen (default `2.4`)

## Steps
1. Load `clipboard_image_path` if present and valid; otherwise capture a clean frame from ~55% through the clip (`source_mode: "frame_snapshot"` vs `"clipboard_file"`).
2. Frame the image as a crisp Polaroid-style reference card (`360x440`) with white border, subtle drop shadow, `"CLIPBOARD PASTE"` caption strip, and `-3.0°` tilt.
3. Composite inside the upper-right safe zone (`x=560..920, y=350..790`, strictly within `[120..960, 320..1500]`) with an ease-out peel/pop entrance (`0.38s`), hold (`hold_sec`), and ease-out exit (`0.35s`).
4. Write `pasted_asset_manifest.json` documenting `source_mode`, `insert_at_sec`, `hold_sec`, `card_bbox`, and `resolution`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default placement: `x0=560, y0=350`, `insert_at_sec=0.6s`, `hold_sec=2.4s`, tilt `-3.0°`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `pasted_asset_count >= 1`, `manifest_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DaN48YBJpqZ/ (@premiere_gal, #18 Clipboard image paste straight to timeline)
- https://www.instagram.com/reel/Db6cYhkS1o1/ (@premiere_gal, #18 Quick image insert workflow)
