---
id: 119
name: Gesture-matched transition system
slug: gesture-matched-transition-system
difficulty: Intermediate
implementability: High
triggers:
  - gesture transition
  - brightness swipe
  - finger circle wipe
  - match action cut
  - swipe down transition
  - iris wipe
---

# Gesture-matched transition system (#119)

## Triggers
`gesture transition`, `brightness swipe`, `finger circle wipe`, `match action cut`, `swipe down transition`, `iris wipe`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `params`:
  - `transition_modes`: Ordered list of gesture transitions (default `["brightness_swipe_down", "finger_circle_wipe", "match_action_whip"]`)
  - `transition_frames`: Frames spanned per gesture transition (`12..22`, default `16`)

## Steps
1. Detect shot cuts (or partition evenly into `len(transition_modes) + 1` visual chapters across `target_duration_sec` when cuts are sparse).
2. Apply the rotating gesture transition across each cut boundary:
   - `brightness_swipe_down`: downward-sweeping feathered exposure-dim curtain + soft vertical light bar revealing the next angle.
   - `finger_circle_wipe`: radial circular iris wipe expanding smoothly from the hero center with a feathered edge.
   - `match_action_whip`: peak-velocity horizontal directional blur smear + fast mid-peak crossfade.
3. Measure `mean_rgb_delta` across transition windows and record `gesture_transitions` and `transition_modes`.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Default modes: `brightness_swipe_down`, `finger_circle_wipe`, `match_action_whip`; `transition_frames=16`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames.
- Skill-specific: `gesture_transitions >= 2` and `len(transition_modes) >= 2`.

## Source Reel Links
- https://www.instagram.com/reel/DehBnWis4a7/ (@stevenwommack, Finger-circle city transition)
- https://www.instagram.com/reel/DXkhOQpjpDw/ (@kevinwinnik, Brightness swipe-down transition)
- https://www.instagram.com/reel/DdkLqfyPx--/ (@kevinwinnik, Seamless GRWM match-action)
