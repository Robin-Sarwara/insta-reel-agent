---
id: 106
name: SFX spotting & sync for transitions/VFX
slug: sfx-spotting-sync-transitions
difficulty: Easy
implementability: High
triggers:
  - sfx spotting
  - whoosh sfx
  - transition sfx
  - sound effects sync
  - shutter sfx
  - impact sfx
  - sfx sync
  - whoosh
---

# SFX spotting & sync for transitions/VFX (#106)

## Triggers
`sfx spotting`, `whoosh sfx`, `transition sfx`, `sound effects sync`, `shutter sfx`, `impact sfx`, `sfx sync`, `whoosh`

## Inputs
- `input_video`: Source video file with audio track (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `duck_db`: Music bed ducking gain during SFX hits (`-8.0..-2.0`, default `-4.5`)
  - `pre_roll_frames`: Frames before the visual cut/peak to start SFX (`1..4`, default `2`)

## Steps
1. Detect shot-change peaks (`mean_abs_diff > 18.0`, spaced `>= 0.8s`); supplement with clean `1.35s` rhythm spots if fewer than 4 cuts exist.
2. Decode stereo float32 PCM (`44100 Hz`) from `input_video`.
3. Procedurally synthesize 3 crisp stereo SFX cues (`whoosh`, `shutter_click`, `bass_impact`) and alternate them across spotted timestamps starting `pre_roll_frames` before each visual hit.
4. Smoothly duck the music bed by `duck_db` during SFX attack windows, peak-normalize to `0.88`, and save `sfx_spotted.wav`.
5. Pair every spotted hit with a snappy 5-frame physical zoom punch (`1.00 -> 1.045 -> 1.00`) + brief brightness shimmer so audio and visuals lock together.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default duck: `-4.5 dB`, `pre_roll_frames=2`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `sfx_events_spotted >= 3` and `len(sfx_types) >= 2`.

## Source Reel Links
- https://www.instagram.com/reel/DgxZW66RhMS/ (@sanjay_editx7, Slides Frames Transition + whoosh SFX)
- https://www.instagram.com/reel/Deb-UVLhvIp/ (@sanjay_editx7, Explosion Effects + SFX)
- https://www.instagram.com/reel/Ddod8enB58G/ (@sanjay_editx7, Broken Glass + SFX)
