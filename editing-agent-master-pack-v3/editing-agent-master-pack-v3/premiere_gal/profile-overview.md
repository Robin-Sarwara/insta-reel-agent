# @premiere_gal — profile overview (latest 100 posts/Reels)

## Stats (as returned)
- Kelsey Brannan / "Kelsey (Premiere Gal)", creator account, public, not verified in returned data.
- 36,330 followers, 1,032 following, 566 posts.
- Bio promotes the Gal Toolkit MAX plugin for Premiere/After Effects and a 600k-subscriber YouTube channel. Bio links: toolkit, editing keyboard, YouTube, course waitlist.
- Sample analysed: latest 100 own public posts/Reels merged chronologically, 2025-04-24 to 2026-12-09 — 95 Reels, 4 carousels, 1 image. Tagged/collab posts authored by other accounts and story-highlight items returned by the API were excluded, as they are not her posts.

## Classification counts
- Tutorial: 45
- Showcase: 18
- Other (course/product/event promotion, personal, discussion, meme/history): 37

## Posting pattern
- Reel-first: feed posts/carousels are rare in this window (5 of 100) and mostly personal/course/thumbnail-workflow, while Reels carry all teaching.
- Roughly 3–9 posts/month across the window, with bursts around Adobe MAX (Oct–Nov), course enrolment (Sep 2026: repeated course-ad variants with different slapstick hooks), and product launches.
- Content pillars in this window: (1) new Adobe/Premiere features (Color Mode, Generative Media Tool, Effects panel, Film Impact), (2) AI tools (Artlist toolkit/models, Higgsfield, AutoEdit/Claude, Eddie, OpusClip), (3) her own products (Gal Toolkit MAX, keyboard covers, course), (4) audio-effects combos, (5) Photoshop generative-fill for thumbnails.
- Notably, despite the profile's captions/text-based-editing reputation, this latest-100 window contains almost no dedicated caption-styling teaching: text-based editing appears as transcript profanity censoring, AI rough cuts, and mobile animated captions. Older posts (outside sample) carried the keyboard-shortcut carousels.
- Many "tutorials" are sponsored feature demos or teasers: the Reel shows one feature/technique, then a comment keyword DMs the full YouTube tutorial. Depth varies — audio chains and the jump-cut/retro recipes are genuinely step-by-step; toolkit/course posts are showcases.

## Performance patterns (public metrics only)
- Median Reel: 5,245 plays; median post: 130.5 likes, 34 comments. Means are inflated by outliers (mean plays ~67,862).
- Tutorials outperform: median plays tutorial ~7,334 vs showcase ~4,945 vs other ~4,726.
- Biggest play counts: object-mask Color Mode exposure fix (2026-07-28, 2,128,975 plays), Firefly Generate Video product mockup (2025-04-24, 1,878,674), voice-guided Generate Sound Effect (2026-10-07, 801,470), day-to-night generative shot (2026-10-22, 530,592), Krotos video-to-sound (2026-07-30, 286,009). Pattern: a single magical AI/feature transformation with a clear before/after.
- Most likes: After Effects 3D camera script (1,887), Film Impact native in Premiere (1,300), Generate Sound Effect (1,291), zoning-out audio (1,107), Photoshop camera-angle change (1,098), object-mask colour (1,096). Practical, saveable how-tos earn likes; comment counts are heavily driven by keyword CTAs (e.g. 1,345 comments on the camera-script Reel, 705 on Film Impact), so comments measure funnel mechanics more than discussion.
- Course-ad variants and personal/event posts sit at the low end (typically 2k–6k plays).

## Hooks, captions, hashtags
- Hook formula: problem or magic first ("wish you'd captured one more shot?", "I made the noise, Premiere made the sound effect" — paraphrased), face-to-camera in studio with neon sign, screen recording proof, comment-keyword CTA.
- 90 of 100 captions contain a comment-keyword CTA ("Comment X and I'll DM…") — the dominant conversion mechanic for YouTube tutorials, toolkit, course and sponsor links.
- Captions are short, benefit-led, often disclose partnership (#adobepartner, #ad, "not sponsored" when relevant), and end with 2–5 hashtags.
- Top hashtags: #videoediting (54), #premiere (26), #premierepro (14), #adobemax (11), #artlistcreator (10), #sound (7), #adobepartner (5), #aftereffects (5).
- Recurring on-screen style: word-by-word animated captions on talking-head Reels, bold title cards for numbered tips, before/after splits for colour/AI demos.

## Limitations
- Dates are as returned by the API (post rows carried no separate user-local field).
- Media-understanding was fetched for all 95 videos; 18 had no transcript returned and several had no on-screen text/narrative summary (flagged per post in `reels_index.json`). For those, classification relied on caption + stored summary/on-screen text. Empty fields do not prove the video lacks speech/text.
- Carousels/image (5) have no media-understanding; only captions were available, so carousel slide content (e.g. thumbnail sketch vs final) is summarised from caption only.
- Product claims (library sizes, generation limits, processing times, model names/versions) are as stated in the Reels at posting time and were not independently verified.
- No saves/shares/reach data is available for another account's posts; performance analysis uses likes/comments/play_count only.
