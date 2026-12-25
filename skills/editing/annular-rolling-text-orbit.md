---
id: 107
name: Annular rolling text orbit around a foreground object
slug: annular-rolling-text-orbit
difficulty: Beginner–Intermediate
implementability: High
triggers:
  - annular text
  - rolling text
  - 3d text orbit
  - orbiting text
  - text ring
  - text around car
  - annular rolling
---

# Annular rolling text orbit around a foreground object (#107)

## Triggers
`annular text`, `rolling text`, `3d text orbit`, `orbiting text`, `text ring`, `text around car`, `annular rolling`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `plan.title_text`: Word repeated around the orbital ring (default `"APEX"`)
- `params`:
  - `orbit_text`: Optional override for ring text
  - `orbit_cycles`: Number of revolutions across `target_duration_sec` (`1.0..3.0`, default `1.6`)
  - `rx`: Horizontal ellipse radius in pixels (`240..360`, default `340`)
  - `ry`: Vertical ellipse tilt radius in pixels (`60..115`, default `82`)

## Steps
1. Build a soft hero foreground occlusion mask per frame covering the centered vehicle silhouette (`y=42..86%`, `x=24..76%`, weighted by saturation and edge energy).
2. Pre-render bold repeating glyphs from `f"{orbit_text} • {orbit_text} • "` (`>= 10` glyphs) with crisp stroke.
3. Orbit glyphs along a tilted 3D ellipse centered at `(540, 1040)` so the entire ring stays strictly inside `[120..960, 320..1500]`.
4. Render back-arc glyphs (`sin(theta) < 0`) first at `0.78×` scale and `0.68` opacity masked behind the foreground vehicle silhouette (`1 - fg_mask`); render front-arc glyphs (`sin(theta) >= 0`) on top at `1.00–1.16×` scale with horizontal foreshortening `max(0.22, abs(cos(theta)))`.
5. Record `orbit_glyphs`, `orbit_cycles`, `occluded_back_arc=True`, and union `text_bboxes`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default orbit: `rx=340`, `ry=82`, `orbit_cycles=1.6`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `orbit_glyphs >= 6`, `occluded_back_arc=True`, `text_bboxes` strictly inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DhIrEJSI8-p/ (@rajxeditx_04, 3D annular rolling text around cup)
- https://www.instagram.com/reel/DeXGRnlorzv/ (@rajxeditx_04, Annular rolling text behind character)
