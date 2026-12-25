---
id: 63
name: Music Remix to exact duration with natural ending
slug: music-remix-natural-ending
difficulty: Beginner
implementability: Medium
triggers:
  - music remix
  - natural ending audio
  - exact duration music
  - beat splice ending
  - audio remix length
---

# Music Remix to exact duration with natural ending (#63)

## Triggers
`music remix`, `natural ending audio`, `exact duration music`, `beat splice ending`, `audio remix length`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `ending_tail_sec`: Resonant natural cadence tail length (default `1.5`)

## Steps
1. Decode the audio track to float32 PCM (`44.1 kHz` stereo) and detect beat positions.
2. Choose a beat-matched internal splice point joining the high-energy body directly onto the ending cadence so total duration matches `target_duration_sec` exactly.
3. Crossfade the beat seam smoothly (`60 ms` equal-power) and shape a natural resonant ending decay (gentle low-pass tail + subtle echo decay) across the final `ending_tail_sec`.
4. Write `remix_splice_plan.json` and mux the remixed audio onto the video cleanly.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default tail: `1.5s`, `60 ms` equal-power beat splice

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `natural_ending_applied == True`, `plan_path` exists, `splice_sec > 0`.

## Source Reel Links
- https://www.instagram.com/reel/Da04PWahTPZ/ (@premiere_gal, Music Remix to exact duration with natural ending)
