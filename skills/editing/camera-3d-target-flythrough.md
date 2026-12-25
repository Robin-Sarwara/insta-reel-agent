---
id: 73
name: After Effects 3D camera target-layer fly-through
slug: camera-3d-target-flythrough
difficulty: Intermediate
implementability: Medium
triggers:
  - 3d camera flythrough
  - target layer flythrough
  - z depth photo corridor
  - 3d parallax flythrough
  - after effects 3d camera
---

# After Effects 3D camera target-layer fly-through (#73)

## Triggers
`3d camera flythrough`, `target layer flythrough`, `z depth photo corridor`, `3d parallax flythrough`, `after effects 3d camera`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `layer_count`: Number of Z-staggered framed photo panels (`4..6`, default `5`)

## Steps
1. Extract `layer_count` distinct key shots across the clip and mount each as a sleek rounded glass panel in staggered virtual `(X, Y, Z)` depth along a rich ambient bokeh corridor.
2. Animate a smooth virtual perspective camera flying forward through Z-space (`cv2.getPerspectiveTransform`) with gentle banking roll/drift and real depth-of-field blur proportional to focal distance.
3. Land smoothly onto the final full-screen hero shot.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default: `5` Z-depth panels, DoF blur enabled

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `layer_count >= 4`, `camera_travel_z > 0`, `dof_blur_applied == True`, `mean_rgb_delta >= 8.0`.

## Source Reel Links
- https://www.instagram.com/reel/DNjWsMcN8mq/ (@premiere_gal, After Effects 3D camera target-layer fly-through)
