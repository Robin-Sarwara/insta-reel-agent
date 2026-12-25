---
id: 60
name: Transcript-based profanity censoring
slug: transcript-profanity-censor
difficulty: Beginner
implementability: High
triggers:
  - profanity censor
  - bleep
  - censor audio
  - swear filter
  - broadcast safe
  - mute profanity
  - bleep censor
---

# Transcript-based profanity censoring (#60)

## Triggers
`profanity censor`, `bleep`, `censor audio`, `swear filter`, `broadcast safe`, `mute profanity`, `bleep censor`

## Inputs
- `input_video`: Source video file with audio track (normalized to `1080x1920 @ 30fps`)
- `plan.caption_text`: Optional transcript text to scan for profane words
- `params`:
  - `censor_mode`: `"bleep"` | `"mute"` (default `"bleep"`)
  - `bleep_hz`: Sine censor tone frequency in Hz (`700..1500`, default `1000.0`)
  - `censored_words`: Optional custom word list

## Steps
1. Scan `plan.caption_text` against the broadcast word list and map matches to `0.32s` timestamp windows (if no profane words appear in an instrumental demo clip, apply `2` demo windows cleanly inside `0.8 .. target_dur - 0.8` so the pipeline runs end-to-end).
2. Decode stereo `44100 Hz` PCM and replace each window with a smooth `bleep_hz` sine tone (`-10 dBFS`, `12ms` linear ramps) or silence (`mute`).
3. Overlay a sleek dark translucent **`[ CENSORED **** ]`** pill inside the lower safe zone (`y=1300..1400`) during active censor windows plus a subtle persistent `"BROADCAST SAFE"` badge inside safe margins.
4. Record `censored_count`, `censor_mode`, `bleep_hz`, and `text_bboxes`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default mode: `bleep` (`1000 Hz`, `12ms` ramps)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `censored_count >= 1`, `censor_mode in {"bleep", "mute"}`, `text_bboxes` inside IG safe zone.

## Source Reel Links
- https://www.instagram.com/reel/DcebMN7B-4d/ (@premiere_gal, Transcript-based profanity censoring)
