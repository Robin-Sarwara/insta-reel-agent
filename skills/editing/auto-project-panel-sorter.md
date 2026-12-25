---
id: 61
name: Automatic project-panel sorting by asset type
slug: auto-project-panel-sorter
difficulty: Beginner
implementability: High
triggers:
  - project sorter
  - sort assets
  - auto sort
  - organize bins
  - asset bins
  - project panel sort
  - media organizer
---

# Automatic project-panel sorting by asset type (#61)

## Triggers
`project sorter`, `sort assets`, `auto sort`, `organize bins`, `asset bins`, `project panel sort`, `media organizer`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `scan_dir`: Optional directory to classify (defaults to `input_video.parent`)
  - `hud_sec`: Duration to show the frosted bin-summary HUD card (`1.5..3.5`, default `2.6`)

## Steps
1. Scan files in `scan_dir` (ensuring `input_video` is always included) and classify each into `01_Video`, `02_Audio`, `03_Images`, `04_Graphics_Data`, or `05_Other`.
2. Write `sorted_project_manifest.json` containing bin counts and filenames.
3. Render a sleek frosted dark **Project Bins HUD** card strictly inside the upper safe zone (`x=140..940, y=340..500`) during `0 .. hud_sec` with an eased fade-out.
4. Record `assets_scanned`, `bins_populated`, `manifest_path`, and `text_bboxes`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default HUD: `x=[140..940], y=[340..500]`, `hud_sec=2.6s`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `assets_scanned >= 1`, `bins_populated >= 1`, `manifest_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DbotW05JbAa/ (@premiere_gal, Automatic project-panel sorting by asset type)
