---
id: 123
name: DaVinci Resolve node-tree colour pipeline
slug: davinci-node-tree-colour-pipeline
difficulty: Intermediate–Advanced
implementability: Medium
triggers:
  - davinci node tree
  - node colour pipeline
  - colour density grade
  - cinema node grade
  - resolve powergrade
---

# DaVinci Resolve node-tree colour pipeline (#123)

## Triggers
`davinci node tree`, `node colour pipeline`, `colour density grade`, `cinema node grade`, `resolve powergrade`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `look_preset`: Node 4 creative look (`"teal_orange"`, `"midnight_crimson"`, or `"emerald_gold"`, default `"teal_orange"`)

## Steps
1. Execute an explicit 6-node ordered cinema colour pipeline:
   - **Node 1:** Exposure & S-curve contrast
   - **Node 2:** Clean white-balance neutralization
   - **Node 3:** Subtractive colour-density saturation (richer hues without clipping)
   - **Node 4:** Creative split-tone look (`teal_orange` / `midnight_crimson` / `emerald_gold`)
   - **Node 5:** Soft highlight halation bloom
   - **Node 6:** Edge vignette & micro-contrast polish
2. Open with a sleek `0.9s` vertical before/after split wipe proving the grade transformation live.
3. Save `node_tree_recipe.json` documenting every node's parameters.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default look: `"teal_orange"`, 6 ordered nodes + `0.9s` wipe proof

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `node_count == 6`, `recipe_path` exists, `mean_rgb_delta >= 5.0`.

## Source Reel Links
- https://www.instagram.com/reel/DbBtNcDRmBr/ (@ivarbrauer, DaVinci Resolve node-tree pipeline)
- https://www.instagram.com/reel/DKNUbdJSREc/ (@theqazman, Colour-density saturation method)
