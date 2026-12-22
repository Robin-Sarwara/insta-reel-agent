# @stevenwommack — profile overview (latest 100 posts)

## Stats (as returned 2026-12-22)
- Steven Wommack, verified creator account; bio positions the account as mobile video editing tips and tricks.
- 6,839,350 followers, 2,488 following, 1,343 posts (profile read; the brief said 1,342 — one new post landed the same day).
- Sample: latest 100 public posts/Reels, 2026-10-09 to 2026-12-22 (returned dates), 98 videos + 2 carousels. Stories and other authors returned by the API were excluded; see reels_index.json method note.

## Classification
- **Tutorial: 88** · Showcase: 7 · Other: 5 (2 compilation pointers to earlier tutorials, ManyChat follow-gate, brand-deal advice, smart-glasses product post).
- This is overwhelmingly a tutorial factory: nearly every post teaches one named trend effect, usually crediting the originator ("like the amazing @…" style credit appears in ~62 of 100 captions).

## Posting pattern
- ~100 posts in ~75 days (≈1.3/day), active on 66 distinct days, up to 7 posts on the biggest day (2026-11-18, the photo-booth editor push).
- Heavy reposting of the same tutorial in near-identical variants: photo-booth editor ×7, pinch-zoom text ×3, 2026 recap frame-in-frame ×2, spatial-scene wiggle ×2, story-carousel template ×2, freeze carousel ×2. Variant posts often have tiny metrics (e.g. 29–339 likes) vs the main version — consistent with trial/alternate-audience posting, though the API does not label them as such.
- Format is rigid: hook frame showing the finished effect with "HOW TO DO THIS…" on-screen text, reaction to the original, Shot 1 / Shot 2 filming, screen-recorded edit, final playback. Voiceover is duplicated/looped in many Reels (transcripts repeat), suggesting the tutorial plays twice for watch time.

## Performance patterns (public metrics only; likes/plays missing on 35 of 100)
- Median tutorial: ~1.43M plays, ~27k likes (of those reporting). Median comments 140 overall, but comment-gated posts explode comments (up to 34,530 on the drift-car prompt post; several 8k+).
- Top tutorial by plays: camera-tracking workout (8.90M plays, 230k likes — also top likes), then pinch-zoom text (7.15M), head-locked text-message walking montage (7.08M), spatial-scene wiggle (6.57M), AI motion-transfer dance (4.72M), freeze carousel (4.38M), card-swipe reveal (4.12M).
- The single biggest post is a showcase comedy clip (19.5M plays), and showcase median plays (2.30M) beat tutorials — but tutorials drive the saves/comments/follows engine via prompt gating.
- Practical phone-only CapCut/Edits tricks (tracking, pinch text, match cuts) outperform AI-generation tutorials on plays; AI posts win on comments because the prompt is gated.

## Hooks, captions, hashtags, CTAs
- Caption formula: "Here is a tutorial on how you can create this [super creative/trending] X like the amazing @originator" + phone-only reassurance ("all you need is your phone" in ~20 captions) + encouragement to create.
- Comment-keyword CTA in 24 of 100 captions (anime, Kling, throw, kiss, dish, splash, arrow, basketball, fly, popcorn, glasses, birthday, dog, mix, raven, car, Christmas/last Christmas…): the prompt/link is DM'd via automation, which also explains the ManyChat/brand-deal posts.
- Hashtags are rare (18 of 100 posts) and mostly trend tags (#christmas/#photobooth/#trend ×7, #2026recap ×3); discovery is clearly not hashtag-led.
- App/tool mentions in captions: Higgsfield 17, Crsel 13, Instagram Edits 10–11, Artlist 6, Dreamina 4, InVideo 3, CapCut only 2 in captions (but CapCut is the editor shown in most phone tutorials — it is simply not named in captions).

## Content mix / skill sources
- Two engines: (1) phone-native CapCut/Edits match-cut and overlay tricks; (2) AI generation (motion-transfer templates, reference-image scenes, prompt-compiled anime) plus template-app carousels (Crsel).
- Recurring cast: himself, his partner, and his dog as the default character in AI recreations — a recognisable signature that makes template content feel personal.
- See skills.md: 37 distinct skills (12 NEW vs existing library, 25 OVERLAP), each citing all source Reels.

## Limitations
- Likes and play counts are absent (null) for 35 videos — likely hidden/sponsored/trial variants; medians use reporting posts only. No saves/shares/reach are available for another account's posts.
- Media-understanding returned for all 98 videos; 5 had no transcript (showcase/music clips) but all had on-screen text and narrative summaries. A few transcripts truncate mid-procedure (drop-scroll, multi-jump flash, keeper montage, playlist wall) — flagged in skills.md.
- Many AI prompts are comment-gated and were not in the Reels; prompt text is not reconstructed or invented.
- Post rows carried no user_local timestamp; dates/times are the API's returned created_at values.
