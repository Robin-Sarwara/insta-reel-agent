---
id: 101
name: Scan / outline tracing (body lining, flood scan, holoscan)
slug: scan-outline-tracing-holoscan
difficulty: Easy
implementability: High
triggers:
  - holoscan
  - body lining
  - flood scan
  - outline trace
  - neon outline
  - hud scan
  - scanline trace
  - cyber scan
---

# Scan / outline tracing (body lining, flood scan, holoscan) (#101)

## Triggers
`holoscan`, `body lining`, `flood scan`, `outline trace`, `neon outline`, `hud scan`, `scanline trace`, `cyber scan`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `scan_color_bgr`: Outline glow color in BGR (default `[255, 220, 40]` cyan-ice)
  - `sweep_cycles`: Number of top-to-bottom scan passes (`1..3`, default `2`)
  - `line_thickness`: Morphological dilation kernel size for neon edges (`2..4`, default `3`)

## Steps
1. Detect crisp Canny body/subject edges on gently blurred luminance and dilate by `line_thickness`.
2. Animate a linear top-to-bottom scanline `scan_y` across `sweep_cycles` passes.
3. Build a `180px` glowing wake mask behind `scan_y` plus a sharp horizontal HUD laser beam line with soft outer bloom.
4. Subtly dim the underlying footage (`0.76×`) inside the active scan wake and screen-blend the cyan glowing outlines + laser beam so body contours trace cleanly across the frame.
5. Record `scan_sweeps`, `edge_pixels_pct`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default color: cyan `[255, 220, 40]` BGR, `sweep_cycles=2`, `line_thickness=3`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `scan_sweeps >= 1` and `mean_rgb_delta >= 2.5`.

## Source Reel Links
- https://www.instagram.com/reel/Dfr_GwcR8Mx/ (@sanjay_editx7, Body Lining Effects)
- https://www.instagram.com/reel/DdeUnd4h_Zr/ (@sanjay_editx7, Body Scaning Effects)
- https://www.instagram.com/reel/DcqoZ1mRDfF/ (@sanjay_editx7, HoloScan Effects)
