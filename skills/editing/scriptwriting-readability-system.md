---
id: 83
name: "Scriptwriting system: structure, one-line spacing, readability, rest"
slug: scriptwriting-readability-system
difficulty: Beginner
implementability: High
triggers:
  - scriptwriting readability
  - one line spacing
  - flesch score
  - script beats
  - readable captions
---

# Scriptwriting system: structure, one-line spacing, readability, rest (#83)

## Triggers
`scriptwriting readability`, `one line spacing`, `flesch score`, `script beats`, `readable captions`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `script_text`: Optional raw script/caption text to format into one-idea-per-line beats
  - `max_words_per_line`: Maximum words per rendered beat line (default `7`, clamped `4..8`)

## Steps
1. Split the script text into double-spaced, one-idea-per-line beats (`<= 8` words per line) with short intentional breathing pauses between beats.
2. Compute pure-Python Flesch Reading Ease and Flesch-Kincaid Grade Level using a syllable estimator.
3. Render a compact opening `2.0s` top safe-zone badge (`"READABILITY · GRADE X.X"`, `y=345..410`) and timed one-line-per-beat lower-third pills (`x=140..940, y=1335..1435`).
4. Write `script_readability.json` with formatted beats, `flesch_reading_ease`, `fk_grade_level`, and `one_idea_per_line: true`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Target Flesch Reading Ease `>= 35.0`, one idea per line, strict safe zones

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `line_count >= 2`, `flesch_reading_ease >= 35.0`, `one_idea_per_line == True`, `report_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DAqhvoDATlq/ (@adamwienckowski, #5 Scriptwriting readability & one-line spacing)
