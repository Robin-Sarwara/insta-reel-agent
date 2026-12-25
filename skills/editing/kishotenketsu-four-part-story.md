---
id: 79
name: Kishotenketsu four-part story structure
slug: kishotenketsu-four-part-story
difficulty: Beginner
implementability: High
triggers:
  - kishotenketsu
  - four part story
  - ki sho ten ketsu
  - story twist structure
  - four act narrative
---

# Kishotenketsu four-part story structure (#79)

## Triggers
`kishotenketsu`, `four part story`, `ki sho ten ketsu`, `story twist structure`, `four act narrative`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `act_labels`: Optional 4-item override for act labels (defaults to Ki/Sho/Ten/Ketsu)

## Steps
1. Partition the video timeline into 4 narrative acts: **Ki** (`0–18%`, setup), **Sho** (`18–52%`, build), **Ten** (`52–76%`, twist), and **Ketsu** (`76–100%`, payoff).
2. Apply distinct visual pacing and colour contrast per act so the `Ten` twist reads immediately:
   - `Ki`: warm subtle daylight lift (`R*1.04, B*0.97`).
   - `Sho`: smooth gentle push-in zoom (`1.00 -> 1.05`).
   - `Ten`: cool-steel high-contrast S-curve (`B*1.09, R*0.92`) plus a 4-frame snap zoom (`1.09 -> 1.04`) on entry.
   - `Ketsu`: warm golden settle (`1.03 -> 1.01`).
3. Render a sleek lower safe-zone chapter badge (`x=150..930, y=1345..1455`) with a slim 4-segment progress indicator.
4. Write `kishotenketsu_beats.json` with act timings and measured RGB contrast delta between `Sho` and `Ten`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Act split: `18% / 34% / 24% / 24%`, lower safe zone (`y=1345..1455`)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `acts_count == 4`, `twist_start_sec > 0`, `beats_path` exists, `act_rgb_contrast >= 1.5`, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/C9m90V9uCYC/ (@adamwienckowski, #1 Kishotenketsu four-part story structure)
- https://www.instagram.com/reel/DCUekqESCDE/ (@adamwienckowski, #1 Story twist pacing)
