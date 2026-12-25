---
id: 84
name: Storyboarding and shot-list previsualisation
slug: storyboarding-shot-list-previz
difficulty: Beginner
implementability: High
triggers:
  - storyboard
  - shot list
  - previz
  - previsualisation
  - contact sheet storyboard
---

# Storyboarding and shot-list previsualisation (#84)

## Triggers
`storyboard`, `shot list`, `previz`, `previsualisation`, `contact sheet storyboard`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `shot_count`: Number of storyboard beats to extract (default `6`, clamped `4..6`)
  - `preview_sec`: Duration of opening mini-storyboard strip overlay (default `2.0`)

## Steps
1. Sample `shot_count` evenly spaced beat frames from the video and measure brightness and edge density per beat to classify shot size (`WIDE`, `MEDIUM`, `CLOSE-UP`) and camera motion note.
2. Render a crisp `2x3` visual storyboard contact sheet (`storyboard_sheet.png`, `1080x1020` dark slate canvas with header, labelled thumbnails, shot sizes, and timecodes).
3. Write `shot_list.json` with the full structured shot list.
4. Overlay an opening `preview_sec` 3-panel mini-storyboard strip + `"STORYBOARD PREVIZ · N SHOTS"` header inside the lower safe zone (`x=140..940, y=1230..1465`) with smooth fade-out.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default `shot_count=6`, `preview_sec=2.0s`, contact sheet `1080x1020`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `shot_count >= 4`, `storyboard_path` exists, `shot_list_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/p/DFIgGJmP4IC/ (@adamwienckowski, #6 Storyboarding carousel)
- https://www.instagram.com/p/C8-czI2SjdK/ (@adamwienckowski, #6 Shot-list breakdown)
- https://www.instagram.com/reel/C6mEbbYxk9z/ (@adamwienckowski, #6 Previsualisation reel)
- https://www.instagram.com/reel/C6rnJLQuVJW/ (@adamwienckowski, #6 Visual beat planning)
