---
id: 81
name: Emotion-led hook + five-person clarity test
slug: emotion-led-hook-clarity-test
difficulty: Beginner
implementability: High
triggers:
  - emotion hook
  - clarity test
  - divergent hook
  - curiosity hook
  - five person test
---

# Emotion-led hook + five-person clarity test (#81)

## Triggers
`emotion hook`, `clarity test`, `divergent hook`, `curiosity hook`, `five person test`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `emotion`: Target hook emotion (`"curiosity"`, `"desire"`, or `"fear"`, default `"curiosity"`)
  - `hook_text`: Optional short on-screen hook (`<= 6` words)
  - `hook_sec`: Display duration in seconds (default `2.5`)

## Steps
1. Build a punchy divergent `on_screen_hook` (`<= 6` words) separate from the longer narrative `spoken_hook`.
2. Score the hook against the 5-point clarity rubric (`under_6_words`, `single_focal_idea`, `zero_jargon`, `emotion_trigger_present`, `divergent_from_spoken`) yielding `clarity_score` (`0..5`, target `>= 4`).
3. Render the bold top safe-zone hook pill and compact rubric sub-badge (`x=140..940, y=340..505`) over the opening `hook_sec` with smooth ease-in/out.
4. Write `hook_clarity_report.json` with the emotion tag, both hooks, rubric breakdown, and score.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default emotion: `"curiosity"`, `hook_sec=2.5s`, top safe zone (`y=340..505`)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `emotion in {"curiosity","desire","fear"}`, `clarity_score >= 4`, `divergent_from_spoken == True`, `report_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/C-h-KOpuxj1/ (@adamwienckowski, #3 Emotion-led hook)
- https://www.instagram.com/reel/DFqR4YSP2hD/ (@adamwienckowski, #3 Five-person clarity test)
- https://www.instagram.com/reel/C--mMaEJJy-/ (@adamwienckowski, #3 Divergent visual hook)
