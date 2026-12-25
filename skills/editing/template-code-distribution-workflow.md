---
id: 120
name: Template-code distribution workflow
slug: template-code-distribution-workflow
difficulty: Beginner
implementability: High
triggers:
  - template code
  - template distribution
  - comment keyword template
  - shareable template
  - capcut template code
---

# Template-code distribution workflow (#120)

## Triggers
`template code`, `template distribution`, `comment keyword template`, `shareable template`, `capcut template code`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `template_code`: Optional deterministic template identifier (auto-derived from `plan.title_text` as `APX-<SUBJECT>-9X16`)
  - `cta_keyword`: Single uppercase comment keyword (default `"TEMPLATE"`)
  - `slot_count`: Number of replaceable media slots in the template manifest (default `4`, clamped `3..8`)

## Steps
1. Build a deterministic `template_code`, single-word `cta_keyword`, and slot timing table covering the video duration.
2. Save `template_code_package.json` with code metadata, `9:16` / `30fps` spec, slot timings, and comment-keyword DM delivery copy.
3. Render an opening `2.0s` top safe-zone badge (`"TEMPLATE CODE · <code>"`, `y=340..418`), subtle middle slot indicator badges (`"SLOT 01"`..`"SLOT N"`, `y=345..405`) with a brief 2-frame brightness pulse at each cut, and a closing `2.0s` lower safe-zone CTA pill (`COMMENT "<KEYWORD>" FOR CODE`, `y=1355..1445`).
4. Record `template_code`, `slot_count`, `cta_keyword`, `package_path`, and `text_bboxes`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default `slot_count=4`, `cta_keyword="TEMPLATE"`, strict safe zones

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: non-empty `template_code`, `slot_count >= 3`, single-word `cta_keyword`, `package_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DE_xgKSPyKL/ (@lokesh_rautela_8 / viral50, #120 Template-code distribution workflow)
