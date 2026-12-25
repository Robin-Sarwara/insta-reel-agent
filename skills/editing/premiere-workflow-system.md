---
id: 38
name: Premiere workflow system
slug: premiere-workflow-system
difficulty: Beginner
implementability: High
triggers:
  - premiere workflow
  - nested sequence
  - subsequence
  - safe margin guides
  - vertical workspace
  - effect preset
  - workflow system
---

# Premiere workflow system (#38)

## Triggers
`premiere workflow`, `nested sequence`, `subsequence`, `safe margin guides`, `vertical workspace`, `effect preset`, `workflow system`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `nested_clips`: Number of logical nested sub-composition nodes (`2..4`, default `2`)
  - `show_guides`: Render subtle safe-margin corner guide brackets (default `True`)

## Steps
1. Write `premiere_workflow_preset.json` capturing the vertical `1080x1920 @ 30fps` nested sub-composition graph, IG safe-margin bounds (`[100, 180, 980, 1560]`), and export/color preset parameters.
2. Apply clean nested-sequence normalization across frames.
3. When `show_guides=True`, overlay minimal translucent white safe-margin corner brackets at `[100, 180, 980, 1560]` plus a compact `"9:16 SAFE"` badge inside `[130, 200, 320, 240]`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Safe margins: `[100, 180, 980, 1560]`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `safe_margins_verified=True`, `nested_clips >= 1`, `preset_path` exists.

## Source Reel Links
- https://www.instagram.com/reel/Dclu-T-IQ9e/ (@justinodisho, Nest vs subsequence)
- https://www.instagram.com/reel/Dem0ANNI62t/ (@justinodisho, Vertical workspace & safe margins)
- https://www.instagram.com/reel/DQPOaOcjqPb/ (@justinodisho, Effect presets & dashboard)
