---
id: 82
name: BENS hook formula (Big, Easy, New, Safe)
slug: bens-hook-formula
difficulty: Beginner
implementability: High
triggers:
  - bens hook
  - big easy new safe
  - hook formula
  - viral opening hook
  - bens framework
---

# BENS hook formula (Big, Easy, New, Safe) (#82)

## Triggers
`bens hook`, `big easy new safe`, `hook formula`, `viral opening hook`, `bens framework`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `hook_text`: Optional opening headline
  - `big`: Value/scale promise text
  - `easy`: Low-effort promise text
  - `new`: Novelty/fresh-angle promise text
  - `safe`: Low-risk/proven guarantee text
  - `hook_sec`: Display duration in seconds (default `2.6`)

## Steps
1. Populate all 4 BENS pillars (`big`, `easy`, `new`, `safe`) from params or subject-aware defaults derived from `plan.title_text`.
2. Score `bens_score = count(non-empty pillars)` (expected `4/4`).
3. Render the top safe-zone hook card (`x=140..940, y=340..440`) and 4 horizontal `B · E · N · S` proof pills (`x=140..940, y=454..514`), lighting each pillar gold sequentially across the first `1.6s`.
4. Write `bens_hook_report.json` with the full pillar text, headline, and score.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default `hook_sec=2.6s`, sequential highlight sweep `0.0 -> 1.6s`, top safe zone (`y=340..514`)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `bens_score == 4`, `len(pillars) == 4`, `report_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/C77EyGeud8k/ (@adamwienckowski, #4 BENS hook formula: Big, Easy, New, Safe)
