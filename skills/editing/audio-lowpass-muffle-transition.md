---
id: 36
name: "Audio design: low-pass muffle and voiceover workflow"
slug: audio-lowpass-muffle-transition
difficulty: Intermediate
implementability: High
triggers:
  - low pass
  - lowpass
  - muffle
  - muffled audio
  - underwater audio
  - audio transition
  - muddy audio
  - voiceover muffle
---

# Audio design: low-pass muffle and voiceover workflow (#36)

## Triggers
`low pass`, `lowpass`, `muffle`, `muffled audio`, `underwater audio`, `audio transition`, `muddy audio`, `voiceover muffle`

## Inputs
- `input_video`: Source video file with audio track (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `cutoff_hz`: Low-pass cutoff frequency in Hz (`300..1200`, default `650.0`)
  - `muffle_sec`: Opening muffled intro duration before sweeping clear (`0.8..4.0`, default `2.2`)
  - `reverb_wet`: Subtle atmospheric echo wet level (`0.0..0.5`, default `0.22`)

## Steps
1. Run FFmpeg `filter_complex` to split audio into Segment A (`0 .. muffle_sec + 0.18s`) through `lowpass=f=<cutoff_hz>:poles=2` + subtle `aecho` ambiance, and Segment B (`muffle_sec .. end`) dry and full-range.
2. Join Segment A and Segment B with a triangular `acrossfade=d=0.18` so the muffled underwater intro opens cleanly into crisp clarity with zero clicks.
3. Pair visually with a gentle POV Gaussian blur (`sigma 7 -> 0` ramping open over the last `0.4s` before `muffle_sec`), slight darkening (`0.84 -> 1.00`), and soft radial vignette that clears right on the audio drop.
4. Mux the processed audio WAV with the processed video stream into `1080x1920 @ 30fps` H.264/AAC.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default cutoff: `650 Hz`, 2-pole lowpass, `0.18s` crossfade, `muffle_sec=2.2s`, `reverb_wet=0.22`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `sweep_applied=True`, `200 <= cutoff_hz <= 1500`, `muffle_sec >= 0.8`.

## Source Reel Links
- https://www.instagram.com/reel/DeZf-5boC3Y/ (@justinodisho, muffled audio effects)
- https://www.instagram.com/reel/DRcf873kWX0/ (@justinodisho, low pass muddy audio transition)
- https://www.instagram.com/reel/DAmGGDAydcs/ (@adamwienckowski, muffled audio low-pass)
- https://www.instagram.com/reel/DMGaxe3N42j/ (@premiere_gal, zoning-out lowpass + reverb)
