---
id: 102
name: Particle / environment VFX overlays
slug: particle-environment-vfx
difficulty: Easy
implementability: High
triggers:
  - particles
  - fire embers
  - fire wisps
  - snow particles
  - sun rays
  - scarlet smoke
  - environment vfx
  - sparks overlay
---

# Particle / environment VFX overlays (#102)

## Triggers
`particles`, `fire embers`, `fire wisps`, `snow particles`, `sun rays`, `scarlet smoke`, `environment vfx`, `sparks overlay`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `preset`: `"fire_embers"` | `"snow_wind"` | `"sun_rays"` | `"scarlet_smoke"` (default `"fire_embers"`)
  - `particle_count`: Deterministic procedural particle count (`40..140`, default `85`)
  - `seed`: RNG seed for reproducible motion (default `77`)

## Steps
1. Initialize `particle_count` deterministic particles with seeded positions, velocities, radii, depths, and oscillation phases.
2. Apply subtle matching atmospheric base tint (warm dusk `0.92×` for `fire_embers`, cool slate for `snow_wind`, golden lift for `sun_rays`, desaturated moody crimson for `scarlet_smoke`).
3. Render depth-layered procedural particles (elongated glowing amber embers with sinusoidal wind curl for `fire_embers`; drifting soft snowflakes for `snow_wind`; top-edge diagonal volumetric light shafts + dust motes for `sun_rays`; soft drifting crimson smoke plumes + embers for `scarlet_smoke`).
4. Screen-blend overlays cleanly so the hero subject remains sharp and legible.
5. Record `preset`, `particle_count`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default preset: `fire_embers`, `particle_count=85`, `seed=77`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `particle_count >= 30` and `mean_rgb_delta >= 1.5`.

## Source Reel Links
- https://www.instagram.com/reel/DfmxokwhFPm/ (@sanjay_editx7, Fire Particles)
- https://www.instagram.com/reel/DfXZUHjBXHe/ (@sanjay_editx7, Snow Particle Effects)
- https://www.instagram.com/reel/DfU0CQHIYqk/ (@sanjay_editx7, Sunlight Effects)
- https://www.instagram.com/reel/Dd4Hbl1IgNq/ (@sanjay_editx7, Scarlet Effects)
