---
id: 126
name: Final polish and QC pass
slug: final-polish-qc-pass
difficulty: Beginner
implementability: High
triggers:
  - polish
  - qc
  - quality
  - loudness
  - loudnorm
  - export
  - cover
  - finish
  - finalize
  - mastering
---

# Final polish and QC pass (#126)

## Triggers
`polish`, `qc`, `quality`, `loudness`, `loudnorm`, `export`, `cover`, `finish`, `finalize`, `mastering`

## Inputs
- `input_video`: Finished or intermediate Reel MP4
- `params`:
  - `target_lufs` (default `-14.0`)
  - `true_peak_db` (default `-1.5`)
  - `lra` (default `11.0`)

## Steps
1. Normalize integrated audio loudness toward social target (`-14 LUFS`, `-1.5 dBTP` true peak, `LRA 11`) via FFmpeg `loudnorm`.
2. Enforce exact Instagram Reels export spec: `1080x1920`, `30fps`, `libx264` High Profile (`yuv420p`), `aac 160k`, `-movflags +faststart`.
3. Measure output integrated loudness (`input_i` from `ebur128` / `loudnorm` pass report) and confirm no audio clipping or silence.
4. Scan candidate frames across `[15%, 35%, 55%, 75%]` and extract the sharpest, brightest non-black frame as `cover.png`.
5. Save `qc_report.json` with resolution, duration, loudness, file size, and cover metadata.

## Settings
- Target loudness: `-14 LUFS` (accepted post-normalization band `-20..-10 LUFS`)
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 19 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Safe margins audited: `~10%` sides (`x in [100, 980]`), above bottom UI (`y <= 1560`)

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames, safe zones.
- Skill-specific: `cover_path` exists and is non-black + `integrated_lufs` measured within `-20..-10 LUFS`.

## Source Reel Links
- https://www.instagram.com/reel/DSfTjJIEp2w/ (@piyali.89, 2025-12-20, 221,598 plays — CapCut polish/effects workflow raw to edited)
