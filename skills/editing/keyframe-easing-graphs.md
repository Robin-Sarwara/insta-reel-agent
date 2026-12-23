---
id: 2
name: Keyframe animation and easing graphs
slug: keyframe-easing-graphs
difficulty: Beginner
implementability: High
triggers:
  - keyframe
  - keyframes
  - easing
  - graph
  - ease
  - quad in
  - cubic out
  - bounce out
  - camera path
  - pan zoom
---

# Keyframe animation and easing graphs (#2)

## Triggers
`keyframe`, `keyframes`, `easing`, `graph`, `ease`, `quad in`, `cubic out`, `bounce out`, `camera path`, `pan zoom`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `target_duration_sec`: Desired duration in seconds (default `8.0s`)
- `params`:
  - `easing`: `"quad_in" | "ease_in_out" | "cubic_out" | "bounce_out"` (default `"ease_in_out"`)
  - `keyframes`: Optional list of `[t_norm, scale, pan_x_px, pan_y_px, rot_deg]`

## Steps
1. Define a multi-point keyframe camera path across normalized time `[0.0 .. 1.0]` controlling scale, X/Y pan, and subtle rotation.
2. Interpolate between consecutive keyframes using the selected easing graph (`quad_in`, `ease_in_out`, `cubic_out`, or `bounce_out`).
3. Apply each frame's affine transform with `cv2.warpAffine(..., flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)`.
4. Record `keyframe_count`, `easing`, `max_scale_delta`, and `max_pan_px` for validation.
5. Encode cleanly with trimmed/faded audio.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default path: `4` keyframes (`1.00 -> 1.14 -> 1.06 -> 1.12` scale, `-42..+38px` pan, `±2.2°` tilt)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `keyframe_count >= 3` and (`max_scale_delta >= 0.05` or `max_pan_px >= 15`).

## Source Reel Links
- https://www.instagram.com/reel/Dgt6j4nM-sP/ (8 Dec 2026 — fast keyframing route animation)
- https://www.instagram.com/reel/DedrexDzpks/ (13 Oct 2026 — scale-up with Quad In graph easing)
- https://www.instagram.com/reel/DeED-JZTYbI/ (4 Oct 2026 — running-character keyframed reveal)
