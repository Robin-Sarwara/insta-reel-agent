---
id: 26
name: Procedural transition library
slug: procedural-transitions
difficulty: Intermediate
implementability: High
triggers:
  - transition
  - transitions
  - whip pan
  - zoom blur
  - glitch cut
  - flash
  - wipe
  - dissolve
  - cross dissolve
  - diagonal wipe
---

# Procedural transition library (#26)

## Triggers
`transition`, `transitions`, `whip pan`, `zoom blur`, `glitch cut`, `flash`, `wipe`, `dissolve`, `diagonal wipe`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `target_duration_sec`: Desired duration in seconds (default `8.0s`)
- `params`:
  - `transitions`: list from `["whip_pan", "zoom_blur", "glitch_cut", "flash_white", "diagonal_wipe", "cross_dissolve"]` (default `["whip_pan", "glitch_cut", "flash_white"]`)
  - `transition_sec`: Overlap duration per transition (default `0.35`)

## Steps
1. Partition the source video into 4 distinct non-contiguous temporal segments covering `target_duration_sec`.
2. Join each adjacent segment pair across a `0.35s` overlap using procedural OpenCV/NumPy transitions:
   - `whip_pan`: horizontal slide + directional motion blur
   - `zoom_blur`: outgoing scale push + Gaussian blur dissolve into incoming scale settle
   - `glitch_cut`: horizontal scan-slice displacement + RGB chromatic channel split
   - `flash_white`: bright white bloom peak at midpoint cut
   - `diagonal_wipe`: rotating diagonal soft wipe mask
   - `cross_dissolve`: smooth alpha blend
3. Record exact `transition_count` and transition names used in metadata.
4. Encode cleanly with synced audio.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default overlap: `0.35s` (`10–11` frames at 30fps)
- Segments: `4` (`3` procedural transitions)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `transition_count >= 2`.

## Source Reel Links
- https://www.instagram.com/reel/De9jFceoJQb/ (26 Oct 2026 — @justinodisho clock wipe transition, 61K plays)
- https://www.instagram.com/reel/DVZP70OEo0L/ (2 Mar 2026 — @justinodisho dissolve variants & blur dissolve, 37K plays)
- https://www.instagram.com/reel/DTI71MAiUsK/ (5 Jan 2026 — @justinodisho VHS damage transition, 24K plays)
- https://www.instagram.com/reel/DS3IMuLkkee/ (29 Dec 2025 — @justinodisho 90s/2000s flash impact transition, 19K plays)
- https://www.instagram.com/reel/DcbXT9xoCxZ/ (24 Aug 2026 — @justinodisho transition-as-effect, 25K plays)
