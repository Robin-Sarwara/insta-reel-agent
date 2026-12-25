---
id: 99
name: Puzzle / shatter / broken-glass transition
slug: puzzle-shatter-glass-transition
difficulty: Easy
implementability: Medium
triggers:
  - shatter transition
  - broken glass transition
  - puzzle shatter
  - glass shards cut
  - voronoi shatter
---

# Puzzle / shatter / broken-glass transition (#99)

## Triggers
`shatter transition`, `broken glass transition`, `puzzle shatter`, `glass shards cut`, `voronoi shatter`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `transition_count`: Number of shatter transitions placed across cuts (default `3`)
  - `shard_count`: Number of Voronoi glass/puzzle shards (`18..28`, default `24`)

## Steps
1. Select `transition_count` shot-cut timestamps (or evenly spaced joins across the timeline).
2. Precompute `shard_count` deterministic Voronoi polygon shards on a `270x480` grid upscaled with `INTER_NEAREST` and crisp ice-white crack outlines along shard boundaries.
3. Over each `0.72s` shatter window, translate and rotate shards outward with Flow-2 cubic acceleration to reveal Frame B beneath.
4. Synthesize procedural broken-glass shatter SFX (high-passed metallic burst + sparkling chime partials) spotted `2 frames` before each break and mix into the output audio track.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `3` transitions, `24` Voronoi shards, `0.72s` window, SFX pre-roll `-2` frames

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `transition_count >= 2`, `shard_count >= 12`, `glass_sfx_spotted == True`, `mean_rgb_delta >= 1.0`.

## Source Reel Links
- https://www.instagram.com/reel/DgnLOKTRoze/ (@sanjay_editx7, #11 Puzzle transition tutorial)
- https://www.instagram.com/reel/DgDMI7Xxg_4/ (@sanjay_editx7, #11 Puzzle transition tutorial)
- https://www.instagram.com/reel/Ddod8enB58G/ (@sanjay_editx7, #11 Broken glass tutorial)
