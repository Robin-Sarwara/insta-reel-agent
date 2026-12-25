---
id: 54
name: Alternating-scene flicker by chunk deletion
slug: alternating-scene-flicker-cuts
difficulty: Medium
implementability: Medium
triggers:
  - scene flicker
  - alternating flicker
  - chunk deletion flicker
  - rapid dual scene cut
  - beat drop flicker
---

# Alternating-scene flicker by chunk deletion (#54)

## Triggers
`scene flicker`, `alternating flicker`, `chunk deletion flicker`, `rapid dual scene cut`, `beat drop flicker`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `chunk_frames`: Frame count per alternating flicker chunk (`2..5`, default `3`)

## Steps
1. Partition the source video into two maximally contrasting visual pools (A vs B) using frame histogram/luminance distance.
2. Hold clean build-up footage (`0–32%`).
3. Across the beat-drop section (`32–78%`), rapidly alternate `chunk_frames`-long chunks between Pool A and Pool B with subtle crisp contrast punch on B-chunks.
4. Resolve into a clean full-frame hero payoff hold (`78–100%`).

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `chunk_frames=3`, flicker band `32–78%`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `flicker_switches >= 12`, `chunk_frames >= 2`, `scene_pair_contrast >= 5.0`.

## Source Reel Links
- https://www.instagram.com/reel/De1Nr0ZRc6m/ (@stevenwommack, N12 Alternating-scene flicker)
