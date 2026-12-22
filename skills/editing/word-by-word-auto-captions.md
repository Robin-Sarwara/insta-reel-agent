---
id: 37
name: Word-by-word auto captions
slug: word-by-word-auto-captions
difficulty: Beginner
implementability: High
triggers:
  - caption
  - captions
  - subtitle
  - subtitles
  - word by word
  - auto captions
  - karaoke
  - lyrics
  - transcript
---

# Word-by-word auto captions (#37)

## Triggers
`caption`, `captions`, `subtitle`, `subtitles`, `word by word`, `auto captions`, `karaoke`, `lyrics`, `transcript`

## Inputs
- `input_video`: Source video file (normalized to `1080x1920 @ 30fps`)
- `caption_text`: Optional explicit caption/script text when clip is instrumental or user provides text
- `params`:
  - `highlight_color_hex` (default `"#FFD54F"`)
  - `max_words_per_chunk` (default `5`)
  - `try_transcribe` (default `true`)

## Steps
1. Extract mono 16kHz audio and, when `try_transcribe=true` and `caption_text` is empty, attempt Gemini speech/lyric transcription.
2. If the clip is instrumental or returns no speech, fall back cleanly to `caption_text` (or punchy default Reel copy) so rendering never fails on music-only videos.
3. Align word timestamps using Meta MMS-300M forced alignment when spoken words match audio; otherwise distribute smooth paced word timings across the clip duration.
4. Chunk words (`<= 5` words per pill) and render crisp translucent dark-pill word-by-word highlighted overlays (`#FFD54F` active word, white inactive words, dark stroke) strictly inside the Instagram bottom safe zone (`x in [120, 960]`, `y in [1180, 1500]`).
5. Record `word_count`, `caption_source`, and exact `caption_bboxes` for validation.

## Settings
- Output: `1080x1920`, `30fps`, `libx264` (`-preset fast -crf 20 -pix_fmt yuv420p`), `aac 160k`, `+faststart`
- Active word colour: `#FFD54F`
- Safe zone bounds: `x0 >= 120`, `x1 <= 960`, `y0 >= 1180`, `y1 <= 1500`

## Validation Checklist
- Universal: file exists (`> 10 KB`), `1080x1920` 9:16, duration `3.0–90.0s`, audio present & non-silent, no sustained black frames, safe zones.
- Skill-specific: `word_count >= 3` and `caption_bboxes` non-empty & inside safe zone bounds.

## Source Reel Links
- Pending Justin report read (Phase 2); implemented with standard practice (reusing `comic_story._render_subtitle_chunk_rgba` and `audio._force_align_words_mms_onnx`).
