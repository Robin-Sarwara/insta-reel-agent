---
id: 124
name: Hand-tracked projectile / web VFX composite
slug: energy-beam-projectile-vfx
difficulty: Advanced
implementability: Medium
triggers:
  - energy beam vfx
  - projectile vfx
  - web shooter vfx
  - headlight laser arc
  - lightning bolt composite
---

# Hand-tracked projectile / web VFX composite (#124)

## Triggers
`energy beam vfx`, `projectile vfx`, `web shooter vfx`, `headlight laser arc`, `lightning bolt composite`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `burst_count`: Number of energy/lightning burst discharges (default `3`)
  - `beam_color_hex`: Core additive glow colour (default `"#00E5FF"`)

## Steps
1. Locate the hero's brightest focal emitter (headlight, emblem, or hand highlight) inside the neural `rembg` hero mask.
2. Fire `burst_count` animated fractal midpoint-displacement **electric energy / laser arcs** (white-hot core + cyan/gold additive glow + flying sparks).
3. Apply a punchy 4-frame impact camera shake on discharge.
4. Synthesize procedural electric zap/whoosh + bass thump SFX and mix cleanly into the audio track.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `3` bursts, `#00E5FF` core glow, fractal arcs + sparks + zap SFX

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `burst_count >= 2`, `beam_frames >= 12`, `sfx_mixed == True`, `mean_rgb_delta >= 2.0`.

## Source Reel Links
- https://www.instagram.com/reel/DcLvqzeSrqW/ (@vitzai_visuals, #124 Web-shooter / projectile VFX composite)
