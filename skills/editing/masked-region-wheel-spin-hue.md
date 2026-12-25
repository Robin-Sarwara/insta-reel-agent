---
id: 103
name: "Masked-region animation: wheel spin & colour-wheel hue cycle"
slug: masked-region-wheel-spin-hue
difficulty: Medium
implementability: High
triggers:
  - wheel spin
  - spinning wheel
  - colour wheel
  - color wheel
  - rim hue
  - rainbow rim
  - wheel rotation
  - masked wheel
---

# Masked-region animation: wheel spin & colour-wheel hue cycle (#103)

## Triggers
`wheel spin`, `spinning wheel`, `colour wheel`, `color wheel`, `rim hue`, `rainbow rim`, `wheel rotation`, `masked wheel`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `spin_deg_per_sec`: Rotation velocity inside the masked wheel (`120..540`, default `360.0`)
  - `hue_cycle`: Enable neon rainbow hue cycling inside the wheel rim (default `True`)
  - `hue_speed_deg_per_sec`: Hue rotation speed in degrees/sec (default `140.0`)

## Steps
1. Detect a circular wheel/rim target in the lower hero vehicle band (`y=56..84%`, `x=16..84%`) using `cv2.HoughCircles` on blurred grayscale (with a dark high-edge circular cluster fallback constrained to the lower vehicle band so it never lands on sky).
2. Precompute a feathered circular mask centered at `(cx, cy)` with radius `r`.
3. Per frame on the tight ROI crop around `(cx, cy)`, rotate the rim by `t_s * spin_deg_per_sec`.
4. When `hue_cycle=True`, boost saturation, cycle HSV hue inside the wheel rim, and add a crisp `4px` cycling neon rim halo.
5. Blend the animated ROI back through the feathered circle mask and record `wheel_center`, `wheel_radius`, `spin_deg_per_sec`, `hue_cycled`, and `mean_rgb_delta`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default spin: `360 deg/s`, `hue_cycle=True`, `hue_speed_deg_per_sec=140.0`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `wheel_radius >= 35`, `spin_deg_per_sec >= 90.0`, `mean_rgb_delta >= 1.5`.

## Source Reel Links
- https://www.instagram.com/reel/DfKbbqJhNVZ/ (@sanjay_editx7, Wheel Rotation Effects Tutorial)
- https://www.instagram.com/reel/DdZKf6MhA2V/ (@sanjay_editx7, Colour Wheel Effects Tutorial)
