---
id: 75
name: Monster / demon voice chain
slug: monster-demon-voice-chain
difficulty: Intermediate
implementability: High
triggers:
  - monster voice
  - demon voice
  - deep pitch voice
  - villain voice
  - flanger voice
  - pitch shift down
  - horror voice
---

# Monster / demon voice chain (#75)

## Triggers
`monster voice`, `demon voice`, `deep pitch voice`, `villain voice`, `flanger voice`, `pitch shift down`, `horror voice`

## Inputs
- `input_video`: Source video file with audio track (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `pitch_semitones`: Downward pitch shift in semitones (`-9.0..-4.0`, default `-6.0`)
  - `limiter_ceiling`: Hearing-safety hard limiter ceiling (`0.75..0.92`, default `0.85`)

## Steps
1. Compute pitch ratio `r = 2^(semitones / 12)` and inverse tempo `1 / r` so duration stays locked while vocal pitch drops deeply.
2. Run FFmpeg `asetrate`, `aresample=44100`, `atempo`, `aflanger` ("hell's chorus"), gain boost, and `alimiter` into `monster_voice.wav`.
3. Apply a dark moody crimson/obsidian villain contrast grade (`rgb_delta >= 3.0`, keeping luma well above black thresholds).
4. Record `pitch_semitones`, `flanger_applied=True`, `limiter_ceiling`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default shift: `-6.0` semitones, `limiter_ceiling=0.85`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `pitch_semitones <= -4.0`, `flanger_applied=True`, `limiter_ceiling <= 0.95`.

## Source Reel Links
- https://www.instagram.com/reel/DMgHvyItk1j/ (@premiere_gal, Monster / demon voice chain)
