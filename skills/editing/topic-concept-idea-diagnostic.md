---
id: 85
name: Topic-Concept-Idea diagnostic
slug: topic-concept-idea-diagnostic
difficulty: Beginner
implementability: High
triggers:
  - topic concept idea
  - tci diagnostic
  - idea diagnostic
  - hook weakness check
  - concept audit
---

# Topic-Concept-Idea diagnostic (#85)

## Triggers
`topic concept idea`, `tci diagnostic`, `idea diagnostic`, `hook weakness check`, `concept audit`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `topic_score`: Optional score `1..5` for Topic demand/specificity
  - `concept_score`: Optional score `1..5` for Concept angle/framing
  - `idea_score`: Optional score `1..5` for Idea packaging/hook execution
  - `hud_sec`: Duration to display the TCI Diagnostic Card (default `2.5`)

## Steps
1. Evaluate `Topic`, `Concept`, and `Idea` on a `1..5` scale from params or a deterministic heuristic over `plan.goal`, `plan.title_text`, and `plan.caption_text`.
2. Identify `weakest_layer` (`"topic"`, `"concept"`, or `"idea"`) and attach a concrete `recommended_fix`.
3. Render a sleek 3-row frosted **TCI Diagnostic Card** (`x=150..930, y=340..610`) with 5-dot score bars and the highlighted fix tag over the opening `hud_sec` with smooth ease-in/out.
4. Write `tci_diagnostic.json` with scores, weakest layer, and fix note.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default `hud_sec=2.5s`, upper safe zone (`x=150..930, y=340..610`)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: all 3 scores in `1..5`, `weakest_layer in {"topic","concept","idea"}`, `report_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DBHsU1BSVLj/ (@adamwienckowski, #7 Topic-Concept-Idea diagnostic)
