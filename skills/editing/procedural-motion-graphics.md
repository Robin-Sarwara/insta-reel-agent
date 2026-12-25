---
id: 35
name: Procedural motion graphics (Wiggle, Clone, Spacer)
slug: procedural-motion-graphics
difficulty: Intermediate
implementability: High
triggers:
  - wiggle
  - clone fx
  - spacer
  - procedural motion
  - floating text
  - clone array
  - letter spacing pulse
  - motion graphics
---

# Procedural motion graphics (Wiggle, Clone, Spacer) (#35)

## Triggers
`wiggle`, `clone fx`, `spacer`, `procedural motion`, `floating text`, `clone array`, `letter spacing pulse`, `motion graphics`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `plan.title_text`: Hero title string (default `"APEX"`)
- `params`:
  - `mode`: `"wiggle_clone_spacer"` | `"wiggle"` | `"clone"` | `"spacer"` (default `"wiggle_clone_spacer"`)
  - `clone_count`: Symmetrical echo copies behind hero text (`2..6`, default `4`)
  - `wiggle_px`: Seeded smooth float amplitude in pixels (default `14.0`)
  - `wiggle_seed`: Deterministic RNG/phase seed (default `42`)

## Steps
1. Render crisp bold hero text using Pillow; auto-scale font size down if expanded spacing + wiggle exceeds the inner IG safe zone (`[120..960, 320..1500]`).
2. Compute deterministic multi-frequency sine-noise wiggle (`dx`, `dy`, `rotation`) seeded by `wiggle_seed`.
3. Render `clone_count` symmetrical vertical echo layers behind the hero title with scale falloff (`0.94^k`) and alpha falloff (`0.42 -> 0.10`) breathing smoothly over time.
4. Animate eased letter spacing (`spacer`) widening and tightening smoothly (`0..22px`).
5. Composite echoes then sharp hero text per frame and record the union `text_bboxes` envelope strictly inside safe zones.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default wiggle: `14px` seeded (`seed=42`); clones: `4` symmetrical echoes; spacer pulse: `0..22px`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `clone_count >= 2` and `text_bboxes` strictly inside IG safe zone `[100, 180, 980, 1560]`.

## Source Reel Links
- https://www.instagram.com/reel/DePLgdDoVU2/ (@justinodisho, Wiggle FX)
- https://www.instagram.com/reel/DRKniWlCc2e/ (@justinodisho, Clone FX)
- https://www.instagram.com/reel/DRC1rnHjr-w/ (@justinodisho, Spacer FX)
