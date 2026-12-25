---
id: 74
name: Distant PA / airport speaker voice chain
slug: distant-pa-speaker-voice-chain
difficulty: Intermediate
implementability: High
triggers:
  - pa speaker
  - airport speaker
  - intercom voice
  - loudspeaker
  - distant speaker
  - announcement audio
  - megaphone
---

# Distant PA / airport speaker voice chain (#74)

## Triggers
`pa speaker`, `airport speaker`, `intercom voice`, `loudspeaker`, `distant speaker`, `announcement audio`, `megaphone`

## Inputs
- `input_video`: Source video file with audio track (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `highpass_hz`: Band-limiting low cut (`250..600`, default `380.0`)
  - `lowpass_hz`: Band-limiting high cut (`2200..4200`, default `3200.0`)
  - `reverb_wet`: Terminal echo depth (`0.2..0.6`, default `0.38`)

## Steps
1. Process audio via FFmpeg into `pa_speaker_audio.wav` using `highpass`, `lowpass`, midrange megaphone peak (`1800 Hz +7 dB`), `acompressor`, 3-tap terminal `aecho`, and `alimiter`.
2. Apply a matching cool terminal/stadium steel visual grade, soft vignette, and faint horizontal speaker-grid scan texture.
3. Mux processed audio and video cleanly and record `highpass_hz`, `lowpass_hz`, `reverb_taps`, and `pa_chain_applied=True`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default chain: `380–3200 Hz`, `1.8 kHz +7 dB`, 3-tap `aecho`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `pa_chain_applied=True`, `lowpass_hz <= 4500.0`, `reverb_taps >= 2`.

## Source Reel Links
- https://www.instagram.com/reel/DM0QeTXtTAA/ (@premiere_gal, Distant PA / airport speaker voice chain)
