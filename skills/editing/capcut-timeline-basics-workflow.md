---
id: 1
name: CapCut timeline basics and project workflow
slug: capcut-timeline-basics-workflow
difficulty: Beginner
implementability: High
triggers:
  - capcut basics
  - timeline basics
  - split entrance
  - 9:16 crop
  - project workflow
  - basic edit
  - overlay basics
---

# CapCut timeline basics and project workflow (#1)

## Triggers
`capcut basics`, `timeline basics`, `split entrance`, `9:16 crop`, `project workflow`, `basic edit`, `overlay basics`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `split_segments`: Number of clean timeline split chapters (`3..5`, default `3`)
  - `entrance_sec`: Horizontal Split curtain entrance duration (`0.3..0.8`, default `0.5`)

## Steps
1. Enforce a vertical `1080x1920` (9:16) canvas before arranging segments.
2. Partition the clip cleanly into `split_segments` chapters and apply a crisp horizontal **Split** curtain entrance opening from `30%` on frame `0` to `100%` over `entrance_sec` on a dark charcoal studio canvas (`RGB(26,28,34)`).
3. Apply subtle clean contrast polish (`1.04×`) and composite a sleek rounded PIP thumbnail overlay inside the upper-left safe zone (`x=140..360`, `y=340..500`) previewing the upcoming segment angle.
4. Write `timeline_project.json` recording the track, segment, and overlay graph.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `split_segments=3`, `entrance_sec=0.5s`, PIP `220x160`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `aspect_ratio=="9:16"`, `split_segments >= 3`, `overlay_applied=True`.

## Source Reel Links
- https://www.instagram.com/reel/DfRpiT4i4Gp/ (@editionbykaush, beginner CapCut walkthrough)
