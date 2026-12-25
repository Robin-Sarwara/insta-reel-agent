---
id: 12
name: Privacy face-blur that follows the subject
slug: privacy-face-blur-tracking
difficulty: Intermediate
implementability: Medium
triggers:
  - privacy face blur
  - tracking blur
  - censor face moving
  - follow subject blur
  - identity blur
---

# Privacy face-blur that follows the subject (#12)

## Triggers
`privacy face blur`, `tracking blur`, `censor face moving`, `follow subject blur`, `identity blur`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `blur_strength`: Gaussian kernel size (odd integer, default `61`)
  - `mosaic_px`: Mosaic pixelation block size blended with blur (default `14`)
  - `margin_scale`: Ellipse safety margin multiplier around tracked region (default `1.25`)

## Steps
1. Detect faces using OpenCV `haarcascade_frontalface_default.xml` (`tracking_mode: "haar_face"`); when no human face is present, track the highest-edge-saliency privacy target in the hero cockpit/plate band (`y in [42%..76%], x in [22%..78%]`, `tracking_mode: "tracked_roi"`) with smooth temporal centroid filtering.
2. Duplicate the frame and apply strong Gaussian blur blended with mosaic pixelation.
3. Composite the blurred layer exclusively through a feathered moving elliptical mask so the surrounding frame stays razor sharp.
4. Measure the real Laplacian variance drop inside the blurred ROI (`roi_blur_ratio`).

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default blur: `ksize=61`, mosaic `14px`, margin `1.25x`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `tracked_frames >= 30`, `tracking_mode in {"haar_face","tracked_roi"}`, `roi_blur_ratio >= 1.8`.

## Source Reel Links
- https://www.instagram.com/reel/DhCxctAxIHB/ (@editionbykaush, Day 50 privacy face-blur)
