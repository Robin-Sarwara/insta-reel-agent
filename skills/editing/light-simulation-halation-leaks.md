---
id: 29
name: Light simulation: halation, light leaks and glint
slug: light-simulation-halation-leaks
difficulty: Intermediate
implementability: High
triggers:
  - halation
  - light leak
  - light leaks
  - glint
  - film glow
  - edge glow
  - film grain
  - vintage film
  - dreamy glow
---

# Light simulation: halation, light leaks and glint (#29)

## Triggers
`halation`, `light leak`, `light leaks`, `glint`, `film glow`, `edge glow`, `film grain`, `vintage film`, `dreamy glow`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `halation_strength`: Orange-red highlight halo strength (default `0.55`)
  - `leak_strength`: Moving amber/crimson light-leak intensity (default `0.34`)
  - `grain_pct`: Fine monochrome 35mm film grain percentage (default `4.5`)

## Steps
1. Extract bright highlights above luminance `0.72`, downsample to quarter-res, and blur at two radii (tight + wide) to simulate optical film halation.
2. Tint the halation mask warm orange-red `(R=1.0, G=0.35, B=0.08)` and screen-blend cleanly over the source frames.
3. Generate a soft drifting warm amber/crimson edge light-leak gradient sweeping slowly across the edges and screen-blend it.
4. Add fine monochrome film grain (`4.5%`, zero colour noise) so footage reads unmistakably shot on 35mm film.
5. Measure `mean_rgb_delta` and record `halation_applied=True`, `grain_pct`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Highlight threshold: `0.72`; halation tint: orange-red; grain: `4.5%` mono

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `halation_applied == true`, `grain_pct > 0`, and `mean_rgb_delta >= 1.5`.

## Source Reel Links
- https://www.instagram.com/reel/DeJ-1tEIYR0/ (6 Oct 2026 — @justinodisho film halation simulated colour, 86K plays)
- https://www.instagram.com/reel/DRulAgQDpgl/ (1 Dec 2025 — @justinodisho film halation, 119K plays)
- https://www.instagram.com/reel/DRFXtBdDiJw/ (15 Nov 2025 — @justinodisho Light Leaks Video Effect, 17K plays)
- https://www.instagram.com/reel/DRz908ViW7u/ (3 Dec 2025 — @justinodisho DIY light leak transitions, 30K plays)
- https://www.instagram.com/reel/DgIemDAhFqs/ (24 Nov 2026 — @justinodisho Glint FX, 28K plays)
- https://www.instagram.com/reel/DR47_MWiSwi/ (5 Dec 2025 — @justinodisho dreamy glow look, 45K plays)
