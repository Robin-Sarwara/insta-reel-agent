---
id: 3
name: Beat-sync editing and rapid montage
slug: beat-sync-montage
difficulty: Beginner
implementability: High
triggers:
  - beat
  - beat-sync
  - beatsync
  - montage
  - rapid
  - fast cuts
  - rhythm
  - music sync
  - drop
  - hype
---

# Beat-sync editing and rapid montage (#3)

## Triggers
`beat`, `beat-sync`, `montage`, `rapid`, `fast cuts`, `rhythm`, `music sync`, `drop`, `hype`

## Inputs
- `input_video`: Source video file with audio track (normalized to `1080x1920 @ 30fps`)
- `target_duration_sec`: Desired montage length in seconds (default `8.0s`)
- `params`:
  - `min_shot_sec` (default `0.20`)
  - `max_shot_sec` (default `0.45`)
  - `rotation_deg` (default `2.5`)
  - `zoom_end` (default `1.07`)
  - `motion_blend_frames` (default `2`)

## Steps
1. Extract mono WAV audio from the input video and detect beat/onset timestamps using `pro_effects.detect_audio_beats`. Fall back to a deterministic `0.35s` beat grid if the audio is too quiet or percussive hits are sparse.
2. Convert beat timestamps into cut intervals clamped between `0.20s` and `0.45s` covering `target_duration_sec`.
3. Slice distinct temporal windows across the source video so consecutive cuts show varied motion/angles.
4. For each shot, apply a subtle push-in scale (`1.00 -> 1.07`) and alternating tilt (`±2.5°`) with cubic interpolation and reflect border padding.
5. Blend the first 2 frames at cut boundaries with the previous shot's last frame to create lightweight motion-blur smoothness.
6. Mux the trimmed original audio track with gentle fade-in/out to prevent clicks.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Shot interval: `0.20s–0.45s`
- Push-in scale: `1.00 -> 1.07`
- Alternating rotation: `±2.5°`
- Cut blend: `2` frames

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `beat_cuts_count >= 4`.

## Source Reel Links
- https://www.instagram.com/reel/DgDT6yiznSl/ (22 Nov 2026 — beat-sync montage with cutout/stroke)
- https://www.instagram.com/reel/DfJmUolRuLU/ (31 Oct 2026 — beat-sync 0.1s montage + mask reveal)
- https://www.instagram.com/reel/De3gV58xZpn/ (23 Oct 2026 — beat-sync montage + mask reveal)
- https://www.instagram.com/reel/Dei1FyQxo-o/ (15 Oct 2026 — beat-sync montage + mask reveal)
- https://www.instagram.com/reel/DeJTWDtxHLv/ (6 Oct 2026 — beat-sync montage)
- https://www.instagram.com/reel/DdV0PFVx6QR/ (16 Sep 2026 — Ganpati beat-sync panel edit)
