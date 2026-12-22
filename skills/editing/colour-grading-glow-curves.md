---
id: 19
name: Colour grading, filters, glow and curves
slug: colour-grading-glow-curves
difficulty: Intermediate
implementability: High
triggers:
  - colour
  - color
  - grade
  - grading
  - filter
  - glow
  - curves
  - moody
  - cinematic look
  - black gold
  - dreamy
  - teal orange
  - pink fuzz
---

# Colour grading, filters, glow and curves (#19)

## Triggers
`colour`, `color`, `grade`, `grading`, `filter`, `glow`, `curves`, `moody`, `cinematic look`, `black gold`, `dreamy`, `teal orange`, `pink fuzz`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `preset`: `"black_gold" | "dreamy_glow" | "teal_orange" | "pink_fuzz"` (default `"black_gold"`)
  - `curves_strength`: S-curve contrast strength (`0.0–0.8`, default `0.45`)
  - `glow_strength`: Screen-blended highlight bloom strength (`0.0–0.7`, default `0.35`)

## Steps
1. Apply a clean black/white-point S-curve per channel (pulling shadows deeper, lifting bright highlights).
2. Apply the selected look preset:
   - `black_gold`: rich deep shadows, warm amber/gold highlights, refined saturation
   - `dreamy_glow`: soft lifted blacks, airy warm highlights, gentle haze
   - `teal_orange`: cinematic cool teal shadows paired with warm amber mid/highlights
   - `pink_fuzz`: pastel magenta/violet sky tint and dreamy contrast
3. Extract bright highlights above threshold (`> 175`), apply Gaussian bloom blur, and screen-blend back using `glow_strength`.
4. Measure mean absolute RGB delta across sampled frames before and after grading and store `mean_rgb_delta` in metadata.
5. Re-encode with preserved audio track.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default preset: `black_gold`
- Curves strength: `0.45`; glow strength: `0.35`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `mean_rgb_delta >= 1.5` (visible colour/glow change verified).

## Source Reel Links
- https://www.instagram.com/reel/Dd3PeduqY9X/ (29 Sep 2026 — viral cloud edit: curves, glow, Pink Fuzz)
- https://www.instagram.com/reel/DdoHjNMPenV/ (23 Sep 2026 — high-quality car edit: Black Gold, Smart HDR)
- https://www.instagram.com/reel/Ddli3rVTioH/ (22 Sep 2026 — smart filters guide)
- https://www.instagram.com/reel/DgKNugmxTkF/ (25 Nov 2026 — Jatayu Dreamy Glow/Sunset)
- https://www.instagram.com/reel/DdV0PFVx6QR/ (16 Sep 2026 — white/black point curves)
