---
id: 87
name: "Logline: Problem-Intention-Obstacle-Solution"
slug: logline-problem-intention-obstacle-solution
difficulty: Intermediate
implementability: High
triggers:
  - logline
  - problem intention obstacle solution
  - pios roadmap
  - story roadmap
  - narrative arc
---

# Logline: Problem-Intention-Obstacle-Solution (#87)

## Triggers
`logline`, `problem intention obstacle solution`, `pios roadmap`, `story roadmap`, `narrative arc`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `problem`: Optional tension/problem beat text
  - `intention`: Optional goal/intention beat text
  - `obstacle`: Optional friction/obstacle beat text
  - `solution`: Optional payoff/solution beat text

## Steps
1. Compile the 4 PIOS components (`problem`, `intention`, `obstacle`, `solution`) from params or smart defaults referencing `plan.title_text`.
2. Join all 4 elements into a single clear `logline` sentence (`>= 20` characters) and save `logline_roadmap.json`.
3. Render timed safe-zone quarter header pills (`PROBLEM`, `INTENTION`, `OBSTACLE`, `SOLUTION`) inside `x=140..940, y=340..465` with distinct colour-coded left accent bars and smooth fade transitions.
4. Record `components_count: 4`, `logline`, `roadmap_path`, and `text_bboxes`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Quarter splits: `25%` each, upper safe zone (`x=140..940, y=340..465`)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `components_count == 4`, `len(logline) >= 20`, `roadmap_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/C7hllRsOwMr/ (@adamwienckowski, #9 Logline PIOS framework)
- https://www.instagram.com/reel/DCmdGDSuIR5/ (@adamwienckowski, #9 Story arc roadmap)
