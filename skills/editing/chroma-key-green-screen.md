---
id: 15
name: Chroma key (green-screen removal)
slug: chroma-key-green-screen
difficulty: Intermediate
implementability: High
triggers:
  - chroma
  - chroma key
  - green screen
  - greenscreen
  - key out
  - spill suppression
  - green overlay
---

# Chroma key (green-screen removal) (#15)

## Triggers
`chroma`, `chroma key`, `green screen`, `greenscreen`, `key out`, `spill suppression`, `green overlay`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `overlay_path`: Optional external green-screen overlay image/video path
  - `hue_min`: HSV green low bound (default `35`)
  - `hue_max`: HSV green high bound (default `85`)

## Steps
1. Load `overlay_path` if supplied; otherwise generate a crisp animated `#00FF00` green-screen overlay containing rising golden amber spark streaks and subtle corner frame ticks.
2. Convert overlay frames to HSV and build a feathered green-key alpha mask (`H in [35..85]`, `S > 70`, `V > 60`).
3. Apply edge green-channel spill suppression (`G = min(G, 0.5*(R+B))`) so zero green halo contaminates edges.
4. Composite the keyed overlay cleanly over the source car footage and record `keyed_pixels_pct` and `spill_cleaned=True`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- HSV key range: `H 35..85`, `S > 70`, `V > 60`, feathered spill cleanup

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `keyed_pixels_pct > 1.0` and `spill_cleaned == true`.

## Source Reel Links
- https://www.instagram.com/reel/De_eA37TjaC/ (27 Oct 2026 — green-screen chroma key + HSL cleanup)
- https://www.instagram.com/reel/DevqTDLRVDX/ (20 Oct 2026 — green-text chroma matte)
- https://www.instagram.com/reel/DebYGUnxqOs/ (13 Oct 2026 — Mexico green-text chroma key)
- https://www.instagram.com/reel/DeL8IPCi6nn/ (7 Oct 2026 — green-text title chroma key)
