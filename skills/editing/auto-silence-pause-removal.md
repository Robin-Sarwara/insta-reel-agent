---
id: 90
name: Automatic silence/pause removal (DaVinci, CapCut, Premiere)
slug: auto-silence-pause-removal
difficulty: Beginner
implementability: High
triggers:
  - silence removal
  - remove pauses
  - cut dead air
  - jump cut silence
  - auto trim silence
  - pause removal
  - tighten pacing
---

# Automatic silence/pause removal (DaVinci, CapCut, Premiere) (#90)

## Triggers
`silence removal`, `remove pauses`, `cut dead air`, `jump cut silence`, `auto trim silence`, `pause removal`, `tighten pacing`

## Inputs
- `input_video`: Source video file with audio track (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `silence_threshold_db`: Pause detection threshold in dB (`-45..-20`, default `-32.0`)
  - `handle_ms`: Breath handle padding preserved around active speech (`60..180`, default `100`)

## Steps
1. Decode mono `22050 Hz` PCM to measure `50ms` RMS energy in dB and identify contiguous active windows above `silence_threshold_db` expanded by `handle_ms`.
2. When wall-to-wall music/tone contains `< 0.20s` silence below threshold, locate and trim the `2` lowest-energy valleys (`~0.25s` each) while keeping duration `>= max(3.6s, target_dur * 0.78)`.
3. Slice matching stereo `44100 Hz` audio chunks with `15ms` micro-crossfades and keep the exact corresponding video frames so A/V stays synchronized.
4. Record `segments_kept`, `removed_sec`, `handle_ms`, and `silence_source`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default threshold: `-32.0 dB`, `handle_ms=100`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `segments_kept >= 2`, `removed_sec >= 0.15`, `handle_ms >= 50`.

## Source Reel Links
- https://www.instagram.com/reel/C4yInejL4jD/ (@adamwienckowski, Automatic silence/pause removal)
- https://www.instagram.com/reel/C9U0QMxOkAY/ (@adamwienckowski, Rapid pause-cutting pipeline)
