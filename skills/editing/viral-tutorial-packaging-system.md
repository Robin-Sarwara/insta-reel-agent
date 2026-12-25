---
id: 127
name: Viral tutorial packaging system
slug: viral-tutorial-packaging-system
difficulty: Beginner–Intermediate
implementability: High
triggers:
  - viral packaging
  - tutorial packaging
  - result first hook
  - comment keyword cta
  - gated asset
  - viral hook banner
  - packaging system
---

# Viral tutorial packaging system (#127)

## Triggers
`viral packaging`, `tutorial packaging`, `result first hook`, `comment keyword cta`, `gated asset`, `viral hook banner`, `packaging system`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `hook_text`: Result-first hook (`<= 7` words, default `"WAIT FOR THIS RESULT"`)
  - `cta_keyword`: Single-word keyword CTA (default `"EDIT"`)
  - `settings_badge`: Compact settings readout pill (default `"1080x1920 · 30FPS · PRO"`)

## Steps
1. Clamp `hook_text` to `<= 7` words and `cta_keyword` to one uppercase word.
2. Write `viral_packaging_bundle.json` containing the hook, compact step summary, settings readout, keyword funnel CTA, and save-worthy Instagram caption draft.
3. Render 3 timed overlays strictly inside `[120..960, 320..1500]`:
   - `0.0 .. 1.5s`: High-contrast result-first hook banner pill (`y=360..480`) with amber accent bar.
   - `1.5 .. target_dur - 1.8s`: Minimal frosted settings pill (`y=340..420`).
   - `target_dur - 1.8s .. end`: Dark frosted CTA card (`COMMENT '<KEYWORD>' FOR PRESET`, `y=1260..1420`).
4. Record `hook_text`, `cta_keyword`, `bundle_path`, and `text_bboxes`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default hook: `"WAIT FOR THIS RESULT"`, keyword: `"EDIT"`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `1 <= len(hook_text.split()) <= 7`, `len(cta_keyword.split()) == 1`, `bundle_path` exists, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DdCGf0GRIPt/ (@calen_chan, #1 Top-50 result-first hook)
- https://www.instagram.com/reel/DK4PVwJSjky/ (@suryansh.k_, demand-led edit breakdown)
- https://www.instagram.com/reel/DVpph4nDPq1/ (@who2me, comment-keyword funnel)
