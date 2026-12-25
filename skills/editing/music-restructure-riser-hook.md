---
id: 89
name: "Music restructuring: duplicate section + riser to hit the hook"
slug: music-restructure-riser-hook
difficulty: Intermediate
implementability: High
triggers:
  - music restructure
  - riser
  - hook drop
  - duplicate section
  - audio riser
  - build up drop
  - song edit
  - riser hook
---

# Music restructuring: duplicate section + riser to hit the hook (#89)

## Triggers
`music restructure`, `riser`, `hook drop`, `duplicate section`, `audio riser`, `build up drop`, `song edit`, `riser hook`

## Inputs
- `input_video`: Source video file with audio track (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `hook_sec`: Target timestamp where the drop hits (`1.5..4.5`, default `2.5`)
  - `riser_sec`: Duration of rising noise/pitch build-up before `hook_sec` (`0.8..2.0`, default `1.4`)
  - `dup_section_sec`: Length of intro bar duplicated to fill pre-drop (`0.6..1.8`, default `1.0`)

## Steps
1. Decode stereo float32 PCM (`44100 Hz`) from `input_video` via FFmpeg.
2. Duplicate the opening `dup_section_sec` bar seamlessly with `15ms` raised-cosine micro-crossfades to fill `0 .. hook_sec`, then splice the high-energy section at `hook_sec`.
3. Synthesize a rising noise sweep + exponential sine pitch riser over `[hook_sec - riser_sec, hook_sec]` (capped at `-6 dB`) and add a tight `0.25s` `55 Hz` sub-bass punch right at `hook_sec`.
4. Soft-clip/normalize peak to `0.88` and write `restructured_hook.wav`.
5. Sync visuals with a subtle anticipation zoom (`1.00 -> 1.04`) during the riser and a crisp `1.08 -> 1.00` impact pop + flash lift at `hook_sec`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default hook: `2.5s`, `riser_sec=1.4s`, `dup_section_sec=1.0s`, micro-crossfade `15ms`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `riser_applied=True`, `duplicated_section_sec >= 0.4`, `hook_sec >= 1.0`.

## Source Reel Links
- https://www.instagram.com/reel/C6zG8g6OBGn/ (@adamwienckowski, music restructuring + riser)
- https://www.instagram.com/reel/C9U0QMxOkAY/ (@adamwienckowski, hook-timed music pipeline)
