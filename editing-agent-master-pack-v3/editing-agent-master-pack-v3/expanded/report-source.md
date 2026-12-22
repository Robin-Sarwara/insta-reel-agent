# 100+ Editing Skills — Expanded Report

**Prepared for:** Godss
**Date of analysis:** 22 December 2026
**Library size after this expansion:** **113 distinct skill groups** (42 existing + 71 new)
**New profiles analysed:** @stevenwommack, @premiere_gal, @adamwienckowski, @sanjay_editx7, @rajxeditx_04 — latest 100 public posts each, 500 posts total

---

## Executive summary

The existing library had 42 skill groups: 25 CapCut skills from @editionbykaush and 17 Premiere Pro / After Effects groups from @justinodisho. This expansion analysed five more profiles to push the library past 100 genuinely distinct skills for the user's AI agent.

**Result: 71 new distinct skill groups, for a total library of 113.** Of the new groups, 60 are editing / post-production / production techniques and 11 are story, hook and scripting strategy skills (mainly from @adamwienckowski, whose latest 100 posts pivot from DaVinci tutorials to creator education and narrated stories). Counting editing/post-production only, the library is 102 groups — still above 100.

Counting rules, applied honestly: a skill counts once even if several profiles teach it; variants count only where method or settings genuinely differ; overlapping techniques are listed as upgrades, not new skills. One cross-profile merge was made: @stevenwommack's AI frame-anchored continuation and @premiere_gal's AI first/last-frame bridge are counted as a single skill with two methods.

### Per-profile results

| Profile | Posts analysed | Tutorials | New skills | Overlaps/upgrades | Main contribution |
|---|---:|---:|---:|---:|---|
| @stevenwommack | 100 | 88 | 11 (+1 shared) | 25 | Phone transitions, in-camera tricks, AI video prompting |
| @premiere_gal | 100 | 45 | 24 (+1 shared) | 19 | Premiere/AI feature workflows, audio chains, generative tools |
| @adamwienckowski | 100 | 48 | 18 | 10 | Story structure, hooks, scripting, silence/noise removal |
| @sanjay_editx7 | 100 | 100 | 10 | 25 | Trending CapCut effect recipes with exact settings |
| @rajxeditx_04 | 100 | 92 | 7 | 23 | Cutout/preset effect system, text-orbit and matte tricks |
| **Total** | **500** | **373** | **71 counted** | **102** | |

### Top implementable new skills for the agent (High rating)

Transcript profanity censoring; distant-PA and monster voice chains; automatic silence removal; music restructuring and Music Remix; infinite-echo trail; boomerang loop; masked-region wheel animation; scan/outline tracing; particle VFX overlays; stop-motion interval deletion; marker alignment montage; alternating-scene flicker; replace-media slot cloning; annular text orbit; hand-drawn stroke matte; project-panel sorting; alpha fake-PNG removal; SFX spotting/sync; script/hook QA rubrics (BENS, clarity test, Topic-Concept-Idea).

**How to read skill sections:** "What the Reels showed" summarises evidence from transcripts, on-screen text and stored visual summaries, in our own words. Steps marked [standard practice] are practical additions, not attributed to the creator. Each skill carries an agent implementability rating (High = code with FFmpeg/MoviePy/OpenCV/Pillow/LLM; Medium = needs an external AI model API or segmentation; Low = GUI/human or fragile platform trick).

## Profile overviews
### @stevenwommack — Mobile transitions & AI video (CapCut phone)

#### Stats (as returned 2026-12-22)
- Steven Wommack, verified creator account; bio positions the account as mobile video editing tips and tricks.
- 6,839,350 followers, 2,488 following, 1,343 posts (profile read; the brief said 1,342 — one new post landed the same day).
- Sample: latest 100 public posts/Reels, 2026-10-09 to 2026-12-22 (returned dates), 98 videos + 2 carousels. Stories and other authors returned by the API were excluded; see reels_index.json method note.

#### Classification
- **Tutorial: 88** · Showcase: 7 · Other: 5 (2 compilation pointers to earlier tutorials, ManyChat follow-gate, brand-deal advice, smart-glasses product post).
- This is overwhelmingly a tutorial factory: nearly every post teaches one named trend effect, usually crediting the originator ("like the amazing @…" style credit appears in ~62 of 100 captions).

#### Posting pattern
- ~100 posts in ~75 days (≈1.3/day), active on 66 distinct days, up to 7 posts on the biggest day (2026-11-18, the photo-booth editor push).
- Heavy reposting of the same tutorial in near-identical variants: photo-booth editor ×7, pinch-zoom text ×3, 2026 recap frame-in-frame ×2, spatial-scene wiggle ×2, story-carousel template ×2, freeze carousel ×2. Variant posts often have tiny metrics (e.g. 29–339 likes) vs the main version — consistent with trial/alternate-audience posting, though the API does not label them as such.
- Format is rigid: hook frame showing the finished effect with "HOW TO DO THIS…" on-screen text, reaction to the original, Shot 1 / Shot 2 filming, screen-recorded edit, final playback. Voiceover is duplicated/looped in many Reels (transcripts repeat), suggesting the tutorial plays twice for watch time.

#### Performance patterns (public metrics only; likes/plays missing on 35 of 100)
- Median tutorial: ~1.43M plays, ~27k likes (of those reporting). Median comments 140 overall, but comment-gated posts explode comments (up to 34,530 on the drift-car prompt post; several 8k+).
- Top tutorial by plays: camera-tracking workout (8.90M plays, 230k likes — also top likes), then pinch-zoom text (7.15M), head-locked text-message walking montage (7.08M), spatial-scene wiggle (6.57M), AI motion-transfer dance (4.72M), freeze carousel (4.38M), card-swipe reveal (4.12M).
- The single biggest post is a showcase comedy clip (19.5M plays), and showcase median plays (2.30M) beat tutorials — but tutorials drive the saves/comments/follows engine via prompt gating.
- Practical phone-only CapCut/Edits tricks (tracking, pinch text, match cuts) outperform AI-generation tutorials on plays; AI posts win on comments because the prompt is gated.

#### Hooks, captions, hashtags, CTAs
- Caption formula: "Here is a tutorial on how you can create this [super creative/trending] X like the amazing @originator" + phone-only reassurance ("all you need is your phone" in ~20 captions) + encouragement to create.
- Comment-keyword CTA in 24 of 100 captions (anime, Kling, throw, kiss, dish, splash, arrow, basketball, fly, popcorn, glasses, birthday, dog, mix, raven, car, Christmas/last Christmas…): the prompt/link is DM'd via automation, which also explains the ManyChat/brand-deal posts.
- Hashtags are rare (18 of 100 posts) and mostly trend tags (#christmas/#photobooth/#trend ×7, #2026recap ×3); discovery is clearly not hashtag-led.
- App/tool mentions in captions: Higgsfield 17, Crsel 13, Instagram Edits 10–11, Artlist 6, Dreamina 4, InVideo 3, CapCut only 2 in captions (but CapCut is the editor shown in most phone tutorials — it is simply not named in captions).

#### Content mix / skill sources
- Two engines: (1) phone-native CapCut/Edits match-cut and overlay tricks; (2) AI generation (motion-transfer templates, reference-image scenes, prompt-compiled anime) plus template-app carousels (Crsel).
- Recurring cast: himself, his partner, and his dog as the default character in AI recreations — a recognisable signature that makes template content feel personal.
- See skills.md: 37 distinct skills (12 NEW vs existing library, 25 OVERLAP), each citing all source Reels.

#### Limitations
- Likes and play counts are absent (null) for 35 videos — likely hidden/sponsored/trial variants; medians use reporting posts only. No saves/shares/reach are available for another account's posts.
- Media-understanding returned for all 98 videos; 5 had no transcript (showcase/music clips) but all had on-screen text and narrative summaries. A few transcripts truncate mid-procedure (drop-scroll, multi-jump flash, keeper montage, playlist wall) — flagged in skills.md.
- Many AI prompts are comment-gated and were not in the Reels; prompt text is not reconstructed or invented.
- Post rows carried no user_local timestamp; dates/times are the API's returned created_at values.
### @premiere_gal — Premiere Pro, AI tools, audio & workflow

#### Stats (as returned)
- Kelsey Brannan / "Kelsey (Premiere Gal)", creator account, public, not verified in returned data.
- 36,330 followers, 1,032 following, 566 posts.
- Bio promotes the Gal Toolkit MAX plugin for Premiere/After Effects and a 600k-subscriber YouTube channel. Bio links: toolkit, editing keyboard, YouTube, course waitlist.
- Sample analysed: latest 100 own public posts/Reels merged chronologically, 2025-04-24 to 2026-12-09 — 95 Reels, 4 carousels, 1 image. Tagged/collab posts authored by other accounts and story-highlight items returned by the API were excluded, as they are not her posts.

#### Classification counts
- Tutorial: 45
- Showcase: 18
- Other (course/product/event promotion, personal, discussion, meme/history): 37

#### Posting pattern
- Reel-first: feed posts/carousels are rare in this window (5 of 100) and mostly personal/course/thumbnail-workflow, while Reels carry all teaching.
- Roughly 3–9 posts/month across the window, with bursts around Adobe MAX (Oct–Nov), course enrolment (Sep 2026: repeated course-ad variants with different slapstick hooks), and product launches.
- Content pillars in this window: (1) new Adobe/Premiere features (Color Mode, Generative Media Tool, Effects panel, Film Impact), (2) AI tools (Artlist toolkit/models, Higgsfield, AutoEdit/Claude, Eddie, OpusClip), (3) her own products (Gal Toolkit MAX, keyboard covers, course), (4) audio-effects combos, (5) Photoshop generative-fill for thumbnails.
- Notably, despite the profile's captions/text-based-editing reputation, this latest-100 window contains almost no dedicated caption-styling teaching: text-based editing appears as transcript profanity censoring, AI rough cuts, and mobile animated captions. Older posts (outside sample) carried the keyboard-shortcut carousels.
- Many "tutorials" are sponsored feature demos or teasers: the Reel shows one feature/technique, then a comment keyword DMs the full YouTube tutorial. Depth varies — audio chains and the jump-cut/retro recipes are genuinely step-by-step; toolkit/course posts are showcases.

#### Performance patterns (public metrics only)
- Median Reel: 5,245 plays; median post: 130.5 likes, 34 comments. Means are inflated by outliers (mean plays ~67,862).
- Tutorials outperform: median plays tutorial ~7,334 vs showcase ~4,945 vs other ~4,726.
- Biggest play counts: object-mask Color Mode exposure fix (2026-07-28, 2,128,975 plays), Firefly Generate Video product mockup (2025-04-24, 1,878,674), voice-guided Generate Sound Effect (2026-10-07, 801,470), day-to-night generative shot (2026-10-22, 530,592), Krotos video-to-sound (2026-07-30, 286,009). Pattern: a single magical AI/feature transformation with a clear before/after.
- Most likes: After Effects 3D camera script (1,887), Film Impact native in Premiere (1,300), Generate Sound Effect (1,291), zoning-out audio (1,107), Photoshop camera-angle change (1,098), object-mask colour (1,096). Practical, saveable how-tos earn likes; comment counts are heavily driven by keyword CTAs (e.g. 1,345 comments on the camera-script Reel, 705 on Film Impact), so comments measure funnel mechanics more than discussion.
- Course-ad variants and personal/event posts sit at the low end (typically 2k–6k plays).

#### Hooks, captions, hashtags
- Hook formula: problem or magic first ("wish you'd captured one more shot?", "I made the noise, Premiere made the sound effect" — paraphrased), face-to-camera in studio with neon sign, screen recording proof, comment-keyword CTA.
- 90 of 100 captions contain a comment-keyword CTA ("Comment X and I'll DM…") — the dominant conversion mechanic for YouTube tutorials, toolkit, course and sponsor links.
- Captions are short, benefit-led, often disclose partnership (#adobepartner, #ad, "not sponsored" when relevant), and end with 2–5 hashtags.
- Top hashtags: #videoediting (54), #premiere (26), #premierepro (14), #adobemax (11), #artlistcreator (10), #sound (7), #adobepartner (5), #aftereffects (5).
- Recurring on-screen style: word-by-word animated captions on talking-head Reels, bold title cards for numbered tips, before/after splits for colour/AI demos.

#### Limitations
- Dates are as returned by the API (post rows carried no separate user-local field).
- Media-understanding was fetched for all 95 videos; 18 had no transcript returned and several had no on-screen text/narrative summary (flagged per post in `reels_index.json`). For those, classification relied on caption + stored summary/on-screen text. Empty fields do not prove the video lacks speech/text.
- Carousels/image (5) have no media-understanding; only captions were available, so carousel slide content (e.g. thumbnail sketch vs final) is summarised from caption only.
- Product claims (library sizes, generation limits, processing times, model names/versions) are as stated in the Reels at posting time and were not independently verified.
- No saves/shares/reach data is available for another account's posts; performance analysis uses likes/comments/play_count only.
### @adamwienckowski — Story, hooks, scripting & creator systems

#### Stats (at audit, 2026-12-22)
- Adam Wienckowski, creator account, not verified. 75,748 followers, 1,777 following, 296 posts.
- Bio positioning: former volleyball player now making videos; email + latest-YouTube link; second link to 1-on-1 work site.
- Window analysed: 2024-02-08 to 2025-10-09 (latest post in window is 2025-10-09; no posts returned after that date).
- Mix: 93 Reels, 7 carousels, 0 single images. 97 authored by @adamwienckowski, 3 collab-authored items returned on the profile (2 by @itstomboyd, 1 by @gannon.meyer).
- Classification: 48 tutorial, 34 showcase (finished stories/demos), 18 other (promo/personal/opinion/recap).

#### Posting pattern
- 2024-02 to 2024-11: dense creator-education era (peak 13 posts in 2024-05), coaching/template promotion woven into tutorials (comment-keyword CTAs).
- 2024-12 to 2025-04: sparse (1-6/month), pivot begins: creator topics plus sponsored VEED/Kajabi, first narrated story hits.
- 2025-05 to 2025-10: narrated sports/business underdog stories dominate; tutorials almost disappear. Duplicate/repost testing visible: same Enhanced Games caption x3 on 2025-08-13 (2,269 / 2,393 / 13,672 plays), same world-champion story x2 on 2025-08-09 (17,379 vs 800,941 plays), Kishotenketsu and hook-psychology and Dan Mace masterclass each posted twice months apart.
- Carousels stop after 2025-03-26 in this window; format is effectively all-Reels by 2025.

#### Performance patterns
- Median Reel: 24,409 plays. Median post: 894 likes, 31.5 comments. Mean plays (359,263) is heavily skewed by outliers — median is the honest baseline.
- Tutorial median plays: 33,539. Non-tutorial median plays: 16,395. Story/showcase content carries reach; tutorials carry saves/shares intent and product sales (not measurable from public metrics).
- Top plays: AI-fails-in-sports 11,947,732 (2025-06-17); Enhanced Games interview teaser 7,266,010 with 4,732 comments (keyword CTA); Tesla/Elon story 2,701,459; Dan Mace masterclass summary 1,947,293; Nike shoe story 1,124,689.
- Best pure editing tutorials: phrase-search clips 281,011; muffled audio 216,006; silence removal 178,574; text effects part 1 149,036 (effect unrecoverable — no transcript); Yo-Yo Zoom 97,268; beginner colour grade 61,954.
- Best education frameworks: Kishotenketsu 644,820 (first posting) vs 364,324 (repost); 5 essential skills 242,527; scriptwriting 24,409 — framework/story content outperforms button-level tutorials.
- Comment spikes are CTA-driven: keyword comments (ENHANCED, CREATE, PROMPT, CLUB, 46) inflate counts (e.g. 3,595 and 3,454 comments on template/masterclass posts) — not organic discussion.

#### Hooks, captions, hashtags
- Captions are short: median 82 characters. Headline-style titles ('The Biggest Scam in Sports History', 'How one shoe cost Nike $1B') or direct how-to promises.
- 25 of 100 captions contain a comment-keyword CTA; only 7 use hashtags at all (mostly sponsored posts). Discovery relies on hook + shares, not hashtag stacks.
- Hook doctrine taught and practised: curiosity/desire/fear, BENS for educational, on-screen text differing from speech, five-person clarity test.
- Sponsored posts (VEED x2, Submagic x2, MotionArray, Kajabi x2, chair/light/desk gear) are labelled #ad/partner in captions; performance is near or below median — sponsorship does not drive his reach.

#### What this profile actually teaches (vs billing)
- DaVinci/colour is a minor thread in this window: one beginner colour Reel, DaVinci mentioned in noise/silence/muffle/text-effect tutorials. No scopes, no advanced node trees, no LUT-building.
- Core curriculum: hooks, scriptwriting, story structure (Kishotenketsu, logline, Kuleshov), idea systems, workflow templates, AI-assisted caption/VO/edit pipelines, and resource sourcing.
- For a 100+ skill library, his NEW contribution is mostly pre-production and story/hook systems plus three audio-cleanup/sourcing methods — complementary to CapCut/Premiere effect-heavy profiles.

#### Limitations
- 23/93 videos missing transcripts, 12/93 missing on-screen text; 7 carousels caption-only. Skills depending on those are flagged in skills.md.
- Public metrics only: no saves, shares, retention, or follower conversion. Play counts are lifetime-to-date at audit.
- Timestamps are as returned by the posts API (no separate user_local field returned); dates shown are those timestamps.
- Duplicate posts counted as separate posts (they are separate grid items); skills deduped across duplicates.
### @sanjay_editx7 — Indian trending CapCut effects

#### Stats (at retrieval, 2026-12-22)
- Display name: Sanjay Editx | Video Editor; creator account, public, not verified.
- Followers: 103,327. Following: 1. Posts: 831.
- Bio (paraphrased): India / Jamshedpur, trending video-editing tutorials, enquiry email listed. Links: Telegram, YouTube, WhatsApp for paid edits, portfolio Drive, CapCut Pro download page.
- Analysed: latest 100 public Reels, 2026-08-21 to 2026-12-21 (121 days). All 100 are video Reels; no photo/carousel posts in this window.

#### Classification
- Tutorial: 100/100. Showcase: 0. Other: 0. Every caption names an effect + 'Tutorial'; every media-understanding narrative (99 available) describes a screen-recorded CapCut-style walkthrough: result preview → timeline steps → result replay.
- 1 Reel (2026-10-28, Cross Blur) returned empty media-understanding (no narrative, on-screen text or transcript) — classified tutorial from caption, method unverified.
- Transcripts: 4/100 present, all song lyrics. No spoken teaching; instruction is purely visual + big title text + UI search terms.

#### Posting pattern
- Near-daily: median gap 1 day; 38 same-day-next-day pairs, 11 two-day gaps, 1 three-day gap across the window.
- Time of day (IST as returned): 51/100 at 07:xx, 24 at 06:xx, 20 at 08:xx, 4 at 05:xx, 1 at 09:xx — a fixed early-morning slot.
- Monthly volume in window: Aug 2026: 9 (from 21st), Sep: 20, Oct: 28, Nov: 26, Dec: 17 (to 21st).
- Subject matter: modified cars/bikes and portrait/outfit clips dominate; source clips are typically 1–4 seconds, often still photos animated.
- Audio: 99/100 licensed music (trending Hindi/Punjabi/Brazilian-funk/pop), 1 unknown. No voiceover format.

#### Performance patterns (public metrics only; 94/100 have likes/plays, oldest 6 have likes/plays hidden/null)
- Plays: median 8,390, mean 26,547, total 2,495,451, max 1,005,529.
- Likes: median 131, mean 588, max 24,067.
- Comments: median 0, mean ~1, max 33 — engagement is save/view-driven, not discussion-driven (consistent with save-prompt captions).
- Extreme outlier: Zoom Cutout (2026-11-09) at 1,005,529 plays / 24,067 likes — about 120x median plays. Next tier: Vertical Shake 194,376; Flash Distortion 191,103; Reverse Speed Ramp 86,532; Zoom Shake 68,354; Logo Glowing 63,624; Colour Wheel 52,781.
- Pattern: cutout-emerge, shake and flash-distortion hooks outperform; routine shake/zoom variants cluster at 4K–15K plays. Recent December Reels (4K–13K plays) are at/below median, partly age (less time to accumulate) — do not read as decline without age adjustment.
- Title keywords: 'Transition' in 55/100 captions, 'Effects' 32, 'Shake' 18, 'Cutout' 13, 'Zoom' 10, 'Flash' 8. Shake+cutout+zoom is the house formula.

#### Top 10 by plays
- 2026-11-09 · Zoom Cutout Transition Tutorial 🤯🔥 · 1,005,529 plays, 24,067 likes · https://www.instagram.com/reel/DfhibpaxZKS/
- 2026-11-19 · Vertical Shake Transition Tutorial 📈❤️‍🔥 · 194,376 plays, 4,369 likes · https://www.instagram.com/reel/Df7c8c5h67_/
- 2026-10-04 · Flash Distortion Effects Tutorial 🤯🔥 · 191,103 plays, 6,534 likes · https://www.instagram.com/reel/DeE5QWjBFCj/
- 2026-10-06 · Smoth Reverse Speed ramp Tutorial 🤯🔥 · 86,532 plays, 2,137 likes · https://www.instagram.com/reel/DeJ-27-BzOv/
- 2026-10-25 · Zoom Shake Transition Tutorial 🤯🔥 · 68,354 plays, 2,055 likes · https://www.instagram.com/reel/De63of9h1Jx/
- 2026-10-27 · Logo Glowing Effects Tutorial 📈❤️‍🔥 · 63,624 plays, 1,618 likes · https://www.instagram.com/reel/DfAEtpcB82M/
- 2026-09-17 · Colour Wheel Effects Tutorial 📈❤️‍🔥 · 52,781 plays, 1,163 likes · https://www.instagram.com/reel/DdZKf6MhA2V/
- 2026-11-12 · Smoth Zoom In Transition Tutorial 🤯🔥 · 29,625 plays, 580 likes · https://www.instagram.com/reel/DfpPVs4ou_N/
- 2026-11-05 · Snow Partical Effects Tutorial 📈❤️‍🔥 · 29,273 plays, 874 likes · https://www.instagram.com/reel/DfXZUHjBXHe/
- 2026-08-31 · Overlay Text Animation Tutorial 📈❤️‍🔥 · 22,685 plays, 482 likes · https://www.instagram.com/reel/DctLzL6B_4a/

#### Hooks / captions / hashtags
- Hook: finished effect first frame with large stacked title text (effect name + TUTORIAL) and creator watermark; result replayed at end.
- Caption formula (99/100): '[Effect] Tutorial' + emoji, save prompt on next line, dot separators, fixed hashtag/keyword block. Spelling is informal ('Smoth', 'Sutter', 'Boomrang', 'tranding') and repeated verbatim — template, not per-post copywriting.
- Hashtag block centres on CapCut tutorial terms plus Alight Motion/PicsArt/VN terms (keyword stuffing; per-Reel evidence shows CapCut-style UI only, so other-app attribution is not supported).
- No questions, polls or comment prompts — optimisation target is saves/shares and search ('capcut … tutorial').

#### Limitations
- Public metrics only: no saves, shares, reach, watch time or follower conversion available for another account.
- media-understanding is stored automated description, not frame-by-frame viewing; slider values are included only where legible in on-screen text/narrative, otherwise marked not legible.
- Oldest 6 Reels have null likes/plays; 1 Reel has empty understanding (above).
- Preset effect names/availability (incl. Pro paywall) are CapCut-version/region dependent.
### @rajxeditx_04 — Indian CapCut cutout/preset effects

- **Creator:** Raj Bhavsar (Raj Bhavsar — Video Editor), Gujarat, India per bio; ~174K followers at fetch (174,379 on post rows), 662 posts per task brief.
- **Scope:** latest 100 own public posts, 2026-12-21 to 2026-07-27. All 100 are Reels; a POST-only query returned 0, and 20 highlight-story items appended to page 1 were excluded. Page 2 continued Reels chronologically, giving exactly 100.
- **Classification:** 92 tutorial, 8 showcase/promo (all InVideo AI demos: 2026-10-14, 10-09, 09-30, 09-29, 09-28, 09-27, 09-25, 09-24), 0 other.
- **Media understanding:** available 99/100. Missing/empty: 2026-08-21 Barsat-song tutorial (https://www.instagram.com/reel/DcT3DxUMsI-/) — caption-only classification, excluded from skill evidence.
- **Metrics (100 reels):** total plays 20,085,243, median plays 32,310; total likes 558,911, median likes 436; total comments 41,405, median comments 6. Public play_count present on all 100.
- **Cadence/pattern:** near-daily posting in Jul–Oct 2026 (often daily, morning IST), slowing to every ~2 days in Nov–Dec 2026 with longer Hindi voiceover tutorials. Older reels: silent screen recordings, preset name + SFX, minimal caption. Newer reels: Hindi voiceover, problem-hook captions, exact settings in caption, comment-for-link/DM mechanics (CapCut link, template, overlay, prompt). Engagement bait drives comment counts on some reels (e.g. flower overlay 7,276 comments vs median 6) — do not read comments as pure tutorial quality.
- **Content grammar:** one named effect per reel; freeze → overlay → Remove BG → named In animation/preset → whoosh/shutter/glitch SFX is the house recipe (20+ reels). Subjects skew female fashion/saree portraits, cars, devotional imagery, anime. Tools: CapCut dominant; ChatGPT/Gemini/Flow for AI image/video; InVideo agent demos Sep–Oct 2026.
- **Distinct skills:** 30 (7 NEW vs supplied library+expansion, 23 OVERLAP). See skills.md.
- **Limitations:** stored media understanding summaries/transcripts only — no frame-by-frame viewing; some preset internals not visible; prompts/templates gated behind DMs not retrieved; metrics are a 2026-12-22 snapshot; dates are as returned by the connector.

#### Top 10 by plays
- 2026-08-10 · Zoom-out NATURE video-inside-text · plays 3,413,851 · likes 198,651 · comments 490 · https://www.instagram.com/reel/Db3ae5QMn4u/
- 2026-12-17 · Single-photo aesthetic: cutout + old footage + noise + lyric graphic · plays 3,368,370 · likes 76,483 · comments 6,710 · https://www.instagram.com/reel/DhDgvEHTjbo/
- 2026-10-31 · Dreamy cinematic filter/HSL/radial blur stack · plays 2,033,635 · likes 64,176 · comments 4,861 · https://www.instagram.com/reel/DfKabXKMu-M/
- 2026-11-13 · Freeze cutout transition · plays 1,519,791 · likes 23,975 · comments 4,317 · https://www.instagram.com/reel/Dfr8ruDTsgo/
- 2026-11-01 · AI body camera tracking · plays 1,175,138 · likes 11,134 · comments 6,223 · https://www.instagram.com/reel/DfNRpdHsF7j/
- 2026-12-06 · Translucent flower overlay · plays 852,609 · likes 8,044 · comments 7,276 · https://www.instagram.com/reel/DgnLVfvKo8u/
- 2026-11-09 · Multi-panel photo reel + Player 3 + cutout foreground · plays 630,603 · likes 15,578 · comments 3,165 · https://www.instagram.com/reel/DfhrR4ksp5a/
- 2026-11-03 · Cutout flash transition · plays 469,881 · likes 11,995 · comments 184 · https://www.instagram.com/reel/DfSN7wCskqQ/
- 2026-09-01 · Quarter Block cutout transition · plays 407,203 · likes 7,486 · comments 49 · https://www.instagram.com/reel/DcwF30ro3Zu/
- 2026-10-28 · Freeze-frame pop clone transition · plays 360,074 · likes 8,609 · comments 392 · https://www.instagram.com/reel/DfC5IO_MLz3/

## New skills in detail

### Skill 43 — Two-stage LLM prompt compilation for AI video

**Source profile:** @stevenwommack

- **Why new:** — (distinct from generic AI generation: a preparation prompt compiles a vague idea into a scene-by-scene video prompt)
- **What it is:** Use a chat LLM with a reusable preparation prompt to turn a rough idea (arena, character 1, character 2, plot beat) into a structured, shot-by-shot generation prompt, then paste that into a video model.
- **Viewer effect:** A coherent 15-20s anime/cooking sequence with consistent characters and a beginning-middle-payoff arc, instead of a random single-shot clip.
- **When to use:** Anime fights, recipe-to-anime cooking, any multi-beat AI scene where continuity matters.
- **Difficulty:** Medium
- **Apps/tools (as shown):** Claude or ChatGPT (preparation prompt) -> Higgsfield hosting Kling 4.5 / Seedance 2.5 (as shown). Prompt itself was gated behind a comment keyword, so its exact text was not in the Reels.
- **Prerequisites:** A clear one-line idea; named characters with one visual anchor each (e.g. cap, cards); a setting reference.
- **What the Reels showed:** Reels show: comment keyword to receive preparation prompt; paste into Claude/ChatGPT; fill arena/fighter/plot fields; LLM outputs scene-by-scene prompt; paste into Higgsfield, choose Kling 4.5, 20s, 1080p (anime) or Seedance 2.5, 15s (cooking, recipe pasted in).
- **Detailed steps:**
  1. Write the idea in 4 fields: setting/arena, character A + visual anchor, character B, plot reversal/payoff.
  2. [Reel] Paste the preparation prompt into the LLM, then your 4 fields; let it expand to timed shots.
  3. [standard practice] Check the shot list for character-description repetition in every shot — repeat anchors verbatim to hold identity.
  4. [Reel] Paste the compiled prompt into the video model; set duration/resolution before generating.
  5. [standard practice] Generate once at lower resolution/draft to validate choreography, then re-run final.
- **Key settings/values:** Anime: 20s, 1080p, Kling 4.5 via Higgsfield. Cooking: 15s, Seedance 2.5. Exact prompt text not shown (comment-gated).
- **Common mistakes / fixes:** Vague plot with no reversal gives flat motion; changing character wording between shots breaks identity; generating final resolution first wastes credits on bad choreography.
- **Pro tips:** Give each character one unmistakable prop/colour; specify who wins early vs late; keep arena geographically simple (street, floating islands).
- **Practice exercise:** Compile a 15s two-character scene from 4 fields, generate a draft, and log which shot broke continuity.
- **Agent implementability: Medium.** Agent can fully automate stage 1 (LLM prompt compilation with a fixed template + fields) and drive a video-gen API; quality judgement of the output still needs a human/vision check. No FFmpeg equivalent for generation itself.
- **Source Reel(s) (3):**
  - #2 AI anime fight via prompt compiler — 2026-12-20 · likes 16657 · comments 7975 · plays 987666 · https://www.instagram.com/reel/DhLG4RjRQpE/
  - #10 AI anime fight, Kling prompt compiler — 2026-12-16 · likes 21669 · comments 8344 · plays 1105364 · https://www.instagram.com/reel/DhAdmmVxmLv/
  - #22 AI anime cooking from recipe prompt — 2026-12-06 · likes 16688 · comments 8020 · plays 1024812 · https://www.instagram.com/reel/Dgm0iRwRjQK/

### Skill 44 — AI frame-anchored continuation & first/last-frame bridge transition

**Source profile:** @stevenwommack + @premiere_gal

- **Why new:** — (distinct method: extract a real frame, generate from it, splice back)
- **What it is:** Freeze your real clip at the action apex, screenshot that frame, use it as the AI start frame (optionally with a second screenshot as end frame), generate the impossible continuation/transition, then splice the generated clip back into the real footage at the same point.
- **Viewer effect:** Reality seamlessly breaks: a wrestler tackles you mid-shot, you fly off a chair, a splash freezes and orbits, or a fist morphs into a raven-scene pose.
- **When to use:** Sports gags, impossible transitions between two real poses/locations, product splash orbits.
- **Difficulty:** Medium
- **Apps/tools (as shown):** Higgsfield (Seedance 2.5; Magi 2 for splash, described as cheaper), Artlist AI (Seedance 2.5 for raven), any editor for splice. Prompts comment-gated.
- **Prerequisites:** Tripod or helper-shot real clip with a clear apex frame; second pose clip if using end frame.
- **What the Reels showed:** Reels show: screenshot at jump/shot/fall/splash peak; upload as reference/start frame; paste gated prompt; generate; re-import and butt-join to original at the screenshot point. Raven variant: start frame = fist screenshot, end frame = seated-on-car screenshot, 4s, 1080p. Splash: slow-motion drop, screenshot at biggest splash, generate orbit, attach to original.
- **Detailed steps:**
  1. Film the real action; scrub to the apex frame and screenshot it (clean, sharp, subject fully in frame).
  2. For transitions, film/screenshot the destination pose the same way.
  3. [Reel] Upload frame(s) as start (and end) reference; paste prompt describing only the in-between motion.
  4. [standard practice] Match aspect ratio and duration to the splice need (shorter = fewer artefacts).
  5. Generate, then in an editor cut the real clip exactly at the screenshot frame and join the AI clip; trim AI head/tail frames that duplicate the still.
  6. [standard practice] Add a 2-3 frame dissolve or motion-blur if the join pops.
- **Key settings/values:** Raven: Seedance 2.5, 4s, 1080p. Splash: Magi 2 chosen for cost. Basketball/chair: Seedance 2.5, duration/ratio adjusted in UI (values not stated).
- **Common mistakes / fixes:** Screenshot with motion blur or cropped limbs; prompt re-describing the whole scene instead of just the motion; leaving duplicate still frames at the join causing a freeze-pop.
- **Pro tips:** Pick an apex where the subject is momentarily still (top of jump) — sharpest frame and most believable hand-off.
- **Practice exercise:** Film a jump, screenshot the peak, generate a 4s continuation where you land somewhere impossible, splice and check frame-by-frame at the join.
- **Agent implementability: Medium.** Frame extraction and splicing are trivial in FFmpeg/OpenCV; generation needs an external image-to-video API. Agent can automate everything except prompt taste and artefact QC.
- **Source Reel(s) (5):**
  - #11 AI cap-throw slow-motion from references — 2026-12-15 · likes n/a · comments 755 · plays n/a · https://www.instagram.com/reel/Dg-bzeMRmpS/
  - #29 Splash freeze-frame AI orbit — 2026-11-30 · likes n/a · comments 604 · plays n/a · https://www.instagram.com/reel/DgXc7YxSHU8/
  - #53 AI wrestler continuation from screenshot — 2026-11-12 · likes n/a · comments 368 · plays n/a · https://www.instagram.com/reel/DfoxnPVSzcJ/
  - #55 AI chair-fall fly continuation — 2026-11-10 · likes n/a · comments 1046 · plays n/a · https://www.instagram.com/reel/Dfj63jbM0MH/
  - #94 AI start/end-frame raven transition — 2026-10-12 · likes 69455 · comments 10492 · plays 2480962 · https://www.instagram.com/reel/DeZPDadstLx/

**Second method — @premiere_gal first/last-frame bridge & title morph:**

- **Tag:** NEW
- **What it is:** Generate the in-between motion from two stills: last frame of clip A + first frame of clip B (transition), or word 1 + word 2 / empty bg + title (title animation).
- **Viewer effect:** Seamless portal/whip-style transitions and morphing titles that would be hard to shoot or keyframe.
- **When to use:** Scene changes, travel edits, animated titles, logo reveals.
- **Difficulty:** Intermediate
- **Apps/tools:** Artlist image-to-video, Kling O1 / Seedance 2.5 (as shown); Premiere for finishing
- **Prerequisites:** Clean first/last frames at matching resolution/aspect.
- **What the Reels showed:** Exported last/first frames, uploaded as first/last frame, prompted natural camera movement, dropped result between clips in Premiere, sped up with time remapping, added directional blur. Title version: start word -> end word seamless morph; text image materialised (smoke) then animated; empty background -> title reveal; up to 30s and 50 reference images claimed for Seedance 2.5.
- **Detailed steps:** 1) Export boundary frames. 2) Upload as first/last frame. 3) Prompt camera path + what transforms. 4) Generate short. 5) In editor: trim, time-remap faster, add directional/motion blur, sound whoosh [standard practice for sound].
- **Key settings/values:** Shown: first/last frame slots; Seedance up to 30 seconds, up to 50 references (as claimed in Reel).
- **Common mistakes/fixes:** Frames too different = morph soup; generated segment too long slows pace.
- **Pro tips:** Generate longer than needed, then speed-ramp the middle; blur hides morph artefacts.
- **Practice exercise:** Bridge a doorway shot to a beach shot in under 1 second of screen time.
- **Agent implementability:** Medium — image-to-video API for bridge; FFmpeg can extract frames, time-remap (setpts) and directional-blur the result.
- **Source Reel(s):** 2025-12-15 (240 likes, 39 comments, 6,738 plays) https://www.instagram.com/reel/DSTM2s3Ek_u/; 2026-08-14 (81 likes, 24 comments, 3,908 plays) https://www.instagram.com/reel/DcCAoOUJ9hG/

### Skill 45 — Stop-motion by interval deletion (continuous take, cut the hands)

**Source profile:** @stevenwommack

- **Why new:** — (no stop-motion method in existing library)
- **What it is:** Film one continuous top-down take while adding items one by one, then delete every interval where your hand is preparing/placing, keeping only the settled states.
- **Viewer effect:** Ingredients/objects pop into existence one by one — classic stop-motion without frame-by-frame shooting.
- **When to use:** Food plating, desk setups, outfit flat-lays, product assembly.
- **Difficulty:** Easy
- **Apps/tools (as shown):** Phone on tripod (horizontal), CapCut (as shown).
- **Prerequisites:** Locked-off tripod, consistent lighting, items prepped in order.
- **What the Reels showed:** Reel shows: horizontal tripod over a plate, add each ingredient, wide-angle move toward/away at the end; in CapCut split at plate-down and at each ingredient landing, delete the middle (hand) sections repeatedly.
- **Detailed steps:**
  1. Lock the phone top-down; do not bump the table between additions.
  2. Film continuously: empty plate, add item 1, withdraw hand fully, pause, add item 2, etc.
  3. In the editor, split just after each item settles and just before the next hand enters; delete between.
  4.  [standard practice] Keep each settled state 0.3-0.6s; shorten later states to accelerate.
  5. [standard practice] Add tiny scale/position keyframe or a pop sound per item for punch.
- **Key settings/values:** No numeric settings shown. [standard practice] 8-12 states for a 4-6s clip.
- **Common mistakes / fixes:** Camera/table movement between states (whole frame jumps); hand shadow lingering in kept frames; uneven state durations feeling random rather than rhythmic.
- **Pro tips:** Mark the plate position with tape; withdraw hands completely and count one beat before the next addition.
- **Practice exercise:** Make a 10-state desk-setup stop-motion in one take; delete intervals and export under 6s.
- **Agent implementability: High.** Fully automatable: scene-change/hand-presence detection with OpenCV to find settled states, FFmpeg to cut and concat. Agent can do this end-to-end from a continuous take.
- **Source Reel(s) (1):**
  - #17 Stop-motion plate decorating — 2026-12-11 · likes n/a · comments 40 · plays n/a · https://www.instagram.com/reel/DgznngWxLb6/

### Skill 46 — Freeze-step reveal with hand-drawn outline

**Source profile:** @stevenwommack

- **Why new:** — (distinct from stop-motion: drawn outline precedes each real element)
- **What it is:** Freeze the frame at each completed step, delete the real-time footage between freezes, and on each freeze draw a coloured outline of the next element before it appears for real.
- **Viewer effect:** A sketch of each topping/object is drawn, then the real thing pops in — a playful drawing-comes-to-life recipe effect.
- **When to use:** Recipes, drawing/DIY reveals, before-after builds.
- **Difficulty:** Medium
- **Apps/tools (as shown):** CapCut freeze + draw tool with colour picker (as shown).
- **Prerequisites:** Tripod take adding elements stepwise; steady hand or stylus for outlines.
- **What the Reels showed:** Reel shows: film toast-making stepwise; freeze at empty plate, freeze again as bread lands, freeze after each topping; delete video between freezes; use draw + colour picker matched to the element colour to outline it on the preceding freeze.
- **Detailed steps:**
  1. Film the build stepwise from a locked tripod.
  2. Freeze-frame each completed state; delete all motion between freezes.
  3. On freeze N, draw the outline of element N+1, picking its colour from the footage.
  4. [standard practice] Animate the drawing by revealing the stroke over 0.4-0.8s (mask wipe) if your editor allows; the Reel's draw-on timing was not detailed.
  5. Cut to freeze N+1 with the real element in place; repeat.
- **Key settings/values:** No numeric settings shown.
- **Common mistakes / fixes:** Outline misaligned with where the element actually lands; freeze durations too long, killing pace; colour mismatch making the drawing look pasted.
- **Pro tips:** Trace over a semi-transparent copy of the next freeze to get alignment exact, then hide the guide.
- **Practice exercise:** Do a 5-step sandwich/coffee build with drawn outlines before each layer.
- **Agent implementability: Medium.** Freeze extraction and sequencing: FFmpeg/OpenCV. Outline generation: edge detection (OpenCV Canny) on the next state, colour-sampled, drawn progressively — very implementable; hand-drawn wobble can be simulated with jitter.
- **Source Reel(s) (1):**
  - #56 Freeze-step toast with drawn outlines — 2026-11-09 · likes 16655 · comments 77 · plays 1125611 · https://www.instagram.com/reel/DfhHv3WRsOD/

### Skill 47 — Marker-based alignment montage (head-X / eye-dot registration)

**Source profile:** @stevenwommack

- **Why new:** — (distinct registration method, not a transition preset)
- **What it is:** Keep a body landmark in the identical screen position across many clips/photos by using an on-screen marker: an X for head position in walking clips, or two dots over the eyes for childhood photos.
- **Viewer effect:** Locations/outfits/ages change around a perfectly stable head/eyes — a hypnotic, seamless montage.
- **When to use:** Travel walking montages, birthday/age-progressions, outfit/location series.
- **Difficulty:** Medium
- **Apps/tools (as shown):** CapCut (as shown); Crsel message widgets for the text-message variant; phone grid while filming.
- **Prerequisites:** Consistent filming distance/angle per clip; helper or tripod; landmark visible in every shot.
- **What the Reels showed:** Reels show: film walking away in many locations keeping head on the top grid line; screenshot white/green message bubbles from a carousel app, overlay with background removed; add an X text marker at head position and reposition every clip so the head lines up with the X. Birthday variant: two dots over the eyes, overlay childhood photos matched to eye position, final clip blowing out cake.
- **Detailed steps:**
  1. While filming, keep the landmark on a grid line (head on top line; eyes level).
  2. In the editor, place a temporary X/dot marker at the target landmark position.
  3. Reposition/scale each clip or photo until the landmark sits exactly on the marker; then remove/hide the marker.
  4. [standard practice] Also match landmark size (head width) across clips, not just position, to avoid pulsing.
  5. Add overlays (message bubbles with background removed) only after alignment is locked.
- **Key settings/values:** No numeric settings shown; head kept on the top grid line while filming.
- **Common mistakes / fixes:** Aligning position but not scale; landmark drifting within a clip because the subject bobs; marker accidentally left visible in export.
- **Pro tips:** Pick the frame where the landmark is most stable (mid-stride) as the alignment reference for each clip.
- **Practice exercise:** Shoot 5 walking clips in different spots and align heads to one X; export and check for drift.
- **Agent implementability: High.** Face/eye landmark detection (OpenCV/MediaPipe) + per-clip affine transform to a fixed target, composited in FFmpeg/MoviePy. One of the most agent-implementable skills here.
- **Source Reel(s) (2):**
  - #36 Head-locked walking montage with message bubbles — 2026-11-22 · likes 153416 · comments 245 · plays 7080772 · https://www.instagram.com/reel/DgCsD2mSzdK/
  - #64 Eye-aligned childhood-photo birthday edit — 2026-11-04 · likes 52586 · comments 77 · plays 1396188 · https://www.instagram.com/reel/DfU8ri-x_rD/

### Skill 48 — iPhone Spatial Scene wiggle capture with sticker-depth layering

**Source profile:** @stevenwommack

- **Why new:** — (distinct capture method; overlaps depth-graph/wiggle only in spirit)
- **What it is:** Build a layered still (subject cutout in front of stickers/text), open it in iPhone Photos' Spatial Scene, and screen-record while tilting the phone in a circle to capture the parallax wiggle as video.
- **Viewer effect:** A photo that wiggles in 3D: subject floats in front of silver stars and 3D letters as the viewpoint sways.
- **When to use:** Jump/pose photos, month-recap covers, story posts.
- **Difficulty:** Medium
- **Apps/tools (as shown):** Crsel (blank story canvas, stickers, 3D bread letters, background removal), iPhone Photos Spatial Scene + screen recording (as shown).
- **Prerequisites:** iPhone with Spatial Scene; a mid-air/pose screenshot from wide-angle video.
- **What the Reels showed:** Reels show: film jump at 0.5x wide, screenshot mid-air; in Crsel story format add screenshot, scatter silver-star stickers, add 3D letters spelling the month; duplicate subject with background removed to bring them in front; open in Photos, tap Spatial Scene, screen-record tilting in a circle.
- **Detailed steps:**
  1. Film the pose/jump wide (0.5x); screenshot the peak frame.
  2. Compose the still: background photo, stickers/text, then subject cutout duplicated on top so stickers sit behind the subject.
  3. [Reel] Open the exported still in Photos, enable Spatial Scene, screen-record a slow circular tilt.
  4. [standard practice] Trim the screen recording to one clean loop; crop out UI edges.
- **Key settings/values:** 0.5x wide-angle capture; story (9:16) canvas. Tilt speed/duration not stated.
- **Common mistakes / fixes:** Stickers placed over the subject's face; tilting too fast/far breaking the depth illusion; screen-recording UI left in frame.
- **Pro tips:** Keep the subject large and central; depth reads best with a clear foreground/background separation.
- **Practice exercise:** Make one wiggle still with 5+ stickers behind a cutout subject and capture a 3s loop.
- **Agent implementability: Medium.** Parallax wiggle is implementable with depth estimation + FFmpeg zoompan/displacement, and sticker layering with Pillow; the exact iOS Spatial Scene look is GUI/device-only, but an agent can approximate it well.
- **Source Reel(s) (2):**
  - #38 Spatial-scene 3D stars wiggle photo — 2026-11-20 · likes 111257 · comments 185 · plays 6570332 · https://www.instagram.com/reel/Df9hTP1SrRE/
  - #62 Spatial-scene 3D stars wiggle (repost) — 2026-11-05 · likes 35450 · comments 71 · plays 1444078 · https://www.instagram.com/reel/DfX1tiFxk9v/

### Skill 49 — Lyric-pose photobooth strip (manual CapCut method + auto editor)

**Source profile:** @stevenwommack

- **Why new:** — (distinct format; uses flash/beat elements but the pose-strip construction is new)
- **What it is:** Film yourself hitting a sequence of signature poses timed to song lyrics; screenshot each pose, crop around the head, overlay the stills back onto the video in a vintage B&W film look with flash accents — or use a purpose-built auto editor that prompts each pose and renders the strip.
- **Viewer effect:** A nostalgic photobooth strip develops over the live pose video, synced to the lyric cues.
- **When to use:** Seasonal/trend posts, couple/friend content, lyric-driven formats.
- **Difficulty:** Easy (auto) / Medium (manual)
- **Apps/tools (as shown):** Manual: CapCut (film filter search, flash-beats effect). Auto: creator's free web editor (style choices Sepia/Classic/Vintage, on-screen pose prompts, on-device processing claimed).
- **Prerequisites:** Clean wall, even light, poses rehearsed to the lyric cues.
- **What the Reels showed:** Manual Reel shows: film poses against a wall to the song; screenshot each pose full-screen and crop around head; overlay screenshots on the video; apply B&W film-glow filter; add flash-beats effect. Auto-editor Reels (7 of them) show: pick style, record 8 prompted poses, editor outputs strip video + stills; comment keyword for link.
- **Detailed steps:**
  1. Rehearse the pose list against the lyric timing before recording.
  2. Film in front of a clean wall, holding each pose a beat longer than needed.
  3. Manual: screenshot each pose, crop to head/shoulders, overlay each still at its lyric moment, apply film B&W filter, add flash on transitions.
  4. [standard practice] Keep stills slightly rotated/offset like a real strip for authenticity.
  5. Auto: follow the editor's pose prompts; add the trend sound from the start when posting (per editor instructions).
- **Key settings/values:** 8 poses in the auto editor; styles Sepia/Classic/Vintage. Manual filter/effect names: B&W film glow, flash beats (exact preset names as searched in CapCut).
- **Common mistakes / fixes:** Poses not held long enough to screenshot cleanly; screenshots including UI; strip stills covering the live face entirely.
- **Pro tips:** Shoot a test take and check every pose has a sharp, eyes-open frame.
- **Practice exercise:** Record an 8-pose lyric strip manually in CapCut without the auto editor.
- **Agent implementability: High.** Pose-frame extraction (best sharp frame per segment), B&W/grain/flash treatment and strip compositing are all FFmpeg/Pillow work. Agent can build this end-to-end given a pose video + timings.
- **Source Reel(s) (8):**
  - #39 Photo-booth trend editor demo — 2026-11-19 · likes n/a · comments 1732 · plays n/a · https://www.instagram.com/reel/Df8-9cNRAXm/
  - #40 Photo-booth auto editor — 2026-11-18 · likes 29 · comments 13 · plays 2428 · https://www.instagram.com/reel/Df6FqHrxjEO/
  - #41 Photo-booth auto editor (variant) — 2026-11-18 · likes 54 · comments 12 · plays 29909 · https://www.instagram.com/reel/Df6EgPoxMmB/
  - #42 Photo-booth auto editor (variant) — 2026-11-18 · likes 339 · comments 246 · plays 10060 · https://www.instagram.com/reel/Df6B3HwxmKT/
  - #44 Photo-booth auto editor (variant) — 2026-11-18 · likes 2433 · comments 2914 · plays 111184 · https://www.instagram.com/reel/Df4RqZwyFJm/
  - #45 Photo-booth auto editor (variant) — 2026-11-18 · likes 115 · comments 44 · plays 4088 · https://www.instagram.com/reel/Df4Q1I4ygWK/
  - #46 Photo-booth auto editor (variant) — 2026-11-18 · likes n/a · comments 3195 · plays n/a · https://www.instagram.com/reel/Df4Dll9RFPL/
  - #47 Photo-booth poses, manual CapCut method — 2026-11-17 · likes 84994 · comments 126 · plays 2347254 · https://www.instagram.com/reel/Df1qbcpSxzz/

### Skill 50 — Activity-stamp choreographed overlay (Strava-style data graphic)

**Source profile:** @stevenwommack

- **Why new:** — (no data-stamp choreography in existing library)
- **What it is:** Download your activity stamp (distance/pace graphic) and animate it as a physical object in the scene: it slides in on a shoe catch, or drops to your foot on a kick, grows, and shakes.
- **Viewer effect:** Workout data becomes part of the action instead of a static corner sticker — the stamp is 'caught' or 'kicked' into frame.
- **When to use:** Running/cycling Reels, race recaps, fitness challenges.
- **Difficulty:** Easy
- **Apps/tools (as shown):** Strava app stamp download, CapCut overlay/keyframes/animation search (as shown).
- **Prerequisites:** A completed activity with a shareable stamp; action filmed with space for the graphic.
- **What the Reels showed:** Reels show: stamp overlaid, keyframed to slide in as the shoe is caught; kick variant: stamp starts upper-left, keyframed down to the foot at the kick, enlarged, split, Shake 3 animation applied.
- **Detailed steps:**
  1. Film the action leaving clear space where the stamp will land.
  2. Overlay the stamp; keyframe its start position off-frame or small in a corner.
  3. At the action beat (catch/kick), keyframe it to the hand/foot position and scale up.
  4. [Reel] Split the stamp clip at impact and add a shake animation after it.
  5. [standard practice] Ease the keyframes (fast in, settle) so it feels physical, not linear.
- **Key settings/values:** Shake 3 animation (kick variant). Stamp position/scale values not stated.
- **Common mistakes / fixes:** Stamp covering the subject's face; linear keyframe motion looking floaty; stamp resolution too low when enlarged.
- **Pro tips:** Sync the stamp's arrival to the exact contact frame; add a tiny overshoot scale then settle.
- **Practice exercise:** Film a kick/catch and animate any data graphic to the contact point with a shake.
- **Agent implementability: High.** Pure keyframed overlay: FFmpeg overlay with time-varying x/y/scale expressions, or MoviePy. Agent-implementable end-to-end; stamp itself can be rendered with Pillow from activity data.
- **Source Reel(s) (2):**
  - #52 Reverse shoe-catch with activity stamp — 2026-11-12 · likes 34434 · comments 133 · plays 2758209 · https://www.instagram.com/reel/Dfpzqlrycmd/
  - #60 Activity-stamp kick overlay — 2026-11-07 · likes 20423 · comments 77 · plays 2286267 · https://www.instagram.com/reel/Dfb9yKLxh9a/

### Skill 51 — In-camera exposure-pull sky reveal

**Source profile:** @stevenwommack

- **Why new:** — (shooting technique, no equivalent in library)
- **What it is:** Backlight the subject, force exposure up so the sky blows out white, perform a gesture, then tap to re-expose on the background so the sky/landscape suddenly appears.
- **Viewer effect:** The washed-out sky 'develops' into a dramatic landscape mid-gesture — no editing required.
- **When to use:** Travel reveals, golf/sport swings, silhouette-to-landscape shots.
- **Difficulty:** Easy
- **Apps/tools (as shown):** Phone camera only (tap exposure control), as shown.
- **Prerequisites:** Bright sky behind subject; a second person to tap exposure, or locked composition.
- **What the Reels showed:** Reel shows: stand against the light, helper pulls exposure all the way up so sky is blown, subject swings, at the end of the move helper taps the background to re-expose.
- **Detailed steps:**
  1. Compose with sky occupying the top half; subject silhouetted against it.
  2. Raise exposure until the sky is near-white; start recording.
  3. Perform the gesture; on its final beat, tap the sky/background to re-expose.
  4. [standard practice] Trim head/tail so the reveal lands on a music beat.
- **Key settings/values:** Exposure pulled 'all the way' up (no EV value stated).
- **Common mistakes / fixes:** Auto-exposure drifting before the tap; subject too dark to read after re-exposure; tap shaking the phone.
- **Pro tips:** Brace the phone on a tripod and have the helper tap gently; rehearse the gesture timing once.
- **Practice exercise:** Shoot one sky reveal at golden hour with a single gesture.
- **Agent implementability: Low.** Capture-side technique; an agent can simulate it in post (exposure ramp + sky mask with FFmpeg curves), but the authentic version needs the shoot. Post-simulation: Medium.
- **Source Reel(s) (1):**
  - #25 Exposure-pull sky reveal — 2026-12-02 · likes 8123 · comments 52 · plays 1024062 · https://www.instagram.com/reel/DgcZhuBRyiu/

### Skill 52 — Lens-switch zoom-out location reveal (4x to wide, in-camera)

**Source profile:** @stevenwommack

- **Why new:** — (shooting technique; distinct from post zoom)
- **What it is:** Film the subject zoomed in at 4x posing, then on a count switch to the wide lens mid-recording while the subject pulls their hands apart, revealing the full location.
- **Viewer effect:** A sudden, dramatic widening from portrait to epic landscape in one continuous take.
- **When to use:** Travel/location reveals, viewpoint and summit shots.
- **Difficulty:** Easy
- **Apps/tools (as shown):** Phone camera lens switching while recording (as shown); music added after.
- **Prerequisites:** Impressive background; subject centred so they stay framed at both focal lengths.
- **What the Reels showed:** Reel shows: helper films at 4x, subject poses looking up with crossed hands, on three pulls hands apart while helper switches to wide angle; add music, done. No editor steps shown.
- **Detailed steps:**
  1. Frame the subject at 4x with the landmark hidden behind/above them.
  2. Agree the count and gesture; start recording, hold the pose a beat.
  3. Switch to wide exactly as the gesture opens; hold the wide shot 2-3s.
  4. [standard practice] Keep the phone as still as possible during the switch; stabilise in post if needed.
- **Key settings/values:** 4x telephoto to wide (0.5x/1x not specified).
- **Common mistakes / fixes:** Subject drifting out of centre during switch; focus hunting after lens change; gesture and switch out of sync.
- **Pro tips:** Put the subject's head on the centre grid point at 4x so the wide framing lands balanced.
- **Practice exercise:** Film one 4x-to-wide reveal at any viewpoint with a hand-open gesture.
- **Agent implementability: Low.** Capture-side; post-simulation via crop-zoom-out on a wide master shot is easy in FFmpeg (Medium), but true parallax needs the lens switch.
- **Source Reel(s) (1):**
  - #34 4x-to-wide zoom-out location reveal — 2026-11-24 · likes 62991 · comments 100 · plays 3706764 · https://www.instagram.com/reel/DgH1gHNytIl/

### Skill 53 — Composition system: gap / diagonal / grid / H-cut / V-shape / focus point / centre

**Source profile:** @stevenwommack

- **Why new:** — (framing system, not in editing library)
- **What it is:** A checklist of seven framing patterns applied to travel footage: shoot through a gap, align diagonals, use railing grids, horizontal cut lines, converging V shapes, a single focus point, and dead-centre symmetry, with a Fibonacci-spiral overlay as a guide.
- **Viewer effect:** Ordinary travel clips look deliberately composed and cinematic rather than snapshot-like.
- **When to use:** Travel B-roll, city walks, establishing shots.
- **Difficulty:** Easy
- **Apps/tools (as shown):** DJI Osmo Pocket 4P (as shown, colour graded); any camera works. Grading details not shown.
- **Prerequisites:** Locations with strong lines/architecture; patience to reposition.
- **What the Reels showed:** Reel shows each pattern as a title card matched to Hong Kong footage: narrow street gap, sloped steps diagonal, railing grid over water, lantern alley H-cut, converging walkway V, low-angle focus point, centred harbour shot; spiral graphic over the opener.
- **Detailed steps:**
  1. Scout for lines first: gaps, diagonals, grids, converging edges.
  2. Place the subject on the pattern's intersection/apex, not just in front of the view.
  3. Shoot each pattern 3-5s with slow movement; keep horizon level unless diagonal is the point.
  4. [standard practice] Review footage against the 7-pattern checklist and reshoot missing patterns.
- **Key settings/values:** No numeric settings; camera named, grade not detailed.
- **Common mistakes / fixes:** Subject centred in every shot regardless of pattern; tilted horizons fighting the intended lines; patterns so subtle viewers can't read them.
- **Pro tips:** Exaggerate: get closer to foreground gaps/railings so the pattern frames obviously.
- **Practice exercise:** Shoot the same street corner seven ways, one per pattern.
- **Agent implementability: Medium.** Agent can score/crop existing footage for composition (rule-of-thirds, leading lines via OpenCV) and suggest crops; capturing new patterns is human work.
- **Source Reel(s) (1):**
  - #24 Composition techniques in Hong Kong — 2026-12-03 · likes 25433 · comments 100 · plays 818632 · https://www.instagram.com/reel/Dge7Tw1zld7/

### Skill 54 — Alternating-scene flicker by chunk deletion

**Source profile:** @stevenwommack

- **Why new:** — (distinct from strobe/invert flash presets: two narrative scenes intercut by deleting alternate chunks)
- **What it is:** Overlay scene 1 on scene 2, slice the top clip into tiny equal chunks, and delete every second chunk so the two scenes flicker-alternate for the whole clip.
- **Viewer effect:** A rapid emotional flicker between two states (e.g. depressed vs happy, empty vs crowded) in the same framing.
- **When to use:** Emotional contrast edits, before/after, day/night same-spot.
- **Difficulty:** Medium
- **Apps/tools (as shown):** CapCut overlay + split (as shown).
- **Prerequisites:** Two clips filmed in matched framing (same tripod position/pose), horizontal as shown.
- **What the Reels showed:** Reel shows: film pose in location 1 (depressed), same framing in location 2 (happy); put clip 1 as overlay over clip 2; split into tiny equal chunks; delete alternate chunks from the start; export.
- **Detailed steps:**
  1. Film both scenes with identical framing and subject position.
  2. Place scene 1 as overlay above scene 2, aligned in time.
  3. Split the overlay into equal short chunks across its full length.
  4. Delete every second chunk, leaving gaps that reveal scene 2.
  5. [standard practice] Start with ~0.1-0.15s chunks; shorter = more frantic, longer = more readable. Add flash frames only if needed.
- **Key settings/values:** Chunk length not stated ('tiny same-size chunks').
- **Common mistakes / fixes:** Misaligned framing making the subject jump positions; chunks so short neither scene reads; deleting from the wrong offset flipping the start scene.
- **Pro tips:** Use a pose/position marker when filming scene 2 to match scene 1 exactly.
- **Practice exercise:** Film sad/happy versions of one pose and flicker them at two chunk lengths; compare readability.
- **Agent implementability: High.** Trivial in FFmpeg: interleave segments from two inputs with select/concat, or blend with a square-wave alpha. Fully agent-automatable.
- **Source Reel(s) (1):**
  - #78 Alternating-scene flicker edit — 2026-10-23 · likes 69726 · comments 154 · plays 2107005 · https://www.instagram.com/reel/De1Nr0ZRc6m/

### Skill 55 — Audio event-curve reactive generation

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Derive an 'event curve' from music/audio and use its peaks to trigger visual events inside a generated video.
- **Viewer effect:** Lights, claps or cuts pulse exactly on musical events without manual keyframing.
- **When to use:** Music videos, beat-reactive promos, looping social visuals.
- **Difficulty:** Intermediate
- **Apps/tools:** Adobe Project On Cue (MAX sneak, not a shipping Premiere feature as shown)
- **Prerequisites:** A clear rhythmic audio track and a prompt describing a repeatable visual event.
- **What the Reels showed:** Live MAX demo: prompt described bulbs flashing to a bass beat; event curve from uploaded audio controlled when flashes happened; peaks triggered the bulbs.
- **Detailed steps:** 1) Upload audio. 2) Inspect/draw/edit the event curve (add/erase events). 3) Write prompt naming subject + event. 4) Generate. 5) Re-time curve peaks if reaction feels early/late [standard practice].
- **Key settings/values:** No numeric settings shown; control is curve shape/peak placement.
- **Common mistakes/fixes:** Prompt with too many simultaneous events; curve peaks on every transient = visual noise.
- **Pro tips:** Choose one hero event (flash, clap, bounce) and thin the curve to main beats.
- **Practice exercise:** Generate a 4-second lamp pulsing on kick drums only.
- **Agent implementability:** High (approximation) — librosa onset detection -> FFmpeg brightness/scale keyframes or MoviePy; true generative version needs a video model API.
- **Source Reel(s):** 2026-11-12 (612 likes, 34 comments, 38,817 plays) https://www.instagram.com/reel/Dfp9_lMps_v/

### Skill 56 — Geometry-aware (context-aware) brush painting

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Paint on a photo with a brush that understands scene geometry, lighting and material, wrapping around edges in perspective.
- **Viewer effect:** Marks look printed on the 3D surface rather than pasted flat on pixels.
- **When to use:** Thumbnail design, poster/photo retouch, set-extension mockups.
- **Difficulty:** Beginner
- **Apps/tools:** Adobe Project Deep Brush (Photoshop sneak as shown)
- **Prerequisites:** A photo with clear surfaces/edges.
- **What the Reels showed:** MAX demo painted over concrete parkour structures; brush conformed to wall planes and wrapped edges, unlike a flat brush.
- **Detailed steps:** 1) Open image. 2) Pick brush colour/size. 3) Paint across surface/edge. 4) Check wrap at corners. 5) Lower opacity / blend if too clean [standard practice].
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Expecting it to invent occluded geometry; painting over faces/fine detail.
- **Pro tips:** Use for graphic marks, signage and colour blocking first — forgiving subjects.
- **Practice exercise:** Paint a stripe across a building corner photo and check perspective wrap.
- **Agent implementability:** Low — needs depth/normal estimation (MiDaS + OpenCV warping approximates); GUI/model-only for quality.
- **Source Reel(s):** 2026-11-11 (118 likes, 9 comments, 5,944 plays) https://www.instagram.com/reel/DfoIPN5RtcC/

### Skill 57 — AI reframe / aspect-ratio outpainting

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Convert vertical footage to landscape (or vice versa) by generating the missing frame area instead of scaling up and pixelating.
- **Viewer effect:** Full-frame delivery in a new ratio with plausible extended scenery.
- **When to use:** Repurposing Reels for YouTube, client asks for both 9:16 and 16:9.
- **Difficulty:** Beginner
- **Apps/tools:** Higgsfield plugin inside Premiere Pro (as shown)
- **Prerequisites:** Source clip with subject not hard against frame edge.
- **What the Reels showed:** Vertical ski clip reframed to 16:9 by selecting Reframe, choosing ratio, Generate.
- **Detailed steps:** 1) Select clip. 2) Open plugin Reframe. 3) Choose target aspect ratio. 4) Generate. 5) Check edges/hands/text for artefacts, regenerate or crop tighter [standard practice].
- **Key settings/values:** Shown: target 16:9. [standard practice] generate at delivery resolution or higher.
- **Common mistakes/fixes:** Generated edges invent people/text; subject too close to edge gets distorted.
- **Pro tips:** Keep original crop version as fallback; check first/last frames.
- **Practice exercise:** Reframe one vertical clip to 16:9 and list every invented edge detail.
- **Agent implementability:** Medium — needs outpainting model API; FFmpeg pad/blur-fill is the non-AI fallback (High).
- **Source Reel(s):** 2026-11-05 (114 likes, 62 comments, 6,543 plays) https://www.instagram.com/reel/DfXlMh-plwW/

### Skill 58 — Generative time-of-day / reference-frame shot transformation

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Change a shot's time of day either with a preset relight or by generating a new clip from a sampled reference frame with a detailed prompt.
- **Viewer effect:** Continuity fix or a missing 'money shot' (e.g. day-to-night timelapse ending) without reshooting.
- **When to use:** Travel vlogs, continuity errors, missing establishing shots.
- **Difficulty:** Intermediate
- **Apps/tools:** Higgsfield Change Time of Day preset; Premiere Generative Media Tool with Kling 3.0 Omni (as shown)
- **Prerequisites:** A clean reference frame; clear idea of target light/camera move.
- **What the Reels showed:** Golden Hour preset applied to snowy cabins; separately, Iceland volcano clip sampled as reference, prompt specified smooth day-to-night, slow push-in, northern lights at night; resolution/ratio/duration chosen, then generated.
- **Detailed steps:** 1) Select duration range on timeline. 2) Sample reference frame with dropper. 3) Choose model/preset. 4) Prompt: subject, light change, camera move, end state. 5) Set resolution/aspect/duration, generate, cut in, grade to neighbours [standard practice].
- **Key settings/values:** Shown controls: model choice, resolution, aspect ratio, duration. No numeric prompt weights shown.
- **Common mistakes/fixes:** Vague prompt = drifting geography; generated clip longer than needed wastes credits [standard practice].
- **Pro tips:** Describe start state, transition and end state separately; keep camera move simple.
- **Practice exercise:** Turn a daytime street clip into dusk with one slow push-in.
- **Agent implementability:** Medium — video-model API (image-to-video) + FFmpeg trim/grade; not possible with FFmpeg alone.
- **Source Reel(s):** 2026-11-05 (114 likes, 62 comments, 6,543 plays) https://www.instagram.com/reel/DfXlMh-plwW/; 2026-10-22 (81 likes, 13 comments, 530,592 plays) https://www.instagram.com/reel/DezX3usJnvD/

### Skill 59 — Voice-guided generative sound effects (prompt + record guide)

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Describe a sound in text, optionally record a vocal imitation to control timing/energy, and generate matching foley/SFX on the timeline.
- **Viewer effect:** Custom, sync-accurate effects (tire screech, water gurgle, hippo growl) without a library search.
- **When to use:** Action scenes, comedy, missing production sound, fast sound design.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere Generative Media Tool / Generate Sound Effect; Firefly generative SFX beta (as shown)
- **Prerequisites:** Picture-locked clip; microphone for guide performance.
- **What the Reels showed:** Selected audio-track range, typed a tire-screech prompt, used Record Guide vocal performance, generated; repeated for swerve and siren. Earlier Reel used same idea for hippo/water sounds with a short specific prompt.
- **Detailed steps:** 1) Select exact timeline range. 2) Write short specific prompt (source + action + context). 3) Record Guide imitating rhythm/intensity. 4) Generate. 5) Layer/level against dialogue and music [standard practice].
- **Key settings/values:** Shown: range selection, prompt, Record Guide. No dB values shown.
- **Common mistakes/fixes:** Prompt too long/vague; guide performance timing sloppy so effect lands off-action.
- **Pro tips:** Perform the guide while watching picture; generate 2-3 variants and comp best hits [standard practice].
- **Practice exercise:** Create a door-slam + footsteps combo synced to a silent clip.
- **Agent implementability:** Medium — needs generative-audio API; agent can do prompt/range bookkeeping and FFmpeg mixing/loudness.
- **Source Reel(s):** 2026-10-07 (1291 likes, 196 comments, 801,470 plays) https://www.instagram.com/reel/DeM-YzAplSf/; 2025-06-26 (889 likes, 516 comments, 20,663 plays) https://www.instagram.com/reel/DLX9c-6Oh_q/

### Skill 60 — Transcript-based profanity censoring

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Use Premiere's Text panel transcript plus a censored-words list to find swear words and batch-apply bleep/mute/custom sounds.
- **Viewer effect:** Broadcast-safe audio and censored captions in minutes, consistent across a long edit.
- **When to use:** Reality TV, podcasts, brand-safe cuts, school/family versions.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere Pro Text panel (as shown)
- **Prerequisites:** Transcribed sequence with accurate word timings.
- **What the Reels showed:** Added words to Censored Words List (importable), transcript auto-censored, filtered to Censored Words, Apply Effect offered Bleep/Mute/Dog bark/Toy horn/Duck quack/Custom; markers appeared on timeline.
- **Detailed steps:** 1) Generate transcript. 2) Ellipsis -> Censored Words List, add/import words, Save. 3) Filter transcript to Censored Words. 4) Apply Effect -> choose replacement, Apply All. 5) Play through for false positives [standard practice].
- **Key settings/values:** Shown options listed above; custom sound allowed.
- **Common mistakes/fixes:** Transcript mis-hears a word so it slips through; censoring a substring inside innocent words [standard practice].
- **Pro tips:** Import a prepared word list instead of typing; keep a custom brand-safe replacement sound.
- **Practice exercise:** Censor a 1-minute clip with a duck-quack replacement, then with mute; compare comedy vs clarity.
- **Agent implementability:** High — Whisper word timestamps + FFmpeg mute/bleep (sine tone) at word ranges; fully scriptable.
- **Source Reel(s):** 2026-08-25 (172 likes, 19 comments, 5,643 plays) https://www.instagram.com/reel/DcebMN7B-4d/

### Skill 61 — Automatic project-panel sorting by asset type

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** One-click script that files a messy Premiere Project panel into customisable folders (video/audio/images/graphics etc.).
- **Viewer effect:** Handover-ready project; find assets instantly after a deadline edit.
- **When to use:** Team handover, archiving, rescuing disorganised projects.
- **Difficulty:** Beginner
- **Apps/tools:** Gal Toolkit MAX Scripts -> Project Sorter in Premiere (as shown)
- **Prerequisites:** Project saved/backed up before bulk move [standard practice].
- **What the Reels showed:** Deadline-messy panel with hundreds of unfiled assets; customised folders, pressed Sort, assets auto-filed by category.
- **Detailed steps:** 1) Open toolkit Scripts. 2) Project Sorter. 3) Customise folder names/categories. 4) Sort. 5) Spot-check nested sequences still relink [standard practice].
- **Key settings/values:** No values shown; folder set is customisable.
- **Common mistakes/fixes:** Sorting before delivery can confuse collaborators mid-project [standard practice].
- **Pro tips:** Agree folder taxonomy with team once, reuse everywhere.
- **Practice exercise:** Sort a deliberately messy test project and time finding five assets before/after.
- **Agent implementability:** High — file-extension/media-type classification + folder moves is trivial scripting; Premiere panel version needs panel API.
- **Source Reel(s):** 2026-08-04 (203 likes, 171 comments, 7,331 plays) https://www.instagram.com/reel/DbotW05JbAa/

### Skill 62 — Video-to-sound automatic ambience and transition SFX

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Analyse silent/quiet footage and auto-add scene ambience, plus risers/impacts between shots; swap sound character in-plugin if too cinematic.
- **Viewer effect:** Nature/travel shots feel alive; transitions get punctuation without manual SFX hunting.
- **When to use:** B-roll sequences, travel films, trailers.
- **Difficulty:** Beginner
- **Apps/tools:** Krotos Studio Video to Sound plugin in Premiere (as shown)
- **Prerequisites:** Picture-locked sequence; dialogue muted/protected [standard practice].
- **What the Reels showed:** Quiet river/forest shots diagnosed as 'too quiet'; plugin auto-added sound and transition risers/impacts; sounds by professional designers; character switchable in plugin.
- **Detailed steps:** 1) Select clips/sequence. 2) Run video-to-sound. 3) Audition ambience per shot. 4) Add risers/impacts at cuts. 5) Duck under dialogue/music [standard practice].
- **Key settings/values:** No dB values shown.
- **Common mistakes/fixes:** Ambience louder than story; riser on every cut becomes parody.
- **Pro tips:** Use impacts only on major turns; keep ambience continuous across cuts [standard practice].
- **Practice exercise:** Sound-design a silent 20-second nature montage with ambience + two transitions.
- **Agent implementability:** Medium — needs audio-generation/library API; agent can do FFmpeg layering, ducking (sidechain) and loudness.
- **Source Reel(s):** 2026-07-30 (569 likes, 669 comments, 286,009 plays) https://www.instagram.com/reel/Dbbv3iXBgyG/; 2025-09-22 (116 likes, 130 comments, 5,726 plays) https://www.instagram.com/reel/DO6cxEYCYO9/

### Skill 63 — Music Remix to exact duration with natural ending

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Drag a music clip's end with the Remix tool and AI re-arranges bars so the track ends naturally at a target duration.
- **Viewer effect:** No awkward fade; original ending lands on your final frame.
- **When to use:** Real-estate, ads, any fixed-length edit.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere Pro Remix tool (under Ripple Edit tool, as shown)
- **Prerequisites:** Music track with clear beat structure.
- **What the Reels showed:** Real-estate edit needed music ending at about 57 seconds; contrasted dragging + cross-dissolve fade versus Remix drag producing natural ending.
- **Detailed steps:** 1) Hold Ripple Edit tool -> Remix tool. 2) Drag clip end to target duration. 3) Play junction points for musical logic. 4) Nudge target by a bar if seam is obvious [standard practice].
- **Key settings/values:** Shown target: about 57 seconds.
- **Common mistakes/fixes:** Remix seam on a vocal phrase; target too short for musical resolution.
- **Pro tips:** Set target on a downbeat/visual ending together [standard practice].
- **Practice exercise:** Remix a 2-minute track to exactly 45 seconds ending on a logo.
- **Agent implementability:** Medium — beat/bar analysis (librosa) + FFmpeg segment concat/crossfade approximates; quality depends on track.
- **Source Reel(s):** 2026-07-15 (278 likes, 43 comments, 7,288 plays) https://www.instagram.com/reel/Da04PWahTPZ/

### Skill 64 — Clipboard image paste straight to timeline

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Copy an image in the browser and paste it directly onto the Premiere timeline; file saves into the project folder automatically.
- **Viewer effect:** Removes download -> find file -> import friction for reference/meme images.
- **When to use:** Explainer videos, reaction/meme inserts, mood references.
- **Difficulty:** Beginner
- **Apps/tools:** Copy Pasta free plugin; AutoEdit Paste Image (as shown)
- **Prerequisites:** Timeline open; rights to use the image [standard practice].
- **What the Reels showed:** Right-click Copy Image in Chrome, back in Premiere hit Paste, image landed on timeline saved in project folder; then dressed with retro background/page-peel.
- **Detailed steps:** 1) Copy image. 2) Park playhead, select target track. 3) Paste via plugin. 4) Scale/position; check resolution [standard practice].
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Low-res web image pixelates full-screen; unclear licensing.
- **Pro tips:** Use for small inserts/references; source hi-res for full-frame [standard practice].
- **Practice exercise:** Paste three reference images onto a timeline and label each with a caption.
- **Agent implementability:** High — clipboard/file handling + FFmpeg overlay; trivial for an agent given image files/URLs.
- **Source Reel(s):** 2026-06-30 (180 likes, 64 comments, 14,065 plays) https://www.instagram.com/reel/DaN48YBJpqZ/; 2026-08-11 (262 likes, 193 comments, 21,805 plays) https://www.instagram.com/reel/Db6cYhkS1o1/

### Skill 65 — Pose match-cut across changing locations

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Hold the same body pose/action across cuts while backgrounds change (here AI-generated), creating a travelling-through-worlds effect.
- **Viewer effect:** Hypnotic, shareable transformation; story told by location changes alone.
- **When to use:** Yoga/fitness, travel, before/after, music visuals.
- **Difficulty:** Intermediate
- **Apps/tools:** Artlist AI generation + editor (exact editor not stated in Reel)
- **Prerequisites:** Tripod-locked pose reference; consistent framing/scale.
- **What the Reels showed:** Yoga poses in a forest cut to fantastical AI environments (clouds, blue void) on pose continuity; idea credited to match-cutting new locations, voiceover about breath/creativity.
- **Detailed steps:** 1) Shoot pose sequence locked-off. 2) Generate/select backgrounds matching light direction. 3) Cut on pose apex/movement. 4) Match scale/position of subject across cuts. 5) Unify grade/grain [standard practice].
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Subject size/position jumps; background light contradicts subject.
- **Pro tips:** Overlay previous frame at 50% opacity while aligning next shot [standard practice].
- **Practice exercise:** Match-cut a jump across three backgrounds landing in the same pose.
- **Agent implementability:** Medium — segmentation (rembg/MediaPipe) + Pillow/FFmpeg composite; AI backgrounds via image API.
- **Source Reel(s):** 2026-06-17 (65 likes, 20 comments, 2,428 plays) https://www.instagram.com/reel/DZszBmpSLYr/

### Skill 66 — AI avatar pickup lines and multilingual dub

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Generate a talking avatar from a still image plus recorded audio or voice clone to add forgotten lines or another language without reshooting.
- **Viewer effect:** Saves a reshoot for a few words/lines; same voice cadence in another language.
- **When to use:** Explainers, course updates, localisation, comedy characters.
- **Difficulty:** Intermediate
- **Apps/tools:** Artlist AI Toolkit, HeyGen Avatar model recommended (as shown)
- **Prerequisites:** Consent of the person cloned; clean still; script/audio.
- **What the Reels showed:** Chose avatar model, aspect ratio, resolution, talking style; uploaded still + pre-recorded audio or voice clone; result admitted imperfect, suited to few lines; German delivery with same cadence demonstrated.
- **Detailed steps:** 1) Generate Video -> avatar model. 2) Set ratio/resolution/talking style. 3) Upload still. 4) Add audio or voice-clone text. 5) Generate, cut in sparingly, match grade/audio [standard practice].
- **Key settings/values:** Shown: 9:16, 1080p in narrative summary; talking-style choice.
- **Common mistakes/fixes:** Uncanny mouth/eyes on long takes; using someone's likeness/voice without consent.
- **Pro tips:** Keep avatar shots short and intercut with real footage [standard practice].
- **Practice exercise:** Add one 5-second pickup line to an old video and A/B against a reshoot.
- **Agent implementability:** Low/Medium — avatar API required; agent handles script/TTS/FFmpeg assembly.
- **Source Reel(s):** 2026-05-29 (107 likes, 23 comments, 3,833 plays) https://www.instagram.com/reel/DY7iB5ep38c/; 2025-07-16 (190 likes, 174 comments, 6,187 plays) https://www.instagram.com/reel/DMLxcwWNiVd/

### Skill 67 — Generative-fill selection strategy and preserve prompts

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** For instructional image edits, selection size depends on model: whole-image selection for Gemini/Nano Banana/FLUX-type models, local selection for Firefly; prompt states what to keep.
- **Viewer effect:** Clean clothing/object swaps without face artefacts.
- **When to use:** Thumbnails, fashion/product variants, social images.
- **Difficulty:** Beginner
- **Apps/tools:** Photoshop Generative Fill with Gemini 2.5 Nano Banana / FLUX Kontext Pro / Firefly (as shown)
- **Prerequisites:** Base photo on its own layer [standard practice].
- **What the Reels showed:** Rectangular marquee selected entire image for Gemini; explained Firefly needs just the portion; prompt replaced sweater with fluffy blue jacket and kept face same, warning models add weird face details otherwise.
- **Detailed steps:** 1) Choose model first. 2) Select whole image (instructional models) or region only (Firefly). 3) Prompt change + 'keep face/appearance same'. 4) Generate variants. 5) Mask back original face if needed [standard practice].
- **Key settings/values:** Shown: whole-image vs portion selection rule.
- **Common mistakes/fixes:** Wrong selection strategy for model; omitting preserve instruction.
- **Pro tips:** Always name invariants: face, pose, background, text.
- **Practice exercise:** Swap an outfit three ways from one photo, faces untouched.
- **Agent implementability:** Medium — image-edit API; Pillow masking can restore original regions.
- **Source Reel(s):** 2025-11-21 (71 likes, 4 comments, 2,684 plays) https://www.instagram.com/reel/DRV638mEbl1/; 2025-11-26 (65 likes, 22 comments, 3,505 plays) https://www.instagram.com/reel/DRhonGBCdeq/

### Skill 68 — Harmonize-then-composite a person into a scene

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Match a cut-out person's lighting to the background with Harmonize first, then generative-fill prompt the body/pose/blend into the scene.
- **Viewer effect:** Thumbnail composites look shot together, not pasted.
- **When to use:** YouTube thumbnails, posters, group shots that never happened.
- **Difficulty:** Intermediate
- **Apps/tools:** Photoshop Harmonize + Generative Fill (Gemini 2.5 Nano Banana, as shown)
- **Prerequisites:** Headshot plus background scene; rough placement decided.
- **What the Reels showed:** Positioned editor's headshot behind her, clicked Harmonize to apply background lighting (new layer), selected entire frame, prompted add body, hand on shoulder, do not change woman's appearance/clothing, blend seamlessly.
- **Detailed steps:** 1) Place headshot at final position/scale. 2) Harmonize lighting. 3) Select entire frame. 4) Prompt body/pose/contact + invariants + blend. 5) Compare layers on/off [standard practice].
- **Key settings/values:** Shown order: harmonize BEFORE generative fill.
- **Common mistakes/fixes:** Skipping harmonize = lighting mismatch; prompt changes the untouched person.
- **Pro tips:** Include contact point (hand on shoulder) — sells the composite.
- **Practice exercise:** Composite a friend into your thumbnail scene with matched light.
- **Agent implementability:** Medium — segmentation + colour transfer (OpenCV) approximates harmonize; body generation needs model API.
- **Source Reel(s):** 2025-11-04 (415 likes, 75 comments, 15,138 plays) https://www.instagram.com/reel/DQpuVuCEnNw/

### Skill 69 — Camera-angle variants of a finished design for A/B testing

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** After a thumbnail/design is final, generative-fill the whole image with 'change camera angle to high/low angle' to create test variants.
- **Viewer effect:** New angles of the same design without reshooting or rebuilding.
- **When to use:** YouTube thumbnail A/B tests, ad creative variants.
- **Difficulty:** Beginner
- **Apps/tools:** Photoshop Generative Fill, Gemini 2.5 Nano Banana (as shown)
- **Prerequisites:** Finished design; text legibility check after generation [standard practice].
- **What the Reels showed:** Selected entire thumbnail, prompted high angle, generated; kept variant, returned to original, generated low angle; recommended doing this when design is done.
- **Detailed steps:** 1) Finalise design. 2) Select entire image. 3) Prompt angle change only. 4) Generate high/low variants on separate layers. 5) A/B test; watch text distortion [standard practice].
- **Key settings/values:** Shown prompts: high angle / low angle.
- **Common mistakes/fixes:** Text/logo warps at new angle; doing it before design is final wastes generations.
- **Pro tips:** Keep original layer untouched underneath each variant.
- **Practice exercise:** Make high/low variants of one thumbnail and check text at small size.
- **Agent implementability:** Medium — image-edit API; no FFmpeg equivalent beyond crop/tilt fake.
- **Source Reel(s):** 2025-11-11 (1098 likes, 129 comments, 23,210 plays) https://www.instagram.com/reel/DQ76eU6gdhG/

### Skill 70 — Alpha effect removal of fake-PNG / solid backgrounds

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Apply Premiere's Alpha effect to graphics with white/black or checkerboard 'fake transparent' backgrounds to knock them out instantly.
- **Viewer effect:** Downloaded graphics/logos composite cleanly without chroma keying.
- **When to use:** Memes, logos, overlays, screen graphics.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere Pro Alpha effect (as shown)
- **Prerequisites:** Graphic where background is one solid/checker pattern.
- **What the Reels showed:** Tip stated Alpha effect immediately removes white/black background and even works on fake PNGs with checkerboard alpha backgrounds.
- **Detailed steps:** 1) Place graphic over footage. 2) Apply Alpha effect. 3) Check edges over bright and dark backgrounds. 4) Add slight choke/feather if fringe [standard practice].
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** White parts of the graphic itself get removed; checkerboard scale varies.
- **Pro tips:** Test over magenta background to spot leftover fringe [standard practice].
- **Practice exercise:** Knock out three fake-PNG graphics and composite over video.
- **Agent implementability:** High — OpenCV/Pillow luminance/checkerboard keying + alpha feather, FFmpeg overlay.
- **Source Reel(s):** 2025-11-13 (190 likes, 54 comments, 4,556 plays) https://www.instagram.com/reel/DRASh21ift9/

### Skill 71 — Search-by-song music matching

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Paste a reference song (e.g. from Spotify) into a stock library's search-by-song to find licensable soundalikes.
- **Viewer effect:** Client's temp-track vibe without copyright risk.
- **When to use:** Creator edits, ads, temp-score replacement.
- **Difficulty:** Beginner
- **Apps/tools:** Artlist search by song (as shown)
- **Prerequisites:** Reference track link/name; licence needs known [standard practice].
- **What the Reels showed:** Tip: if you need music that sounds like something you know, paste the popular song from Spotify and browse results. Same Reel: voice-clone line fix and AI video generation mentioned.
- **Detailed steps:** 1) Paste reference. 2) Filter by duration/mood/vocals [standard practice]. 3) Audition against picture. 4) Licence and replace temp track.
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Soundalike too close legally; ignoring licence territory/term [standard practice].
- **Pro tips:** Shortlist three, test each under dialogue.
- **Practice exercise:** Replace a temp track with a licensed match at same energy/BPM.
- **Agent implementability:** Medium — music library API/search; agent can analyse BPM/key with librosa to rank candidates.
- **Source Reel(s):** 2025-11-13 (190 likes, 54 comments, 4,556 plays) https://www.instagram.com/reel/DRASh21ift9/

### Skill 72 — Remote cloud filespace and camera-to-cloud team workflow

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Store project media in a cloud filespace the whole remote team edits from in Premiere; stream camera media to cloud/review so editing starts before cards arrive.
- **Viewer effect:** No drive shipping; editors, reviewers and footage converge in one place.
- **When to use:** Remote YouTube teams, multi-editor channels, fast turnaround.
- **Difficulty:** Intermediate
- **Apps/tools:** LucidLink with Adobe apps; Frame.io integration / camera-to-cloud (as shown)
- **Prerequisites:** Team roles/permissions and naming convention agreed [standard practice].
- **What the Reels showed:** Explained using LucidLink with remote team in Adobe apps: upload files, team instantly accesses/edits in Premiere; Frame.io integration to stream camera-to-cloud media directly to filespace and start viewing/editing sooner. Detail in Reels is promotional, not step-by-step.
- **Detailed steps:** 1) Create filespace + folder template. 2) Upload/ingest media. 3) Team opens same project paths. 4) Review via Frame.io links. 5) Lock/archive finished projects [standard practice].
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Two editors saving same sequence; bandwidth on 4K originals [standard practice].
- **Pro tips:** Use proxies for remote editors, originals for finishing [standard practice].
- **Practice exercise:** Set up a shared folder template and edit one clip from two locations.
- **Agent implementability:** Medium — agent can script sync/naming/proxies (FFmpeg); collaboration itself is service/GUI.
- **Source Reel(s):** 2025-10-30 (111 likes, 33 comments, 3,002 plays) https://www.instagram.com/reel/DQc3bK0kqtM/; 2025-10-16 (70 likes, 11 comments, 3,734 plays) https://www.instagram.com/reel/DP4KJSBEViZ/; 2025-10-29 (135 likes, 40 comments, 5,780 plays) https://www.instagram.com/reel/DQZbmJViZzk/

### Skill 73 — After Effects 3D camera target-layer fly-through

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Free AE script giving 3D camera controls: constant move/spin without keyframes, Target Layer tab to fly between 3D layers with one parameter, autofocus lens blur and shake presets.
- **Viewer effect:** Cinematic title fly-throughs in minutes instead of manual camera keyframing.
- **When to use:** Title sequences, product/layer showcases, lyric videos.
- **Difficulty:** Intermediate
- **Apps/tools:** After Effects + free camera script; MotionArray templates (as shown)
- **Prerequisites:** Layers arranged in 3D space with depth separation.
- **What the Reels showed:** Set each target to a 3D layer, one parameter animates camera layer-to-layer; turned on autofocus for natural lens blur, picked camera-shake preset; templates customisable for text/colour/camera preset.
- **Detailed steps:** 1) Make layers 3D, spread in Z. 2) Run script. 3) Assign targets in order. 4) Animate single fly-through parameter. 5) Enable autofocus, add shake preset. 6) Ease ends [standard practice].
- **Key settings/values:** Shown: one-parameter target animation; autofocus + shake preset toggles.
- **Common mistakes/fixes:** Layers too close in Z = flat move; shake + autofocus overdone = nausea.
- **Pro tips:** Alternate near/far layers for parallax [standard practice].
- **Practice exercise:** Fly a camera through five title layers with focus pulls.
- **Agent implementability:** Medium — MoviePy/FFmpeg scale/translate/blur per layer approximates 2.5D; true AE script GUI-only.
- **Source Reel(s):** 2025-08-19 (1887 likes, 1345 comments, 37,274 plays) https://www.instagram.com/reel/DNjWsMcN8mq/

### Skill 74 — Distant PA / airport speaker voice chain

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** GuitarSuite amp effect (Driven Box preset, amount lowered) + its built-in lowpass filter enabled and cutoff lowered + Studio Reverb Room Ambience with wet raised.
- **Viewer effect:** Voice sounds like a harsh mall/airport speaker in a big space.
- **When to use:** Announcements, flashbacks, comedy PA gags.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro GuitarSuite + Studio Reverb (as shown)
- **Prerequisites:** Clean dry voice recording.
- **What the Reels showed:** Changed GuitarSuite preset to Driven Box, lowered amount; enabled built-in lowpass filter (bypass ticked by default = disabled), lowered cutoff; added Studio Reverb Room Ambience, bumped wet; preset/wet depend on space mimicked.
- **Detailed steps:** 1) Add GuitarSuite, preset Driven Box, reduce amount. 2) Enable filter (untick bypass), lowpass, lower cutoff. 3) Add Studio Reverb, Room Ambience. 4) Raise wet to taste. 5) A/B bypass [standard practice].
- **Key settings/values:** Shown: Driven Box, Room Ambience; no numeric cutoff/wet values.
- **Common mistakes/fixes:** Forgetting bypass tick means filter does nothing (Reel flags this); reverb washing intelligibility.
- **Pro tips:** Harshness first, space second — order matters.
- **Practice exercise:** Record an announcement and make it sound like a station PA.
- **Agent implementability:** High — FFmpeg distortion (waveshaper), lowpass, aecho/reverb approximations; fully scriptable chain.
- **Source Reel(s):** 2025-08-01 (110 likes, 17 comments, 3,146 plays) https://www.instagram.com/reel/DM0QeTXtTAA/

### Skill 75 — Monster / demon voice chain

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Pitch shift down 6-7 semitones + distortion (moderate preset, time smoothing near zero) + hard limiter for hearing safety + flanger 'hell's chorus' preset with mix raised.
- **Viewer effect:** Deep, harsh, multi-voice monster from a normal recording.
- **When to use:** Halloween, villains, game/stream alerts.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro audio effects (as shown; transcript missing, details from stored summary)
- **Prerequisites:** Clean voice; limiter last in chain [standard practice].
- **What the Reels showed:** Stored summary: pitch shifter lowered 6-7 semitones, distortion with hard limiter advice, moderate preset, time smoothing near zero, flanger hell's chorus, mix raised for multiple demonic voices.
- **Detailed steps:** 1) Pitch shift -6/-7 semitones. 2) Distortion moderate, smoothing ~0. 3) Flanger hell's chorus, raise mix. 4) Hard limiter ceiling. 5) Level-match bypass [standard practice].
- **Key settings/values:** Shown values: -6 to -7 semitones; time smoothing near zero.
- **Common mistakes/fixes:** Distortion without limiter hurts ears/clips; pitch too low = unintelligible.
- **Pro tips:** Keep a dry layer underneath for intelligibility [standard practice].
- **Practice exercise:** Turn a greeting into a monster voice at two pitch settings.
- **Agent implementability:** High — FFmpeg rubberband asetrate/atempo pitch, distortion, flanger (aflanger), alimiter.
- **Source Reel(s):** 2025-07-24 (106 likes, 5 comments, 3,542 plays) https://www.instagram.com/reel/DMgHvyItk1j/

### Skill 76 — Voice-to-voice conversion and TTS voice design

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Upload a performance, choose target voice + effect, keep delivery; or type text and design voice by language/accent/speed/emotion/effect.
- **Viewer effect:** One actor becomes many characters; scratch VO becomes presentable.
- **When to use:** Sketches, animation, localisation, accessibility versions.
- **Difficulty:** Beginner
- **Apps/tools:** Artlist voice-to-voice / voiceover model (as shown)
- **Prerequisites:** Consent for voice cloning; clean source performance.
- **What the Reels showed:** Examples: showtime male with Radio effect, hushed female with Cave, assistant female with Robot; upload audio, choose voice, select effect, mimics delivery. TTS: type line, choose voice, language (21+ claimed), accent, speed, emotion, effect.
- **Detailed steps:** 1) Upload performance or type script. 2) Choose voice. 3) Set effect/emotion/speed. 4) Generate variants. 5) Edit timing to picture [standard practice].
- **Key settings/values:** Shown: 21+ languages claim; Radio/Cave/Robot effects.
- **Common mistakes/fixes:** Emotion setting fights the performance; cloned voice misuse.
- **Pro tips:** Perform exaggerated delivery — conversion preserves it.
- **Practice exercise:** Convert one line into three characters with different effects.
- **Agent implementability:** Medium — TTS/voice-conversion API; FFmpeg finishing High.
- **Source Reel(s):** 2025-07-10 (483 likes, 49 comments, 15,242 plays) https://www.instagram.com/reel/DL8PZDWNDuC/

### Skill 77 — Liquid-glass UI/title look

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Recreate Apple's liquid-glass design: Gaussian Blur + masking in Premiere (limited), After Effects for distorting reflections, or pre-made templates customised in Properties panel.
- **Viewer effect:** Frosted, refractive glass panels/titles that feel premium and current.
- **When to use:** Tech explainers, UI mockups, title cards.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro blur/mask; After Effects; Motion Array templates (as shown)
- **Prerequisites:** Background with contrast/detail to refract [standard practice].
- **What the Reels showed:** Explained Premiere blur+mask lacks nice distorting reflections achievable in After Effects; recommended templates under time crunch: import to Graphics Templates panel, customise with Properties controls.
- **Detailed steps:** 1) Duplicate background, blur copy. 2) Mask to rounded panel shape. 3) Add edge highlight/refraction layer [standard practice]. 4) Or import template, customise text/colour in Properties.
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Flat blur with no edge light reads as censor blur, not glass.
- **Pro tips:** Bright rim + slight saturation boost inside panel sells glass [standard practice].
- **Practice exercise:** Make a glass lower-third over moving footage.
- **Agent implementability:** High (approximation) — Pillow/OpenCV blur, rounded mask, edge highlight, FFmpeg composite.
- **Source Reel(s):** 2025-06-27 (191 likes, 97 comments, 7,610 plays) https://www.instagram.com/reel/DLZ92LjuSL7/

### Skill 78 — AI thumbnail sketch-to-designer handoff

**Source profile:** @premiere_gal

- **Tag:** NEW
- **What it is:** Ideate title/thumbnail with AI sketch concepts from a text prompt before production, then hand chosen sketch to a designer for final artwork.
- **Viewer effect:** Faster packaging decisions; shoot/edit with thumbnail already in mind.
- **When to use:** YouTube channels, course/product launches.
- **Difficulty:** Beginner
- **Apps/tools:** Spotter Studio AI + human designer (as shown, carousel)
- **Prerequisites:** Video concept/title options [standard practice].
- **What the Reels showed:** Team uses Spotter to ideate titles/thumbnails before producing; AI produces thumbnail sketch from prompt, sent to designer who makes actual thumbnail; top image AI sketch, bottom final; stated not sponsored.
- **Detailed steps:** 1) Prompt several thumbnail concepts. 2) Pick composition/expression. 3) Brief designer with sketch. 4) Shoot matching facial expression/props [standard practice]. 5) A/B test finals.
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** AI sketch promises a moment not in video = clickbait mismatch.
- **Pro tips:** Decide thumbnail before filming so expression/props match.
- **Practice exercise:** Sketch three thumbnails for one video idea, pick by small-size readability.
- **Agent implementability:** Medium — image-generation API + Pillow text/layout; judgement human/LLM.
- **Source Reel(s):** 2025-05-27 (328 likes, 133 comments) https://www.instagram.com/p/DKKvb7itUlx/

### Skill 79 — Kishotenketsu four-part story structure

**Source profile:** @adamwienckowski

- **What it is:** A conflict-light structure: Ki introduce people/setting, Sho develop without major change, Ten introduce an unexpected turn, Ketsu resolve its consequences.
- **Viewer effect:** Curiosity without a villain; the twist recontextualises a calm setup.
- **When to use:** Short explainers, biographies, product stories where conflict feels forced.
- **Difficulty:** Beginner
- **Apps/tools:** Any editor; writing tool
- **Prerequisites:** A subject with one surprising turn
- **What the Reel(s) showed:** Two near-identical Reels walk the four stages with labelled on-screen cards; caption expands each stage.
- **Detailed steps:**
  1. Write one sentence per stage before scripting
  2. Ki: establish who/where and normal state in first ~15%
  3. Sho: add detail/stakes, no new direction
  4. Ten: place the unexpected fact/event around 55-70%
  5. Ketsu: show consequence/payoff, end on resolution not summary
- **Key settings/values:** No numeric settings in Reel. [standard practice] 15/35/25/25% runtime split is a starting template, not his stated ratio.
- **Common mistakes/fixes:** Making Ten a random shock unrelated to Ki; spending so long in Sho the twist arrives after viewers leave.
- **Pro tips:** His sports-story Reels effectively use this shape: normal world, build, absurd turn, consequence.
- **Practice exercise:** Re-outline a 45s story into 4 labelled beats; cut any line that fits no beat.
- **Agent implementability:** High — Agent can template scripts/storyboards as JSON beats, generate VO/captions per beat, and assemble with FFmpeg/MoviePy; judgement of twist quality needs LLM/human review.
- **Source Reel(s):**
  - 2024-07-19 · 40,875 likes · 131 comments · 644,820 plays · https://www.instagram.com/reel/C9m90V9uCYC/
  - 2024-11-13 · 23,709 likes · 70 comments · 364,324 plays · https://www.instagram.com/reel/DCUekqESCDE/

### Skill 80 — Kuleshov-effect juxtaposition editing

**Source profile:** @adamwienckowski

- **What it is:** Meaning is created by cutting a neutral reaction shot against different context shots; audience infers emotion/intent.
- **Viewer effect:** Viewer feels hunger/love/grief from the same face depending on the inserted shot.
- **When to use:** Montage, ads, comedy, implying emotion without dialogue, B-roll storytelling.
- **Difficulty:** Intermediate
- **Apps/tools:** Any editor
- **Prerequisites:** Neutral reaction clip + 2-3 context clips
- **What the Reel(s) showed:** Explains the century-old experiment: same neutral face read differently after soup, a woman, and a coffin imagery; power is in the gap between shots.
- **Detailed steps:**
  1. Shoot/find a genuinely neutral reaction
  2. Cut reaction -> context object/event -> reaction (or context -> reaction)
  3. Hold each shot long enough to register, no explanatory caption
  4. Test with viewers: ask what the person feels
  5. Swap context to change meaning without reshooting
- **Key settings/values:** No settings stated. [standard practice] 0.8-2s per shot for short-form; keep eyeline/screen direction consistent.
- **Common mistakes/fixes:** Using an already-expressive face (kills ambiguity); adding music/text that over-explains.
- **Pro tips:** Pair with his hook work: context shot can be the curiosity trigger.
- **Practice exercise:** Edit one neutral face against 3 contexts; show to 5 people and record inferred emotions.
- **Agent implementability:** Medium — FFmpeg/MoviePy assembly is trivial; selecting semantically contrasting context clips needs vision/LLM scoring and human taste check.
- **Source Reel(s):**
  - 2024-08-30 · 5,600 likes · 61 comments · 72,956 plays · https://www.instagram.com/reel/C_TV4gxuvmk/

### Skill 81 — Emotion-led hook + five-person clarity test

**Source profile:** @adamwienckowski

- **What it is:** Hook must trigger curiosity, desire, or fear, and be interpreted identically by five test viewers; on-screen text should differ from spoken words to add a second information channel.
- **Viewer effect:** Instant comprehension plus an emotional reason to stay.
- **When to use:** Every short-form opening, titles, thumbnails/covers.
- **Difficulty:** Beginner
- **Apps/tools:** Writing tool; any editor for text layer
- **Prerequisites:** A draft hook in spoken + text form
- **What the Reel(s) showed:** Two Reels define the three emotions; a collab clip adds the five-person same-interpretation test and divergent on-screen text (caption).
- **Detailed steps:**
  1. Draft hook, label its emotion: curiosity/desire/fear
  2. Write a shorter, non-identical on-screen version
  3. Show first 3 seconds to 5 people, ask what they expect
  4. Rewrite until interpretations converge
  5. Check promise is paid off in video
- **Key settings/values:** 5 testers; 20-second advice format in collab. No retention numbers stated.
- **Common mistakes/fixes:** Clever-but-ambiguous wording; text duplicating speech word-for-word; fear hooks with no payoff.
- **Pro tips:** Duplicates performed differently (see overview), so test hook variants rather than assuming one winner.
- **Practice exercise:** Write 3 hooks for one video, one per emotion; clarity-test each.
- **Agent implementability:** High — Agent can generate/score hook variants with an LLM rubric (emotion, clarity, payoff) and render text overlays via Pillow/FFmpeg; human panel still best for final test.
- **Source Reel(s):**
  - 2024-08-11 · 880 likes · 13 comments · 19,767 plays · https://www.instagram.com/reel/C-h-KOpuxj1/
  - 2025-02-04 · 235 likes · 7 comments · 9,172 plays · https://www.instagram.com/reel/DFqR4YSP2hD/
  - 2024-08-22 · 238 likes · 7 comments · 11,684 plays · https://www.instagram.com/reel/C--mMaEJJy-/

### Skill 82 — BENS hook formula (Big, Easy, New, Safe)

**Source profile:** @adamwienckowski

- **What it is:** Educational hook promises a Big outcome, makes it feel Easy, approaches from a New angle, and gives Safety/proof it works.
- **Viewer effect:** Reduces perceived effort and risk while raising payoff.
- **When to use:** Tutorials, how-to, transformation content.
- **Difficulty:** Beginner
- **Apps/tools:** Writing tool
- **Prerequisites:** A teachable outcome + proof
- **What the Reel(s) showed:** Breaks down viral educational examples into the four elements and invites viewers to write a hook using all four.
- **Detailed steps:**
  1. State big outcome concretely
  2. Add ease cue (time, steps, beginner, no gear)
  3. Add new angle (constraint, reversal, starting from zero)
  4. Add safety: proof, credentials, before/after, guarantee of method
  5. Compress to one spoken line + shorter text
- **Key settings/values:** 4 elements; no numeric settings stated.
- **Common mistakes/fixes:** Big claim with no proof (clickbait); easy claim contradicted by complex tutorial.
- **Pro tips:** Combine with emotion triad: BENS usually drives desire/curiosity.
- **Practice exercise:** Rewrite a weak tutorial title four times, adding one BENS element each pass.
- **Agent implementability:** High — LLM checklist scoring + template generation; fully agent-implementable as a script QA gate.
- **Source Reel(s):**
  - 2024-06-07 · 508 likes · 21 comments · 15,296 plays · https://www.instagram.com/reel/C77EyGeud8k/

### Skill 83 — Scriptwriting system: structure, one-line spacing, readability, rest

**Source profile:** @adamwienckowski

- **What it is:** Start from a structure (e.g. hook + 3 points + quick ending, or 3-act), write one line at a time double-spaced, check readability toward middle-school level, rest draft ~2 hours before revising.
- **Viewer effect:** Faster drafting, spoken clarity, fewer tongue-twisters.
- **When to use:** Talking-head, explainer, VO scripts.
- **Difficulty:** Beginner
- **Apps/tools:** Docs + Hemingway App (shown)
- **Prerequisites:** Topic/outline
- **What the Reel(s) showed:** Shows hook/3-points/end structure, double-spaced one-line writing, Hemingway grade/readability readout, and a 2-hour break before improving draft. Transcript is partly garbled; on-screen text clarifies steps.
- **Detailed steps:**
  1. Pick structure before sentences
  2. One idea per line, double-space the doc
  3. Read aloud; cut lines that need a second breath
  4. Check readability; aim middle-school range per Reel
  5. Rest ~2 hours, then revise hook and ending first
- **Key settings/values:** Hemingway screenshot in Reel shows grade 9 / reading ease 88 for that draft (example, not a target he states); rest = 2 hours.
- **Common mistakes/fixes:** Writing paragraphs meant for reading, not speaking; polishing sentences before structure works.
- **Pro tips:** One-line format maps directly to caption/VO segments in an agent pipeline.
- **Practice exercise:** Script 150 words one-line-per-beat; run readability; record after a break.
- **Agent implementability:** High — Agent: LLM drafting + textstat readability + segment-per-line JSON for TTS/captions; trivially automatable.
- **Source Reel(s):**
  - 2024-10-03 · 1,118 likes · 24 comments · 24,409 plays · https://www.instagram.com/reel/DAqhvoDATlq/

### Skill 84 — Storyboarding and shot-list previsualisation

**Source profile:** @adamwienckowski

- **What it is:** Plan visuals before shooting with a storyboard template and shot list so the edit is known before camera rolls.
- **Viewer effect:** Fewer missing shots, faster edit, visual variety by design.
- **When to use:** Any planned shoot, ads, narrative shorts.
- **Difficulty:** Beginner
- **Apps/tools:** Storyboard template (his free template promoted); paper/Notion
- **Prerequisites:** Script
- **What the Reel(s) showed:** Two carousel posts promote a beginner storyboard template (slides not transcribed, so internal template fields are unverified); Reels show script+storyboard then shot-list as steps 5-6 of his 8-step process, and planning as a habit.
- **Detailed steps:**
  1. Break script into beats
  2. Sketch/assign a frame per beat: shot size, angle, action
  3. List props/location/audio per shot
  4. Order shots for efficient shooting, not story order
  5. Tick off on set; note pickups immediately
- **Key settings/values:** No settings stated; carousel slide content unavailable in this audit — do not attribute specific template fields to him.
- **Common mistakes/fixes:** Storyboard as decoration with no shot-size variety; planning visuals that don't serve script beats.
- **Pro tips:** He repeatedly frames planning as the differentiator vs throwing videos together.
- **Practice exercise:** Storyboard a 30s video in 6 frames; shoot only listed shots; compare edit time.
- **Agent implementability:** High — Agent can generate storyboard tables/prompts per beat and shot lists from a script; image generation optional via Pillow placeholders or image model.
- **Source Reel(s):**
  - 2025-01-22 · 4,083 likes · 32 comments · https://www.instagram.com/p/DFIgGJmP4IC/
  - 2024-07-03 · 2,494 likes · 36 comments · https://www.instagram.com/p/C8-czI2SjdK/
  - 2024-05-05 · 4,077 likes · 2,337 comments · 82,979 plays · https://www.instagram.com/reel/C6mEbbYxk9z/
  - 2024-05-07 · 1,959 likes · 261 comments · 45,191 plays · https://www.instagram.com/reel/C6rnJLQuVJW/

### Skill 85 — Topic-Concept-Idea diagnostic

**Source profile:** @adamwienckowski

- **What it is:** Separate Topic (broad subject: does audience care?), Concept (unique angle: is it interesting?), Idea (specific execution: is it clear?) before blaming algorithm.
- **Viewer effect:** Pinpoints why a video flopped and what to fix.
- **When to use:** Pre-production QA, post-mortems, idea selection.
- **Difficulty:** Beginner
- **Apps/tools:** Notebook/Notion
- **Prerequisites:** A video idea or flop to analyse
- **What the Reel(s) showed:** Notebook walkthrough defines the three layers with a pizza-video example; caption notes ChatGPT helped generate the framework topic.
- **Detailed steps:**
  1. Write topic in 2-3 words; evidence audience cares?
  2. Write concept as angle/constraint; would a stranger click?
  3. Write idea as exact execution; can it be explained in one line?
  4. Fix weakest layer first; retest
  5. Only then consider packaging/algorithm factors
- **Key settings/values:** 3 questions; no numeric thresholds stated.
- **Common mistakes/fixes:** Treating a topic as an idea ('make a cooking video'); changing execution when angle is dull.
- **Pro tips:** Use as a gate before scripting in an agent workflow.
- **Practice exercise:** Score 5 past videos 1-5 on each layer; correlate with views.
- **Agent implementability:** High — LLM rubric scoring with stored rationale; fully automatable as an idea-triage step.
- **Source Reel(s):**
  - 2024-10-14 · 373 likes · 20 comments · 12,389 plays · https://www.instagram.com/reel/DBHsU1BSVLj/

### Skill 86 — Idea-generation research system

**Source profile:** @adamwienckowski

- **What it is:** Combine AI prompts, incognito-mode YouTube browsing for unbiased niche hits, journaling personal experience, and Reddit audience questions; plus run-walk dictation and a ChatGPT prompt to pick among ideas.
- **Viewer effect:** Steady pipeline of audience-backed, personal ideas.
- **When to use:** Content planning, avoiding blank-page starts.
- **Difficulty:** Beginner
- **Apps/tools:** ChatGPT, YouTube incognito, Reddit, journal/phone notes
- **Prerequisites:** Niche definition
- **What the Reel(s) showed:** One Reel lists ChatGPT trending-topic prompts, incognito YouTube, journaling, Reddit questions (caption says 5 techniques; 4 are visible in stored text). Others add run-walk idea dictation and using a prompt to choose an idea with a 5-point script check.
- **Detailed steps:**
  1. Prompt AI for audience pains/trends, treat as raw material
  2. Browse niche in incognito; save outliers, note angle
  3. Mine Reddit/forum questions verbatim as topics
  4. Journal personal stories weekly; run-walk and dictate
  5. Score with Topic-Concept-Idea before scripting
- **Key settings/values:** No settings stated. Fifth technique not recoverable from transcript/on-screen text — flagged, not invented.
- **Common mistakes/fixes:** Copying outlier topics without a personal angle; AI ideas with no audience evidence.
- **Pro tips:** Input-based rewards (celebrate 100th post, not follower count) keep pipeline running.
- **Practice exercise:** Generate 20 ideas (5 per source), score, script top 3.
- **Agent implementability:** Medium — Agent can do LLM ideation + web/forum search where permitted; incognito browsing and personal journaling are human inputs.
- **Source Reel(s):**
  - 2024-09-18 · 334 likes · 3 comments · 12,679 plays · https://www.instagram.com/reel/DAEyMbHSC_x/
  - 2024-05-02 · 1,441 likes · 383 comments · 30,071 plays · https://www.instagram.com/reel/C6ewxmvu3DP/
  - 2024-07-12 · 2,355 likes · 229 comments · 62,700 plays · https://www.instagram.com/reel/C9U0QMxOkAY/

### Skill 87 — Logline: Problem-Intention-Obstacle-Solution

**Source profile:** @adamwienckowski

- **What it is:** Compress story to a logline roadmap: a problem, intention to overcome it, obstacle, solution; start from what you already have to birth the idea.
- **Viewer effect:** Clear narrative spine; edit decisions become obvious.
- **When to use:** YouTube videos, ads, case studies, sports stories.
- **Difficulty:** Intermediate
- **Apps/tools:** Writing tool
- **Prerequisites:** Subject + stakes
- **What the Reel(s) showed:** Two Reels summarising Dan Mace's masterclass: logline as roadmap from idea to execution, four-part problem/intention/obstacle/solution, 400+ hours editing over ~3 months for that production. This is Adam curating Mace, not Adam's own coined method.
- **Detailed steps:**
  1. List assets/access you already have
  2. Write problem in one clause
  3. Intention: what protagonist wants
  4. Obstacle: what blocks it, escalating
  5. Solution/payoff; check each scene serves a beat
- **Key settings/values:** 400+ hours / 3 months describes the masterclass production, not a recommended budget.
- **Common mistakes/fixes:** Logline as topic label with no obstacle; solution unearned by obstacle.
- **Pro tips:** Maps cleanly onto Kishotenketsu Ten/Ketsu if conflict-light version needed.
- **Practice exercise:** Write loglines for 3 favourite videos; identify obstacle in each.
- **Agent implementability:** High — LLM template + beat sheet generation; agent can enforce logline presence before scripting.
- **Source Reel(s):**
  - 2024-05-28 · 85,416 likes · 240 comments · 1,947,293 plays · https://www.instagram.com/reel/C7hllRsOwMr/
  - 2024-11-20 · 17,654 likes · 125 comments · 530,174 plays · https://www.instagram.com/reel/DCmdGDSuIR5/

### Skill 88 — Dual-story braid (personal + process)

**Source profile:** @adamwienckowski

- **What it is:** Tell two stories at once — e.g. a personal story and a recipe/process — and tie them together at the end; exemplified by creators he recommends, alongside personality-led episodic and cinematic-emotion styles.
- **Viewer effect:** Retention: two open loops, emotional payoff when they converge.
- **When to use:** Cooking, DIY, business, transformation content.
- **Difficulty:** Intermediate
- **Apps/tools:** Any editor
- **Prerequisites:** Two parallel threads with a shared theme
- **What the Reel(s) showed:** Recommends three short-form storytellers: episodic personality-led, cinematic emotion-led, and dual-story (personal + recipe) that converges at the end. Observation of others' work, not a step tutorial.
- **Detailed steps:**
  1. Pick process thread with clear steps
  2. Pick personal thread with same theme/stakes
  3. Alternate beats; end each segment on a small open loop
  4. Converge: process result resolves personal thread
  5. Cut any beat serving neither thread
- **Key settings/values:** No settings stated. [standard practice] alternate every 5-10s in short-form.
- **Common mistakes/fixes:** Two unrelated stories stapled together; convergence forced in last line only.
- **Pro tips:** Voiceover can carry personal thread while visuals carry process.
- **Practice exercise:** Outline a 60s video in two columns; mark convergence beat.
- **Agent implementability:** Medium — Agent can structure two-track scripts and interleave segments in MoviePy/FFmpeg; thematic convergence needs LLM/human judgement.
- **Source Reel(s):**
  - 2024-09-25 · 1,358 likes · 24 comments · 32,705 plays · https://www.instagram.com/reel/DAWV8oNyCAC/

### Skill 89 — Music restructuring: duplicate section + riser to hit the hook

**Source profile:** @adamwienckowski

- **What it is:** Edit the song itself: choose a start point matching action, duplicate a section to delay the drop, add a riser so musical payoff lands at end of first clip/hook.
- **Viewer effect:** Bigger impact; music feels composed for the video.
- **When to use:** Talking-head intros, montages, ads where track structure fights pacing.
- **Difficulty:** Intermediate
- **Apps/tools:** DaVinci/Premiere/CapCut (app not named in Reel)
- **Prerequisites:** Music track with identifiable sections; waveform view
- **What the Reel(s) showed:** Shows first clip + song, identifies interrupting section, duplicates a section and adds a riser so the line lands with impact. App not named in transcript — not attributed here.
- **Detailed steps:**
  1. Mark hook end frame where impact should land
  2. Find track's drop/chorus; measure gap
  3. Duplicate a loopable bar/section to fill gap
  4. Add riser/SFX into the hit
  5. Crossfade edits on beat; check in headphones and phone speaker
- **Key settings/values:** No BPM/dB values stated. [standard practice] 5-15ms micro-fades on music edits to avoid clicks.
- **Common mistakes/fixes:** Looping a section with vocals/melody that obviously repeats; riser louder than voice.
- **Pro tips:** Choose song while driving/planning (his pipeline) so structure is known before edit.
- **Practice exercise:** Take one track, create 15s and 30s versions hitting a fixed frame.
- **Agent implementability:** High — FFmpeg/MoviePy: beat detection (librosa), segment duplication, riser overlay, loudness normalisation — fully codeable.
- **Source Reel(s):**
  - 2024-05-10 · 804 likes · 26 comments · 19,407 plays · https://www.instagram.com/reel/C6zG8g6OBGn/
  - 2024-07-12 · 2,355 likes · 229 comments · 62,700 plays · https://www.instagram.com/reel/C9U0QMxOkAY/

### Skill 90 — Automatic silence/pause removal (DaVinci, CapCut, Premiere)

**Source profile:** @adamwienckowski

- **What it is:** Use transcription-based deletion: DaVinci audio transcription -> remove silent portions -> select all -> append; CapCut transcript panel with options checked -> delete; Premiere Text panel -> pauses -> delete all.
- **Viewer effect:** Tighter pacing, minutes saved vs manual cutting.
- **When to use:** Talking-head, podcasts, interviews, VO.
- **Difficulty:** Beginner
- **Apps/tools:** DaVinci Resolve, CapCut, Premiere Pro (all shown)
- **Prerequisites:** Clean speech audio
- **What the Reel(s) showed:** Step-by-step for all three apps in one Reel; also 'cut out pauses' in his rapid pipeline Reel. Exact checkbox labels in CapCut/Premiere are partly visual-only in stored text.
- **Detailed steps:**
  1. Import clip; run transcription
  2. Review detected silences/pauses
  3. Delete/remove silent portions in bulk
  4. Append/build timeline from remaining segments
  5. Spot-check joins; restore breaths where robotic
- **Key settings/values:** No threshold values stated. [standard practice] keep 80-150ms handles around speech in code pipelines.
- **Common mistakes/fixes:** Deleting every breath -> unnatural, fatiguing pace; trusting transcript on overlapping speech.
- **Pro tips:** Do silence removal before captions/music so timings settle once.
- **Practice exercise:** Process a 2-minute talking clip both ways; compare time and naturalness.
- **Agent implementability:** High — FFmpeg silencedetect + segment concat, or Whisper word timestamps with gap threshold; classic agent task.
- **Source Reel(s):**
  - 2024-03-21 · 7,788 likes · 96 comments · 178,574 plays · https://www.instagram.com/reel/C4yInejL4jD/
  - 2024-07-12 · 2,355 likes · 229 comments · 62,700 plays · https://www.instagram.com/reel/C9U0QMxOkAY/

### Skill 91 — Background-noise removal and voice isolation (Premiere, DaVinci, CapCut)

**Source profile:** @adamwienckowski

- **What it is:** Premiere: Essential Sound dialogue -> Repair -> Reduce Noise dial, plus de-rumble/de-hum for wind. DaVinci Studio (paid): isolate clip on own track, Fairlight Voice Isolation. CapCut: Reduce Noise for hum/hiss; Voice Isolation (Pro) for music/background.
- **Viewer effect:** Intelligible voice from loud locations.
- **When to use:** Location shoots, interviews, UGC cleanup.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere Pro, DaVinci Resolve Studio, CapCut PC/Pro (as stated)
- **Prerequisites:** Speech clip; paid tiers for DaVinci/CapCut isolation per Reel
- **What the Reel(s) showed:** Compares all three apps, notes paid-version limits, windy-clip extras in Premiere.
- **Detailed steps:**
  1. Duplicate audio before processing
  2. Premiere: dialogue tag, Repair, raise Reduce Noise gradually
  3. DaVinci: solo track, Fairlight Voice Isolation, fine-tune
  4. CapCut: Reduce Noise first, Voice Isolation if needed
  5. A/B at matched loudness; back off if voice turns watery
- **Key settings/values:** No dial values stated — 'further = more reduction'. [standard practice] start low, increase until noise drops, then back off ~10%.
- **Common mistakes/fixes:** Maxing reduction -> artefacts; processing music bed together with voice.
- **Pro tips:** Record 10s room tone [standard practice] for later matching.
- **Practice exercise:** Record voice near fan/traffic; clean in one app; blind A/B.
- **Agent implementability:** Medium — Code: RNNoise/DeepFilterNet/Demucs via Python + FFmpeg; quality varies, needs listening QA. GUI tools remain reference.
- **Source Reel(s):**
  - 2024-06-12 · 1,165 likes · 14 comments · 31,285 plays · https://www.instagram.com/reel/C8II5uju9jr/

### Skill 92 — Phrase-search movie/TV clip sourcing (PlayPhrase.me)

**Source profile:** @adamwienckowski

- **What it is:** Type a phrase, get every film/TV clip containing it, download the matching clip for reaction/B-roll use.
- **Viewer effect:** Instant pop-culture reaction shots matched to script lines.
- **When to use:** Memes, explainers, reaction inserts. Rights: downloaded clips are third-party copyrighted material — Reel does not address licensing; agent must flag rights/permission before commercial use.
- **Difficulty:** Beginner
- **Apps/tools:** PlayPhrase.me (named)
- **Prerequisites:** Script line/phrase to match
- **What the Reel(s) showed:** Shows phrase search, results list, download button; 281K plays, one of his stronger tutorial performers.
- **Detailed steps:**
  1. Write exact phrase from script
  2. Search; preview matches for tone/context
  3. Download chosen clip
  4. Trim to reaction beat; caption if needed
  5. Verify rights/fair-use basis before publishing [standard practice]
- **Key settings/values:** No settings stated.
- **Common mistakes/fixes:** Using clips commercially without rights check; context of original scene undermining message.
- **Pro tips:** Keep a local library of cleared reaction clips instead of re-downloading.
- **Practice exercise:** Find 3 phrase-matched reactions for a script; note rights status of each.
- **Agent implementability:** Medium — Search/download automation is possible but rights verification is human/legal; agent should prefer licensed stock and log provenance.
- **Source Reel(s):**
  - 2024-03-30 · 9,076 likes · 70 comments · 281,011 plays · https://www.instagram.com/reel/C5KO0r4L3Y-/

### Skill 93 — Trending-audio and SFX resource workflow

**Source profile:** @adamwienckowski

- **What it is:** Use 4K Video Downloader to save trending song audio from YouTube for edits; Sound Cue to search SFX and drag into timeline; a PNG-saving resource is mentioned but its name is lost in transcript. Rights: Reel does not address music licensing — flag before use.
- **Viewer effect:** Access to trending sounds and quick SFX.
- **When to use:** Short-form edits needing current audio. Prefer platform licensed audio libraries [standard practice].
- **Difficulty:** Beginner
- **Apps/tools:** 4K Video Downloader, Sound Cue (named); YouTube
- **Prerequisites:** Song/SFX target
- **What the Reel(s) showed:** Two Reels: step-by-step trending-audio download, and free-resources list including Sound Cue drag-to-timeline. First resource name missing in transcript — flagged.
- **Detailed steps:**
  1. Identify trending track
  2. Copy video URL into downloader; choose audio-only
  3. Import, trim to hook/drop
  4. Search SFX by keyword in Sound Cue; drag to timeline
  5. Log source/licence for every asset [standard practice]
- **Key settings/values:** No format/bitrate settings stated.
- **Common mistakes/fixes:** Copyright strikes/muted Reels from unlicensed audio; low-quality rips.
- **Pro tips:** Platform's own audio library keeps trending sound with licence attached [standard practice].
- **Practice exercise:** Build a licensed SFX folder: riser, whoosh, pop, ding, ambience.
- **Agent implementability:** Medium — yt-dlp/FFmpeg can extract audio, but agent must enforce licensing policy and provenance logging; SFX library management is codeable.
- **Source Reel(s):**
  - 2024-07-21 · 769 likes · 19 comments · 28,519 plays · https://www.instagram.com/reel/C9sB6cPuht8/
  - 2024-08-02 · 1,251 likes · 7 comments · 34,464 plays · https://www.instagram.com/reel/C-LwqBdyTMG/

### Skill 94 — Phone as monitor, QC screen, and teleprompter

**Source profile:** @adamwienckowski

- **What it is:** Canon Camera Connect / Sony Monitor+ turns phone into external monitor; before export, check colour/audio on phone; magic-arm mount phone as script reader.
- **Viewer effect:** Solo-creator confidence; catches phone-playback problems pre-publish.
- **When to use:** Solo shoots, talking-head, client work.
- **Difficulty:** Beginner
- **Apps/tools:** Canon Camera Connect, Monitor+ (Sony), magic arm
- **Prerequisites:** Phone + camera
- **What the Reel(s) showed:** Three phone uses in one Reel, including pre-export phone QC of colours and audio.
- **Detailed steps:**
  1. Pair camera app; mount phone where eyeline stays natural
  2. Frame/focus check on larger screen
  3. Export draft; watch on phone speaker + brightness
  4. Note colour/audio issues; fix in timeline
  5. Mount phone near lens as prompter for scripted lines
- **Key settings/values:** No settings stated.
- **Common mistakes/fixes:** Eyeline drifting to monitor; trusting phone colour as reference grade.
- **Pro tips:** Phone QC is also his implicit final check for captions legibility [standard practice].
- **Practice exercise:** Shoot one clip with/without phone monitor; compare framing errors.
- **Agent implementability:** Low — Mostly hardware/GUI workflow; agent can automate export of QC preview + loudness/colour checks, not the shoot itself.
- **Source Reel(s):**
  - 2024-05-06 · 3,590 likes · 45 comments · 82,728 plays · https://www.instagram.com/reel/C6pdNYSLY0z/

### Skill 95 — Reference mashup: steal one element from many, add twist

**Source profile:** @adamwienckowski

- **What it is:** Don't copy one creator; take one specific element each from many sources, mash into your own thing; test hooks/formats/editing techniques borrowed from other niches.
- **Viewer effect:** Original-feeling work with proven components.
- **When to use:** Format development, avoiding clone content.
- **Difficulty:** Intermediate
- **Apps/tools:** Saved-posts/reference library
- **Prerequisites:** Reference collection
- **What the Reel(s) showed:** Responds to a copied viral video with steal-like-an-artist advice; growth Reels add: never make from thin air, test a hook/format/technique from someone else, add own twist, study best creators' formats.
- **Detailed steps:**
  1. Save references with note: which single element to borrow
  2. Borrow max one element per source
  3. Combine 3+ elements from different niches
  4. Add personal twist/story
  5. Credit/inspiration-check before posting
- **Key settings/values:** No settings stated.
- **Common mistakes/fixes:** Copying hook+structure+visuals from one video = clone; borrowing without understanding why it worked.
- **Pro tips:** His duplicate/repost pattern shows testing variants is part of method.
- **Practice exercise:** Take hook structure from A, visual style from B, topic from C; make one video.
- **Agent implementability:** Medium — Agent can maintain reference library, tag elements, and generate mashup briefs; originality judgement needs human review.
- **Source Reel(s):**
  - 2024-07-25 · 6,160 likes · 76 comments · 110,843 plays · https://www.instagram.com/reel/C93FRqHywP4/
  - 2024-06-26 · 557 likes · 37 comments · 15,810 plays · https://www.instagram.com/reel/C8sbOD1PBiJ/
  - 2024-07-02 · 6,853 likes · 84 comments · 128,923 plays · https://www.instagram.com/reel/C873xdzSMQg/

### Skill 96 — Top-down lighting build for small studio

**Source profile:** @adamwienckowski

- **What it is:** Plan lights top-down for a tiny room: tube lights (Nanlite PavoTube II 30X named in caption) on poles/clamps for main + top-down shots, colour ambient for background. Sponsored/gifted gear context.
- **Viewer effect:** Cinematic small-room look, coloured background separation.
- **When to use:** Home studio, talking-head, product shots.
- **Difficulty:** Intermediate
- **Apps/tools:** Nanlite tubes, vari-pole/clamps (named)
- **Prerequisites:** Small room, mounting points
- **What the Reel(s) showed:** Office-build episode shows layout planning, pole/clamp assembly, final rainbow/ambient result; a separate Reel demos a gifted light. Evidence is showcase-grade, not a settings tutorial.
- **Detailed steps:**
  1. Sketch room top-down; mark camera/subject/lights
  2. Key light soft and close; tubes for background colour
  3. Mount overhead for top-down shots
  4. Balance exposure for skin first, colour second
  5. Save positions with tape marks for repeatability [standard practice]
- **Key settings/values:** No Kelvin/intensity values stated — none attributed.
- **Common mistakes/fixes:** Coloured light spilling onto skin; buying gear before planning layout.
- **Pro tips:** Consistent background becomes recognisable brand frame.
- **Practice exercise:** Light one talking-head setup three ways; photograph layout each time.
- **Agent implementability:** Low — Physical production; agent can generate layout diagrams/checklists only.
- **Source Reel(s):**
  - 2024-04-24 · 307 likes · 25 comments · 11,717 plays · https://www.instagram.com/reel/C6JnF2vLBL0/
  - 2024-05-22 · 404 likes · 5 comments · 15,983 plays · https://www.instagram.com/reel/C7RZ6Aau1vk/

### Skill 97 — Infinite-echo motion trail

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Stack delayed, fading copies of a moving subject behind itself so motion leaves a glowing echo trail.
- **Viewer effect:** Dreamy, high-energy trail behind a rider/vehicle; subject stays readable while movement is exaggerated.
- **When to use:** Bike/car/dance clips with clear lateral or forward motion; hero intro or beat drop.
- **Difficulty:** Easy (preset) / Medium (manual)
- **Apps/tools:** CapCut Effects (Pro) as shown; [standard practice] any editor with frame-delay blending
- **Prerequisites:** One short clip (about 1.85s shown) with a distinct subject; optional second clip for cut point.
- **What the Reels showed:** Reel evidence: two rider clips trimmed on timeline, Effects > Pro, search around blur, select 'Infinite Echoes', adjust parameters, replay result. Flow 3 graph also visible on screen.

**Detailed steps:**
1. Import clip, trim to the strongest motion (1.5–2.5s).
2. Duplicate/split at the beat where the echo should start.
3. Effects > search 'Infinite Echoes' (Pro section shown); apply to the segment, not the whole Reel.
4. Adjust effect sliders until 3–6 echoes are visible but the subject edge is still sharp [standard practice: start mid-range].
5. Add easing graph (Flow 3 visible) to the scale/position if zooming, so trail and camera move together.
6. Export a test and check echoes do not smear over faces/logos.

- **Key settings/values:** Reel: clip ~1.85s, Flow 3 visible; exact effect slider values not legible in stored text. [standard practice] echo spacing 2–4 frames, opacity falloff 70%→10%.
- **Common mistakes/fixes:** Applying to a static shot (no trail forms); too much intensity turning subject to mush; echo over busy background.
- **Pro tips:** Use a plain/dark background; freeze the final pose for 0.3s so the trail collapses into a clean hero frame.
- **Practice exercise:** Film a hand/bike passing left-to-right in 2s; make versions with 3, 5 and 8 echoes and compare readability.
- **Agent implementability:** High — OpenCV/MoviePy: keep a ring buffer of past frames, composite subject mask (or whole frame at low alpha) with exponential decay; FFmpeg tmix/ lagfun-style blending for a quick version.

**Source Reel(s):**
- 2026-12-21 · Infinity Echo Effects Tutorial · 63 likes, 2 comments, 4,949 plays · https://www.instagram.com/reel/DhNq0uZxEQS/

### Skill 98 — Localized detail isolation & enhancement (logo / wheel)

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Brush-cutout just an emblem, logo or wheel from a duplicate layer, then apply neon contour, light sweep, glow or zoom only to that detail while the rest of the car stays normal.
- **Viewer effect:** Premium product-ad feel: badge gleams, wheel pulses neon, viewer notices craftsmanship detail.
- **When to use:** Car/bike close-ups, brand/logo hero shots, before/after detailing content.
- **Difficulty:** Medium
- **Apps/tools:** CapCut Customized cutout > Brush/Quick brush, Effects search 'neon'/'glow'/'light sweep', Graphs Ease Out/Cubic In
- **Prerequisites:** Sharp close-up where detail fills enough frame to brush accurately; duplicate layer.
- **What the Reels showed:** Reels show: duplicate 1–2s clip, customized cutout brush painted over wheel/logo, background removed leaving detail on black, then Neon Contour (wheel), Light Sweep (Mustang emblem), Glow (logo), or resize+graph zoom on isolated wheel.

**Detailed steps:**
1. Duplicate clip as overlay, frame-aligned.
2. Customized cutout > Brush; paint only the emblem/wheel; erase spill with quick erase.
3. Confirm cutout; keep overlay exactly over original detail.
4. Effects on overlay only: Neon Contour for outline pulse, Light Sweep for chrome shine, Glow for emitted light.
5. Animate overlay scale 100→108% with Ease Out/Cubic In if zooming; keep base static.
6. Feather/opacity-check edges at 200% zoom before export [standard practice].

- **Key settings/values:** Reel: 1s wheel clip, 2s logo clip; graph names above; slider values not legible. [standard practice] glow radius small, sweep duration 0.6–1.0s.
- **Common mistakes/fixes:** Brush including bodywork so glow bleeds; overlay drifting off the detail; neon colour clashing with car paint.
- **Pro tips:** Shoot detail straight-on; a slight dark vignette on base layer makes the treated detail pop more.
- **Practice exercise:** Isolate a watch/logo/shoe emblem and make three versions: shine, neon outline, glow pulse.
- **Agent implementability:** High — Pillow/OpenCV: manual or SAM-style mask of detail region, then glow = blurred brightened mask composite, sweep = moving gradient clipped to mask, neon = edge detection (Canny) coloured + blur.

**Source Reel(s):**
- 2026-12-17 · Neon Wheel Transition Tutorial · 92 likes, 0 comments, 6,795 plays · https://www.instagram.com/reel/DhDdIakRpA6/
- 2026-12-16 · Logo shining Effects Tutorial · 348 likes, 0 comments, 13,129 plays · https://www.instagram.com/reel/DhA6rGxxA_I/
- 2026-11-01 · Wheel Zoom effects Tutorial · 134 likes, 0 comments, 8,476 plays · https://www.instagram.com/reel/DfM9TdyxI5L/
- 2026-10-27 · Logo Glowing Effects Tutorial · 1,618 likes, 0 comments, 63,624 plays · https://www.instagram.com/reel/DfAEtpcB82M/

### Skill 99 — Puzzle / shatter / broken-glass transition

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Break the outgoing frame into puzzle/glass pieces that fly apart/assemble into the next shot, with matching glass SFX for the glass variant.
- **Viewer effect:** Destructive reveal; high perceived production value from a preset.
- **When to use:** Pose/outfit change, car angle change, dramatic reveal.
- **Difficulty:** Easy (preset) / Medium (manual)
- **Apps/tools:** CapCut Effects Hits 'Silhouette Puzzle', 'Glass Breaking'; Graphs Flow 2; Audio search 'glass broken'
- **Prerequisites:** Two aligned shots of same subject; short segments.
- **What the Reels showed:** Reels show: trim clips, Flow 2 graphs, select 'Silhouette Puzzle' from Hits (twice, white pieces fly and assemble); glass variant selects 'Glass Breaking', raises speed slider, adds 'Broken Glass' sound effect synced to shards.

**Detailed steps:**
1. Align two shots (same subject size/position).
2. Apply Flow 2 graph to both segments.
3. Apply Silhouette Puzzle / Glass Breaking at the join; adjust speed so break completes on the beat.
4. Add glass/puzzle SFX starting 2–3 frames before visual break [standard practice].
5. Hold assembled frame clean for at least 0.5s.

- **Key settings/values:** Reel: Flow 2; glass speed slider raised (exact value not legible). [standard practice] transition 0.6–1.0s.
- **Common mistakes/fixes:** Misaligned shots making assembly look broken in the wrong way; SFX after the visual; pieces covering face at hold.
- **Pro tips:** Use a plain background so piece silhouettes read.
- **Practice exercise:** Two poses of same subject; puzzle version and glass version with SFX.
- **Agent implementability:** Medium-High — OpenCV/Pillow: Voronoi/polygon shards of frame A translated/rotated with easing revealing frame B; crack lines via random polylines; doable but needs tuning.

**Source Reel(s):**
- 2026-12-06 · Puzzle Transition Tutorial · 35 likes, 0 comments, 6,145 plays · https://www.instagram.com/reel/DgnLOKTRoze/
- 2026-11-22 · Puzzle Transition Tutorial · 33 likes, 0 comments, 7,611 plays · https://www.instagram.com/reel/DgDMI7Xxg_4/
- 2026-09-23 · Broken Glass Tutorial in Capcut · 182 likes, 0 comments, 9,314 plays · https://www.instagram.com/reel/Ddod8enB58G/

### Skill 100 — Boomerang seamless loop

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Duplicate a very short clip repeatedly and reverse every middle copy so motion bounces back and forth seamlessly.
- **Viewer effect:** Hypnotic loop; watch-time friendly, no visible cut.
- **When to use:** Hair flip, hand gesture, bike rev, any reversible motion.
- **Difficulty:** Easy
- **Apps/tools:** CapCut duplicate, Reverse function, speed/duration trim
- **Prerequisites:** Motion that reads well backwards; short segment.
- **What the Reels showed:** Reel shows: reduce clip to about 0.3s duration, duplicate five times, reverse every middle clip; on-screen instructions reinforce duplicate/reverse pattern (paraphrased).

**Detailed steps:**
1. Trim to the reversible action, about 0.3–0.8s [0.3s shown].
2. Duplicate to five copies (shown).
3. Reverse copies 2 and 4 (every middle/alternating copy).
4. Check joins frame-by-frame; remove duplicate end frames if it stutters [standard practice].
5. Loop export / set as repeating segment.

- **Key settings/values:** Reel: ~0.3s segment, 5 duplicates, reverse middle clips.
- **Common mistakes/fixes:** Including static start/end frames causing pause; motion with text/water that looks wrong reversed.
- **Pro tips:** Speed-ramp the loop slightly faster each cycle for build-up [standard practice].
- **Practice exercise:** Boomerang a hair flip and a wheel spin; note which reverses believably.
- **Agent implementability:** High — FFmpeg reverse + concat, or MoviePy time-mirror; trivially automatable.

**Source Reel(s):**
- 2026-11-21 · Boomrang Effects Tutorial · 149 likes, 1 comments, 10,477 plays · https://www.instagram.com/reel/DgAWhSIBpII/

### Skill 101 — Scan / outline tracing (body lining, flood scan, holoscan)

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Animated glowing outline/scan sweep traces the subject or car body, often over a cutout on black.
- **Viewer effect:** Sci-fi HUD feel; subject appears scanned/analysed.
- **When to use:** Car/bike hero, portrait outline accent, tech product shots.
- **Difficulty:** Easy (preset) / Medium (manual)
- **Apps/tools:** CapCut Effects search 'streamer stock', 'Flood Scanning' (search term as shown), 'holoscan'; Remove BG for cutout base
- **Prerequisites:** Subject separable or high-contrast; 2s clip shown.
- **What the Reels showed:** Reels show: split 2s clip, Linear graph, search 'streamer stock', apply lightning-like overlay for body lining; flood-scan applied then duplicate + Remove BG so glowing outline scans car on black; holoscan variant duplicates, auto-removes car, overlays cutout, searches 'holoscan', cyan matrix aura result.

**Detailed steps:**
1. Duplicate clip; auto-remove background if scanning on black.
2. Apply scan/outline effect to cutout/overlay layer.
3. Time the sweep to complete in 0.8–1.5s [standard practice]; Linear graph for constant scan speed (shown).
4. Keep base subject dimmed so outline dominates.
5. End on clean subject or logo.

- **Key settings/values:** Reel: 2s clip, Linear graph. [standard practice] outline 2–4px at 1080p plus glow blur.
- **Common mistakes/fixes:** Outline tracing background clutter; scan too fast to read; effect name search misspelled in app (use variants).
- **Pro tips:** Cyan/white outline on dark grade reads most 'HUD'; red for aggressive.
- **Practice exercise:** Car photo: outline-only, scan-sweep and holoscan versions.
- **Agent implementability:** High — OpenCV Canny edges of subject mask, animated reveal by y/x sweep mask, glow via blur composite; matrix rain optional with Pillow glyphs.

**Source Reel(s):**
- 2026-11-13 · Body Lining Effects Tutorial · 44 likes, 1 comments, 6,991 plays · https://www.instagram.com/reel/Dfr_GwcR8Mx/
- 2026-09-19 · Body Scaning Effects Tutorial · 98 likes, 0 comments, 6,714 plays · https://www.instagram.com/reel/DdeUnd4h_Zr/
- 2026-08-30 · HoloScan Effects Tutorial in Capcut · 174 likes, 3 comments, 9,453 plays · https://www.instagram.com/reel/DcqoZ1mRDfF/

### Skill 102 — Particle / environment VFX overlays

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Preset particle/environment effects layered over a still/clip: fire wisps, snow, sun rays, explosion, floating rocks, scarlet smoke — positioned and tuned, sometimes with matched SFX.
- **Viewer effect:** Instant atmosphere/production value on ordinary footage.
- **When to use:** Car/bike stills needing drama; seasonal (snow) or action (explosion) hooks.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Effects: Hallucination 'Fire Wisps', Sparkle 'Snowy Wind' (Speed/Atmosphere), Photo effects search 'sun rays' > 'Sun', explosion overlay + Audio 'Explosion', 'Floating Rocks', Light 'Scarlet Passion'
- **Prerequisites:** Still/short clip; subject placement leaving room for particles.
- **What the Reels showed:** Reels show each effect searched, selected and slider-tuned (fire speed/intensity; snow Speed/Atmosphere; sun lens-flare from top; explosion positioned/glow-adjusted behind walking man + explosion SFX; floating rocks with chromatic edge over beach car, Shake also applied; scarlet = desaturated bike + red smoke particles via Scarlet Passion).

**Detailed steps:**
1. Choose particle family matching scene light/weather story.
2. Apply effect; position source (sun top, explosion behind subject, snow full-frame).
3. Tune speed/intensity/atmosphere until particles are visible but subject detail survives.
4. Grade base clip toward particle colour (warm for fire/sun, cool for snow) [standard practice].
5. Add matched SFX for explosion/glass-type events (see SFX skill); music-only for ambient particles.

- **Key settings/values:** Reel: slider names above, exact values mostly not legible. [standard practice] particle opacity 40–80%, avoid covering face/logo.
- **Common mistakes/fixes:** Particles in front of subject at full opacity looking pasted; sun flare with no matching shadows; explosion scale/position implausible.
- **Pro tips:** Darken base slightly; particles read as light sources.
- **Practice exercise:** One car still: snow, fire and sunlight versions with matched grades.
- **Agent implementability:** High — Pillow/OpenCV procedural particles (snow/fire sparks/rocks as sprites), radial gradient flare for sun, explosion via sprite/gradient + shake; all generatable without stock.

**Source Reel(s):**
- 2026-11-11 · Fire Particles Effects Tutorial · 57 likes, 0 comments, 6,927 plays · https://www.instagram.com/reel/DfmxokwhFPm/
- 2026-11-05 · Snow Partical Effects Tutorial · 874 likes, 2 comments, 29,273 plays · https://www.instagram.com/reel/DfXZUHjBXHe/
- 2026-11-04 · Sunlight Effects Tutorial · 119 likes, 1 comments, 7,707 plays · https://www.instagram.com/reel/DfU0CQHIYqk/
- 2026-10-13 · Explosion Effects Tutorial · 56 likes, 0 comments, 5,743 plays · https://www.instagram.com/reel/Deb-UVLhvIp/
- 2026-09-29 · Scarlet Effects Tutorial in Capcut · 98 likes, 1 comments, 6,652 plays · https://www.instagram.com/reel/Dd4Hbl1IgNq/
- 2026-09-24 · Floating Rocks Effects Tutorial · 190 likes, 0 comments, 11,043 plays · https://www.instagram.com/reel/DdrEuIkzu7G/

### Skill 103 — Masked-region animation: wheel spin & colour-wheel hue cycle

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Circular-mask one region (wheel) on a duplicate layer and animate only inside it: rotate for spinning wheel, or hue-cycle for rainbow rim, rest of frame untouched.
- **Viewer effect:** Impossible-motion detail; parked car with spinning/rainbow wheel stops scroll (52K plays for colour wheel).
- **When to use:** Parked car/bike wheel close-ups, logo discs, any circular detail.
- **Difficulty:** Medium
- **Apps/tools:** CapCut duplicate layer, Mask Circle (+Invert shown), Body effects search 'colour' > Colorful/Color Glitch
- **Prerequisites:** Straight-on wheel shot; wheel roughly circular in frame.
- **What the Reels showed:** Reels show: layer wheel close-up over full car, circular mask, invert, position so wheel spins within body; colour variant duplicates 2s clip, circular mask centred on wheel, resize mask, Effects > Body effects search 'colour', apply colourful/glitch effect only inside mask.

**Detailed steps:**
1. Duplicate layer; draw circular mask exactly over wheel/rim.
2. For spin: rotate masked layer around wheel centre, constant speed; feather mask edge 2–5px [standard practice].
3. For colour: apply hue/glitch effect to masked layer only; animate hue cycle.
4. Check tyre/ground contact: mask must not include road or arch.
5. Loop seamlessly (full 360° or full hue cycle).

- **Key settings/values:** Reel: Mask Circle + Invert; 2s clip. [standard practice] spin 180–360°/s for parked-car effect.
- **Common mistakes/fixes:** Mask including brake/arch so wrong parts rotate; centre off by a few pixels causing wobble.
- **Pro tips:** Slight motion blur on rotating layer sells speed.
- **Practice exercise:** Parked wheel: spin, hue-cycle and combined versions.
- **Agent implementability:** High — OpenCV/Pillow circular mask, rotate region around centre, HSV hue shift inside mask; precise centre detection via Hough circles [standard practice].

**Source Reel(s):**
- 2026-10-31 · Wheel Rotation Effects Tutorial · 274 likes, 0 comments, 12,651 plays · https://www.instagram.com/reel/DfKbbqJhNVZ/
- 2026-09-17 · Colour Wheel Effects Tutorial · 1,163 likes, 5 comments, 52,781 plays · https://www.instagram.com/reel/DdZKf6MhA2V/

### Skill 104 — Invisible / liquid-refraction subject

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Subject rendered semi-transparent and watery-refracted, as if made of liquid glass, via body effect over the clip.
- **Viewer effect:** Predator/invisible-man effect; curiosity hook.
- **When to use:** Rider/person in garage or street scene; reveal transitions.
- **Difficulty:** Easy (preset) / Hard (manual)
- **Apps/tools:** CapCut Effects search 'the invisible' > 'The Invisible' filter
- **Prerequisites:** Moving subject against detailed background (refraction needs background texture).
- **What the Reels showed:** Reel shows: finished semi-transparent distorted rider first, then Effects search 'the invisible', select The Invisible, apply to clip.

**Detailed steps:**
1. Apply The Invisible to subject clip/segment.
2. Tune until subject silhouette is readable but transparent [standard practice].
3. Consider ramping effect in/out for appear/disappear reveal.
4. Keep background detailed/static so refraction reads.

- **Key settings/values:** Reel: effect name/search term. [standard practice] reveal ramp 0.5–1s.
- **Common mistakes/fixes:** Subject vanishing completely (no silhouette) or looking merely blurred; busy moving background breaking illusion.
- **Pro tips:** End with effect off = reveal payoff.
- **Practice exercise:** Person walking: invisible throughout vs fade-to-visible reveal.
- **Agent implementability:** Medium — matting + OpenCV displacement of background inside subject mask with edge highlight; convincing liquid look needs tuning, preset is GUI-only.

**Source Reel(s):**
- 2026-10-16 · Invisible Carecter effects Tutorial · 129 likes, 1 comments, 8,238 plays · https://www.instagram.com/reel/DejxxRsoQFH/

### Skill 105 — Bake-and-reimport effected layer + mask/chroma composite

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Export an effected version (negative colours, or animated text on green), re-import it as overlay, then reveal/composite it over the original with a sweeping horizontal mask or chroma key.
- **Viewer effect:** Impossible selective effect: negative stripe sweeps photo; text floats in scene. Unlocks effects that cannot be masked directly.
- **When to use:** Negative-stripe sweep, overlay text, any whole-frame effect needed only in a band/region.
- **Difficulty:** Medium
- **Apps/tools:** CapCut export, Add overlay, Mask Horizontal (position/feather), Chroma key (color picker/intensity/shadow), text font BUNGEE + green colour in text variant
- **Prerequisites:** Original clip/photo; effected export at same resolution/duration.
- **What the Reels showed:** Reels show: apply colour-negative effect, export, re-import as overlay, Horizontal mask reveals diagonal negative strip, adjust position/feather for sliding sweep; text variant adds 'BMW' in BUNGEE green, animates, exports, re-imports overlay, chroma-keys green so text floats over car.

**Detailed steps:**
1. Create effected version full-frame; export at project resolution.
2. Re-import as overlay, frame-aligned over original.
3. Mask Horizontal + keyframe position for sweep, feather edge; or chroma-key the green with intensity/shadow tuned.
4. Check alignment: effected and original must register pixel-perfectly.
5. Hold final composite; export.

- **Key settings/values:** Reel: mask/chroma parameter names; export progress shown. [standard practice] feather 10–30 for sweep band, chroma intensity just until green fringe disappears.
- **Common mistakes/fixes:** Resolution/duration mismatch on re-import causing drift; chroma fringe; mask band covering face unintentionally.
- **Pro tips:** This workflow generalises: any preset effect can be band-masked this way.
- **Practice exercise:** Negative sweep on bike photo; green-screen text over car clip.
- **Agent implementability:** High — in code no bake needed: render effected layer as array, composite with animated mask alpha or chroma alpha (OpenCV/Pillow); bake step is a GUI workaround the agent can skip.

**Source Reel(s):**
- 2026-10-11 · Negative Background Effects Tutorial · 145 likes, 2 comments, 8,277 plays · https://www.instagram.com/reel/DeW9JajBY2g/
- 2026-08-31 · Overlay Text Animation Tutorial · 482 likes, 0 comments, 22,685 plays · https://www.instagram.com/reel/DctLzL6B_4a/

### Skill 106 — SFX spotting & sync for transitions/VFX

**Source profile:** @sanjay_editx7

- **Overlap with:** none in existing 42 (related notes in title line where applicable)
- **What it is:** Add a short sound effect (whoosh, glass break, explosion) timed to the visual event, searched from the app audio library.
- **Viewer effect:** Impact and believability; transition feels physical, not just visual.
- **When to use:** Slide/frame moves, glass/puzzle breaks, explosion/particle VFX.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Audio sound effects search (whoosh/click, 'glass broken', 'Explosion')
- **Prerequisites:** Visual event with clear start frame; music bed with headroom.
- **What the Reels showed:** Reels show: whoosh/click added after Pulse Drift slide; explosion overlay then matching Explosion SFX; Glass Breaking effect then 'Broken Glass' SFX synced to shards.

**Detailed steps:**
1. Mark visual event start frame.
2. Search SFX by event name; place start 2–3 frames before visual peak [standard practice].
3. Trim SFX tail so it does not bleed into next accent; lower music slightly under impact [standard practice: duck 3–6dB].
4. Check sync on phone speaker, not only headphones.

- **Key settings/values:** Reel: SFX names/search terms. [standard practice] whoosh 0.3–0.6s, glass/explosion tail under 1.5s in montage.
- **Common mistakes/fixes:** SFX late (reads as error); library SFX louder than music; same whoosh every transition.
- **Pro tips:** Alternate two whoosh variants; reserve explosion/glass for biggest accent.
- **Practice exercise:** Slide transition with no SFX, whoosh, and click; compare impact.
- **Agent implementability:** High — FFmpeg adelay/amix with generated or licensed SFX files; onset alignment to beat/event timestamps automatable. (SFX assets themselves need licensing/generation.)

**Source Reel(s):**
- 2026-12-10 · Slides Frames Transition Tutorial · 91 likes, 0 comments, 6,178 plays · https://www.instagram.com/reel/DgxZW66RhMS/
- 2026-10-13 · Explosion Effects Tutorial · 56 likes, 0 comments, 5,743 plays · https://www.instagram.com/reel/Deb-UVLhvIp/
- 2026-09-23 · Broken Glass Tutorial in Capcut · 182 likes, 0 comments, 9,314 plays · https://www.instagram.com/reel/Ddod8enB58G/

### Skill 107 — Annular rolling text orbit around a foreground object

**Source profile:** @rajxeditx_04

**Nearest existing:** — (closest: text animation presets; masking reveals)

- **What:** Apply CapCut's Annular Rolling loop animation to a word, then sandwich it with a cut-out copy of the foreground object (cup, character) and a horizontal mask so the ring of text appears to pass behind the object.
- **Viewer effect:** Flat text becomes a 3D-feeling ring rotating around a product/person; strong scroll-stopper for cafe, product and anime intros.
- **When to use:** Product hero shots, cafe/food reels, character intros where one centred object can occlude the ring.
- **Difficulty:** Beginner–Intermediate
- **Apps:** CapCut mobile; any editor with cylindrical text + alpha matte [standard practice]
- **Prerequisites:** Text animation, background removal, layer order, masking.
- **Reel evidence:** Reel evidence: text added over photo, Annular Rolling applied, clip duplicated, drink isolated with customized/auto cutout, horizontal mask reveals part of ring (2026-12-19); same recipe with text behind an anime character (2026-10-11).
- **Detailed steps:**
  1. Place base photo/clip; add bold short word centred on the object.
  2. Animations > Loop > search Annular Rolling; extend across clip.
  3. Duplicate base; Remove BG (auto/custom brush) to isolate foreground object; put cutout as top overlay.
  4. Add horizontal mask to text/ring layer and position the cut line at the object's midline so rear arc is hidden.
  5. Scale ring so object sits inside it; preview loop seam.
- **Settings:** Short word (one brand/name), bold font; mask feather small [standard practice]; ring duration = full clip.
- **Common mistakes:** Ring too large/small vs object; cutout edges halo; mask line visible across object; long text unreadable while rolling.
- **Tips:** Use the object's own name as the word; keep background still; duplicate cutout for crisp occlusion.
- **Practice exercise:** Recreate with a mug photo in 15 minutes; then try a shoe and a person.
- **Agent implementability:** High — Render text on a cylinder/ellipse path frame-by-frame (Pillow/FFmpeg drawtext per glyph with sin/cos x-scale), composite foreground alpha matte on top; mask rear arc by depth sign. Deterministic and cheap.
- **Source Reels:**
- 2026-12-19 · 3D annular rolling text around cup · likes 5,675 · comments 908 · plays 281,016 · https://www.instagram.com/reel/DhIrEJSI8-p/
- 2026-10-11 · Annular rolling text behind character · likes 370 · comments 1 · plays 19,568 · https://www.instagram.com/reel/DeXGRnlorzv/

### Skill 108 — Player 3 pseudo-3D tilt for flat overlays

**Source profile:** @rajxeditx_04

**Nearest existing:** — (closest: slide/zoom photo movement; split layouts)

- **What:** Apply CapCut's Player 3 effect targeted at a flat overlay (music-player card, photo panel), set Texture to 0 and rotate, so the flat element gains perspective/tilt like a 3D card in the scene.
- **Viewer effect:** Stickers/cards/photos stop looking pasted-on; they sit in the room with depth.
- **When to use:** Aesthetic room edits, music-player cards, photo-panel montages, lyric cards.
- **Difficulty:** Beginner
- **Apps:** CapCut (Player 3 effect); After Effects 3D layer equivalent [standard practice]
- **Prerequisites:** Overlay placement, effect targeting/object selection.
- **Reel evidence:** Reel evidence: overlay stretched full timeline, Effects search 'player 3', select overlay as target, Texture 0, rotate to taste (2026-12-04); reused on photo panels (2026-11-09).
- **Detailed steps:**
  1. Add base clip and flat overlay; stretch overlay to clip length.
  2. Effects > search Player 3; apply and set target object = overlay.
  3. Set Texture 0; adjust rotation/scale/position to match scene perspective.
  4. Duplicate/slide panels if building a montage; check edges at full screen.
- **Settings:** Texture 0 (evidence); rotation by eye; overlay full-duration.
- **Common mistakes:** Effect applied to base instead of overlay; over-rotation warps text; texture left on adds unwanted surface.
- **Tips:** Match tilt direction to room vanishing point [standard practice]; keep card text large.
- **Practice exercise:** Make a tilted music card over a bedroom clip; vary rotation 10/20/30 degrees.
- **Agent implementability:** Medium — Approximate with perspective warp (OpenCV getPerspectiveTransform) + slight scale keyframes; exact Player 3 look is proprietary, but tilt/shadow approximation is easy.
- **Source Reels:**
- 2026-12-04 · Player 3 pseudo-3D flat overlay · likes 345 · comments 25 · plays 59,674 · https://www.instagram.com/reel/DgiAMyKzli9/
- 2026-11-09 · Multi-panel photo reel + Player 3 + cutout foreground · likes 15,578 · comments 3,165 · plays 630,603 · https://www.instagram.com/reel/DfhrR4ksp5a/

### Skill 109 — Template pre-conditioning: pre-crop and pre-trim before applying a trending template

**Source profile:** @rajxeditx_04

**Nearest existing:** — (closest: scrolling-strip/calendar templates; AI auto-editing)

- **What:** Before feeding a clip into a viral CapCut template, first export it at the template's expected aspect ratio (3:4) and duration (caption cites a 3.3s pre-step), so the template does not mis-crop the subject.
- **Viewer effect:** Template output looks clean/cinematic instead of zoomed or off-centre — the difference between a usable trend reel and a broken one.
- **When to use:** Any CapCut template trend (year-end recap, lyric templates) where default crop ruins framing.
- **Difficulty:** Beginner
- **Apps:** CapCut templates
- **Prerequisites:** Aspect ratio, export/reimport (bake-and-reimport).
- **Reel evidence:** Reel evidence: clip changed to 3:4 and exported, then template searched by trend name and applied, exported 1080p (2026-12-13); caption specifies 3:4 + 3.3s pre-step.
- **Detailed steps:**
  1. Inspect template preview for its crop/duration.
  2. Edit source clip alone: set 3:4 (or template ratio), trim to required seconds, centre subject.
  3. Export that pre-conditioned clip.
  4. Search template by exact trend name; apply pre-conditioned clip, not the raw clip.
  5. Preview head/tail crop; export 1080p.
- **Settings:** 3:4 ratio, ~3.3s pre-step for this trend (evidence); 1080p export.
- **Common mistakes:** Feeding raw 9:16 clip straight in; subject at frame edge; wrong duration causing template to stretch.
- **Tips:** Keep a folder of pre-conditioned clips per trend [standard practice]; test one template slot first.
- **Practice exercise:** Apply one template twice — raw vs 3:4 pre-crop — and compare framing.
- **Agent implementability:** High — Agent: probe template slot ratio/duration, centre-crop with subject detection (ffmpeg crop + saliency/face box), trim/pad to slot length, then composite. Fully scriptable.
- **Source Reels:**
- 2026-12-13 · 2026/2027 template with 3:4 pre-crop · likes 449 · comments 59 · plays 39,081 · https://www.instagram.com/reel/Dg5LieYTL8-/

### Skill 110 — Metadata unlock for Instagram 360-degree Story spin

**Source profile:** @rajxeditx_04

**Nearest existing:** — (no close match in library)

- **What:** Convert an ordinary photo through a web converter that writes Ray-Ban Meta-style metadata, save it, then open it in Instagram Stories where the glasses/Spin tool becomes available, giving a tilt/rotate parallax Story.
- **Viewer effect:** A still photo becomes an interactive 360/spin Story without owning the glasses.
- **When to use:** Devotional/poster/wallpaper Stories, product spins, travel panoramas.
- **Difficulty:** Beginner (but fragile)
- **Apps:** Web photo converter shown in reel, Instagram Stories
- **Prerequisites:** File saving, Story editor.
- **Reel evidence:** Reel evidence: converter site used, ALL-IN-ONE CONVERT, saved converted JPEG, Instagram Story > glasses icon > Spin, phone rotated to demo (2026-09-03).
- **Detailed steps:**
  1. Pick a high-resolution image with depth layers.
  2. Run it through the converter shown; save converted JPEG.
  3. Open Instagram Story, select converted photo.
  4. Tap glasses tool, enable Spin.
  5. Rotate phone to check parallax; post.
- **Settings:** Converted JPEG ~2.8MB in evidence; portrait image works best [standard practice].
- **Common mistakes:** Instagram app version lacking Spin; converter unavailable; flat image gives weak parallax. Note: relying on third-party metadata spoofing may break or violate platform rules — verify before agent use.
- **Tips:** Use images with clear foreground/background separation.
- **Practice exercise:** Test with one layered landscape; compare with/without Spin.
- **Agent implementability:** Low — Agent could write EXIF/XMP tags with exiftool, but exact tag set is undocumented and platform-dependent; do not automate blindly — needs live verification and policy check.
- **Source Reels:**
- 2026-09-03 · 360-degree Story spin via converted photo metadata · likes 145 · comments 3 · plays 21,141 · https://www.instagram.com/reel/Dc1Sh9asJTO/

### Skill 111 — Hand-drawn Order-In stroke as a video matte

**Source profile:** @rajxeditx_04

**Nearest existing:** — (closest: Steven freeze-step hand-drawn outline reveal; chroma key)

- **What:** Hand-write a word with CapCut Draw on black, animate it with Order In so strokes draw themselves, add a thick brush stroke layer with the same animation, export, then chroma-key the white so footage shows through the handwriting shapes.
- **Viewer effect:** Video plays inside living handwriting — a personal vlog/anime intro signature.
- **When to use:** Vlog titles, anime edits, travel diary intros.
- **Difficulty:** Intermediate
- **Apps:** CapCut Draw, Animations, Chroma Key
- **Prerequisites:** Drawing, bake-and-reimport, chroma key, blend/matte thinking.
- **Reel evidence:** Reel evidence: black canvas, white hand-written word, Order In animation, thick stroke (size ~80) with same animation, export, reimport as overlay over anime clip, chroma key removes white (2026-09-04).
- **Detailed steps:**
  1. Black canvas; Draw tool, write word in white, large.
  2. Apply Order In animation; set duration to writing speed.
  3. Add thick white brush stroke layer; same Order In.
  4. Export; new project with footage; add drawing as overlay.
  5. Chroma Key pick white, tune intensity until footage shows through strokes only.
- **Settings:** Brush size ~80 for stroke layer (evidence); white on black for clean key.
- **Common mistakes:** Thin strokes disappear after keying; grey anti-alias fringe; animation too fast to read.
- **Tips:** Write bigger than final size; test key on brightest footage frame [standard practice].
- **Practice exercise:** Make a 2-second name signature over any clip.
- **Agent implementability:** High — Agent: render SVG/handwriting path stroke-dashoffset animation as alpha matte, composite footage through matte in FFmpeg. Cleaner than chroma key and fully deterministic.
- **Source Reels:**
- 2026-09-04 · Hand-drawn Order-In text video matte · likes 408 · comments 2 · plays 20,850 · https://www.instagram.com/reel/Dc3sj0hsnpm/

### Skill 112 — Circular-mask tunnel zoom through a wheel/object aperture loop

**Source profile:** @rajxeditx_04

**Nearest existing:** — (closest: Sanjay masked-region wheel animation; Steven lens-switch zoom-out)

- **What:** Freeze a car shot, overlay a circular-masked copy centred on the wheel, invert/scale it so the whole car appears inside the wheel, keyframe a zoom through that circle with Cubic Out easing, and repeat/reverse across angles for a seamless loop.
- **Viewer effect:** Viewer flies through the wheel into the next shot — a hypnotic car-edit loop.
- **When to use:** Car edits, product aperture transitions (watch face, lens, ring, tyre).
- **Difficulty:** Intermediate
- **Apps:** CapCut mask/keyframes; any editor with circular matte [standard practice]
- **Prerequisites:** Freeze frame, overlay, circle mask, keyframe easing.
- **Reel evidence:** Reel evidence: split clip, circular mask over wheel, invert, position/scale masked layer for tunnel effect, duplicate/reverse across front/side/rear, Cubic Out easing (2026-10-23).
- **Detailed steps:**
  1. Freeze frame where wheel is round and clear.
  2. Add as overlay; Mask > Circle sized to tyre.
  3. Invert/position so full car sits inside wheel circle.
  4. Keyframe scale from wheel size to full frame, Cubic Out.
  5. Repeat for next angle; align loop point frame-exact.
- **Settings:** Cubic Out easing (evidence); circle mask feather low [standard practice].
- **Common mistakes:** Wheel ellipse from camera angle breaks illusion; scale centre drifts; loop seam jump.
- **Tips:** Pick side-profile shots; lock mask centre to wheel hub [standard practice].
- **Practice exercise:** Build a 3-angle loop; then try a watch-face aperture.
- **Agent implementability:** High — Agent: detect circle (Hough/segmentation), animate crop window scale around hub with easing in FFmpeg zoompan/crop expressions; loop by matching first/last frames.
- **Source Reels:**
- 2026-10-23 · Car wheel circular-mask zoom loop · likes 5,235 · comments 887 · plays 137,624 · https://www.instagram.com/reel/De2Bg7zoQyd/

### Skill 113 — Replace-media slot cloning for photo montages

**Source profile:** @rajxeditx_04

**Nearest existing:** — (closest: Kaushal timeline basics; beat-sync montage)

- **What:** Build ONE perfectly animated photo slot (0.8s, slight zoom, left-right keyframes, opacity 0 at ends, full in middle), duplicate it onto overlay tracks offset to the midpoint, then use Replace on each clone to swap in new photos — every photo inherits identical motion.
- **Viewer effect:** A rapid, perfectly consistent smooth-fade slideshow from stills, built in minutes and reusable forever.
- **When to use:** Bestie/girlfriend photo reels, client photo montages, portfolio slideshows.
- **Difficulty:** Beginner–Intermediate
- **Apps:** CapCut Replace/duplicate/overlay
- **Prerequisites:** Keyframes, opacity, overlay tracks.
- **Reel evidence:** Reel evidence: 0.8s photo, zoom, start/end keyframes moving left/right, middle keyframe, opacity zero at ends, duplicate to overlay aligned to middle, replace overlay photo, repeat duplication and replace all remaining photos (2026-11-15). Caption cites 3 keyframes, 0.6s timing.
- **Detailed steps:**
  1. Set one photo 0.8s, slight zoom-in.
  2. Keyframe start (left, opacity 0), middle (centre, opacity 100), end (right, opacity 0).
  3. Duplicate to overlay, align its start to base midpoint.
  4. Replace clone's media with next photo.
  5. Repeat duplicate+replace for all photos; add music.
- **Settings:** 0.8s slots, 3 keyframes (evidence); overlap = half slot.
- **Common mistakes:** Replacing before duplicating destroys master; opacity keyframes missing cause hard cuts; mixed aspect ratios jump.
- **Tips:** Save master project as reusable template [standard practice]; pre-crop photos same ratio.
- **Practice exercise:** Build 7-photo montage; reuse master with a second photo set.
- **Agent implementability:** High — This is exactly an agent template: define slot animation once (pan/zoom/opacity curves), render N photos through it with half-slot crossfade in FFmpeg. Trivially parameterised.
- **Source Reels:**
- 2026-11-15 · Horizontal fade replace-slot photo montage · likes 1,769 · comments 298 · plays 167,595 · https://www.instagram.com/reel/DfxHjZks7fK/

## Upgrades to existing skills (overlaps, not counted as new)

These techniques were already in the 42-group library or in another new profile. They are valuable as upgrades — better settings, preset names, pro versions — but counting them again would be padding.

- **Double-horizon mirror mask (inception landscape)** (@stevenwommack) — Kaushal masking & feathered reveals + clone/dual video. Adds: mirrored-duplicate horizon recipe with horizontal mask feather. Duplicate a horizon clip as an overlay, flip it vertically, and feather-mask the join so the landscape mirrors itself top-to-bottom. A symmetrical inception world: skyline/water reflected as a second horizon above.
- **AI motion-transfer character swap (reference video + ordered character photos)** (@stevenwommack) — Kaushal AI replacement/generation. Adds: named tools (Higgsfield Genjutsu, Dreamina Video Recreate), community-template library, ordered multi-character photo slots, light/pro modes. Upload a trending reference video as the motion template plus photos of your characters (self, dog, product, car) in slot order; the model re-performs the clip with your cast. You/your pet star in a viral dance, celebration, dunk or movie scene without filming it.
- **AI reference-image scene generation with @-referencing** (@stevenwommack) — Kaushal AI replacement/generation + Justin AI image workflows. Adds: @-tagging uploaded references inside the prompt, multi-reference identity/product scenes, model/settings catalogue. Upload reference images (selfie, pet, car, logo, cap), write a prompt that @-references each image where it should appear, set model/duration/ratio/resolution, generate a scene that never happened. A giant dog in the city, a dart through your portrait, a logo popcorn-pop promo, a drift birthday — photoreal or stylised.
- **AI agent inside a timeline editor (prompt-driven restyle/transformation)** (@stevenwommack) — Kaushal AI auto-editing workflow. Adds: agent operating visibly in an editable timeline, @-referenced source media, post-generation manual adjustment. Upload footage/photos to a web timeline editor, add its AI agent, prompt a transformation (paper-sketch mixed media, liquid logo morph, celebration scene), watch the agent build it on the timeline, then tweak manually. Stylised restyles and transformations with an editable timeline instead of a black-box render.
- **Occlusion / match-cut transition choreography (in-camera wipe family)** (@stevenwommack) — Kaushal splice/blend & opacity transitions + Justin procedural transition library. Adds: a catalogue of phone-native occlusion gestures with exact split points. End shot 1 with an object/hand/body covering or swiping across the lens, start shot 2 with the matching motion in a new location/outfit, and split both clips at the identical occlusion moment. A seamless in-camera transition: card swipe, umbrella cover, t-shirt throw, finger circle, drink swipe, card flip, upside-down hands.
- **Jump-apex outfit montage** (@stevenwommack) — Kaushal splice transitions + speed ramping. Adds: apex-trim method, lateral offset per outfit, 0.5x wide capture. Film straight jumps in successive outfits (each jump offset slightly sideways), trim every clip to just the airborne apex, and chain them so clothes change mid-air while you drift across frame. A floating outfit-change montage, each garment appearing at the top of a jump.
- **Lean-out teleport walk-in with custom speed curve** (@stevenwommack) — Kaushal splice transitions + speed ramping/slow motion. Adds: lean-out-of-frame exit/entrance pairing and fast-to-slow curve shape. Lean/fall out of frame in shot 1; without moving the phone, walk in closer (ideally with a partner) in shot 2; join at the out-of-frame moment and add a speed curve that starts fast and slows at the end. You teleport closer to camera in a smooth slow-motion settle.
- **Opacity-aligned sudden-stop composite** (@stevenwommack) — Kaushal splice/blend & opacity transitions. Adds: 50% opacity alignment workflow for a moving-to-stopped object. Film a car driving past, then the same car stopped mid-frame; overlay the stopped shot at ~50% opacity to align positions, split, restore 100%, and promote to main track so the car appears to stop instantly mid-drive. Impossible sudden stop: vehicle freezes in place while the scene continues, driver gets out.
- **Freeze-overlay action composite (motorbike jump)** (@stevenwommack) — Kaushal clone/dual video + masking + speed ramping. Adds: frozen duplicate layer under the action so vehicle enters beneath a slowed jump. Film a jump in riding gear and a bike pass at the same spot; freeze-duplicate the bike clip as an overlay under the join and slow the jump with a custom curve so the bike drives under the airborne rider. Rider leaps over their own moving motorbike in slow motion.
- **Horizon text behind subject (keyframed rise + duplicate cutout)** (@stevenwommack) — Kaushal text animation presets + cutout/background change. Adds: text rising from behind horizon/subject as arms raise. Place large location text at the horizon, keyframe it rising into the sky as the subject raises their arms, then duplicate the video as overlay and cut out the horizon/subject so text sits behind them. Epic travel title emerging from the landscape behind the person.
- **Pinch-zoom small-text keyframes (finger gesture)** (@stevenwommack) — Kaushal text animation presets + keyframes & easing. Adds: text scaled between fingers across repeated pinch gestures in Edits app. Walk toward camera repeatedly pinching fingers apart; place tiny text on the fingers and keyframe it growing with each pinch. A message that zooms out of your fingers, growing with every gesture — highly rewatchable.
- **Recursive frame-in-frame photo zoom with FPS-lag choppiness** (@stevenwommack) — Kaushal slide/zoom photo movement + reverse & unlink. Adds: nested-photo preparation, zoom into the inset, FPS lag effect. Prepare a composite where photo 2 sits small inside photo 1 (and duplicated into the next slot), then keyframe-zoom into the inset, overlay the next prepared frame, add an FPS-lag effect for choppy motion, optionally reverse. Infinite-zoom recursion through your own photos with a stuttery lo-fi feel.
- **Template carousel/recap maker workflow (auto-mined photos, motion/BPM settings)** (@stevenwommack) — Kaushal scrolling-strip/calendar templates + Justin split-screen layouts. Adds: camera-roll auto-mining by month, up-to-50-photo recap templates, motion drift/BPM controls. Pick a trend template in a carousel app, let it auto-fill from your camera roll (by month or favourites album), swap photos, adjust motion/speed/background, export carousel or recap video. Polished story-style carousels and year recaps in minutes without manual layout.
- **Freeze subject over moving background plate (paired photo + clean plate)** (@stevenwommack) — Kaushal cutout/background change/stroke. Adds: paired capture method (lean-in photo + background-only video per location) inside a template. At each location, lean in and take a still pose photo, then film the busy background alone; the template cuts out your frozen subject and composites it over the moving background across carousel slides. You frozen mid-pose while the city moves behind you, slide after slide.
- **Reverse-action illusion (phone drop / shoe catch / boot throw)** (@stevenwommack) — Kaushal reverse & unlink + speed ramping. Adds: slow-mo wide capture, soft-landing setup, reverse-only-second-clip variant. Film the action in reverse logic: drop the phone in outfit 2 and reverse that clip so it flies up into your hand in the new outfit; or throw a shoe away and reverse the whole clip so it flies into your hand. Objects defy gravity into your hand; outfit changes on the catch.
- **Colour-flame aura & flash-beat accents** (@stevenwommack) — Kaushal colour/filters/glow + Justin strobe & invert flash. Adds: CapCut Color Flame effect split at action beat, flash-beats preset. Split the clip at the action moment and apply a coloured flame aura around the body, or add flash-beat effects on pose transitions. Superhero aura on a catch; photobooth flashes on each pose.
- **CapCut camera-tracking head lock (workout)** (@stevenwommack) — Justin AI Object Mask tracking + procedural motion. Adds: CapCut custom camera tracking on head, zoom-in, fit adjustment to remove blurry corners. Film exercise staying in frame, apply CapCut camera tracking with a custom tracking point/box on your head, zoom in, track, then adjust fit to remove blurry corners — the frame follows your head as if a cameraman is locked on. Dynamic tracked workout footage from a static phone.
- **Multi-clone jump flash composite** (@stevenwommack) — Kaushal clone/dual video + Justin strobe flash. Adds: background plate + multiple slowed cutout jumps positioned across frame. Film the empty background, then many jump variations without moving the camera; slow each jump, remove backgrounds, overlay them all at different positions over the plate, add white flash accents. Several copies of you frozen mid-jump across a landscape, flashing in.
- **Animated sticker depth layering (goldfish photo)** (@stevenwommack) — Kaushal cutout/background change + keyframes. Adds: sticker paths keyframed front/behind subject via layer order. Duplicate a photo, cut out the subject, add animated stickers (goldfish) as overlays, keyframe each sticker's path across frame, and order layers so some pass behind and some in front of the subject. A still photo comes alive: fish swim around and behind you.
- **Through-glasses ellipse-mask AI insert** (@stevenwommack) — Kaushal masking & feathered reveals + AI generation. Adds: glasses-drop filming, ellipse mask fitted to lens, AI animal animation inside lens only. Film dropping one glasses lens over the camera in everyday scenes; screenshot the scene, generate a small animated character in it with AI, then mask the generated clip with an ellipse so the character is visible only through the lens. A hand-drawn-style animal lives inside your coffee/scene, revealed only through the glasses.
- **Phone-screen playlist wall composite (UI capture + chroma/mask + red grade)** (@stevenwommack) — Kaushal chroma key + colour/curves + masking. Adds: green-background screen-recording capture method for phone UI. Film yourself against a white wall tapping your phone; screen-record Control Centre/playlist against a green background; composite the UI floating behind you with mask/chroma, grade the scene red via curves, add black-flash transitions. A glowing music-player interface hovers behind you in a red-lit room.
- **Product cutout pre-echo grab** (@stevenwommack) — Kaushal cutout/background change. Adds: cutout photo of the item overlaid before the grab so it appears to fly into the hand. Film walking in and grabbing at empty air, hold the hand still while the item is placed in it, finish the grab; delete the placement interval and overlay a background-removed photo of the item aligned to the real item, extended back to the clip start. The product materialises/flies into your hand before you grab it.
- **Drop-scroll split-mask reveal (gallery scroll to real falling items)** (@stevenwommack) — Kaushal masking & feathered reveals + cutout. Adds: repeated split-mask-invert procedure per falling item in Edits app. Film scrolling item photos in your gallery holding the phone over a line; film dropping the real items from above that line in the same order; composite with cutout + split mask inverted per item so photos become falling real objects. Books/cosmetics/sneakers drop out of your phone gallery into reality.
- **Pose-swipe sports montage (anime keeper)** (@stevenwommack) — Kaushal beat-sync rapid montage + splice transitions. Adds: camera follows ball, swipe-in cuts landing on held poses. Film a kick and follow the ball with the camera; film keeper poses with swipe-in camera moves landing on each held pose; split mid-movement as the ball flies by and chain pose shots. Real-life anime football: ball flies, keeper appears in impossible poses.
- **Isekai anime/comic template transformation (photos into animated story)** (@stevenwommack) — Kaushal AI replacement/generation. Adds: Higgsfield Isekai feature, community template, reference-animation + character photo inputs. Upload photos of people/pets (and optionally a reference animation) to an anime-template tool that re-renders them as characters in a trending anime squad/comic story. Family dinner becomes an anime squad intro; you and your partner become comic-story characters.
- **Mirror-reflection roto performance** (@premiere_gal) — OVERLAP — clone/dual video; AI Object Mask tracking Perform to a real mirror, then composite so the reflection appears to act independently / remain after you exit frame. A practical magic trick: the viewer reads one continuous room, so the impossible reflection lands harder.
- **Live-preview Effects panel auditioning** (@premiere_gal) — OVERLAP — Premiere workflow system; procedural transition library Browse Premiere v27 Effects panel with live previews on sample footage instead of a text-only list, then drag the chosen effect/transition on. Faster, less guesswork when choosing glitch/kaleidoscope/distortion looks.
- **Prompt-driven AI rough cut with review-before-commit** (@premiere_gal) — OVERLAP — AI auto-editing workflow Describe the desired rough cut in text; AI finds best takes, removes filler/silence/repeated lines, optionally places B-roll; editor approves cuts before committing. Talking-head/podcast rough cut in minutes instead of manual selects.
- **Premiere Color Mode hierarchy and colour-shift controls** (@premiere_gal) — OVERLAP — professional colour system (LOG/LUT/scopes) Grade at clip, group or sequence level in the rebuilt Color Mode, using preselected-colour shift controls (sat/hue/lum) and non-destructive style modules/presets. Faster selective colour fixes and reusable looks without stacking Lumetri instances.
- **Object-mask tracked local colour/exposure correction** (@premiere_gal) — OVERLAP — AI Object Mask tracking; professional colour system Select a subject with Object Mask, track forward/backward, then adjust only that region's exposure/colour with feathered edges. Underexposed subject pops while background stays moody; directs viewer attention.
- **One-click promptless AI effect apps** (@premiere_gal) — OVERLAP — AI replacement/generation; text animation presets Pick a prebuilt AI 'app' (glam title, super zoom, car crash) and supply only text or a photo — no prompt engineering. Viral-style effects in seconds for social content.
- **In-editor stock and layered asset-library workflow** (@premiere_gal) — OVERLAP — procedural transition library; Premiere workflow system Search stock/effects/transitions/titles inside the editor, import at chosen resolution, and customise the layered timeline assets that arrive. No download-import round trip; transitions/titles stay editable layer by layer.
- **Recreate missing B-roll from an archival photo (edit, then animate)** (@premiere_gal) — OVERLAP — AI image workflows; AI replacement/generation Edit a still photo with preservation constraints, then image-to-video animate it into B-roll that never existed; same consistency prompting relocates subjects/characters. Personal-history stories get visuals; character identity stays recognisable across scenes.
- **Rounded-crop offset animation** (@premiere_gal) — OVERLAP — split-screen & rounded-border layouts Apply Premiere's Rounded Crop effect instead of mask+expand, and keyframe its offset parameter for a sliding rounded window. Modern rounded-corner inset that moves, no manual mask work.
- **Text Animator curves and spooky title stack (Wiggle + Grow + Echo Glow)** (@premiere_gal) — OVERLAP — text animation presets; procedural motion (Wiggle/Clone/Spacer) Animate static text with Premiere Text Animator and tune animation curves; stack Wiggle (range/speed), Grow (destination scale) and Echo Glow for a horror title. Boring text gains motion; spooky title shakes, grows and glows readably.
- **Premiere mobile edit with desktop handoff** (@premiere_gal) — OVERLAP — Premiere workflow system; word-by-word auto captions Full phone workflow: order clips, pinch-zoom timeline, split/delete, layer/reposition, transitions, Enhance Speech, soundtracks, animated captions, export or send project to desktop. Rough social edit anywhere, polished later on desktop without rebuilding.
- **SFX-only sound design (no music)** (@premiere_gal) — OVERLAP — audio design (low-pass muffle + voiceover) Rebuild a scene's soundtrack from sound effects alone to prove how much story/emotion SFX carry; know iconic meme SFX and their origins for comedy timing. Viewer feels every action; silence/music gaps become intentional.
- **Native Film Impact effects and 'Surprise Me' randomisation** (@premiere_gal) — OVERLAP — procedural transition library; halation/light leaks/glint Use the 90+ Film Impact effects/transitions now built into Premiere (Camera Wiggle, VHS transition etc.), including Surprise Me to randomise a look. Plugin-grade transitions without separate subscription; randomisation breaks creative ruts.
- **Giant-person composite pipeline (expand, animate, key, unify)** (@premiere_gal) — OVERLAP — chroma key; AI replacement/generation; colour/filters/glow/curves Storyboard, expand a tight stock frame via still + generative expand, animate it, composite greenscreen performance with Ultra Key, unify with retro grade/grain, finish with scale-selling SFX. A person towers over a carnival/location convincingly enough for a skit.
- **Zoning-out keyframed lowpass + reverb** (@premiere_gal) — OVERLAP — audio design (low-pass muffle + voiceover) Keyframe lowpass cutoff and reverb dry/wet together: normal = cutoff high, mostly dry; zoned out = cutoff about 1kHz, wet up/dry down. Subjective POV: world goes muffled and distant as character dissociates.
- **Retro filmstrip vertical split-screen stack** (@premiere_gal) — OVERLAP — split-screen & rounded-border layouts; halation/light leaks/glint Stack three clips, overlay duplicated Old Film Frame per clip, add Dust & Scratches per clip, nest each, copy one retro grade across, nest all, film-burn transition, projector SFX with fade. Cohesive vintage filmstrip montage from unrelated clips.
- **Hide jump cuts with Transform motion blur** (@premiere_gal) — OVERLAP — motion blur; keyframes & easing graphs Adjustment layer over cut point with Transform scale/position keyframes, eased, shutter angle maxed, subject pushed laterally on second keyframe, short cross-dissolve, optional graphic slide-in. Jump cut disappears inside a motivated zoom/push; viewer notices graphic, not edit.
- **Product mockup image-to-video animation** (@premiere_gal) — OVERLAP — AI replacement/generation; AI image workflows Upload a designed still/mockup, prompt one motion, generate 5-10s at 1080p in chosen aspect ratio; text-to-image first if no still exists. Static product/design becomes a moving ad shot with realistic light/shadow.
- **MOGRT template customisation beyond exposed controls** (@premiere_gal) — OVERLAP — scrolling-strip/calendar templates; text animation presets Customise motion-graphics templates in Premiere and After Effects so they feel original, not stock. Template speed with bespoke brand feel.
- **AI voiceover generation with emotion/speed/comma control** (@adamwienckowski) — Filter voices by emotion, paste script, generate, then adjust speed/emotion and use commas to shape pacing before dropping into timeline. Studio-style VO in minutes, controllable emotion. Explainers, ads, faceless channels.
- **Text-behind-subject sandwich with Magic Mask** (@adamwienckowski) — Stack: main clip, text above it, duplicated clip on top masked around subject, so text appears sandwiched between subject and background. Depth; subject pops over typography. Titles, hooks, fashion/product Reels.
- **Gaussian-blur word fade-in text (Fusion Text+)** (@adamwienckowski) — One word per Text+ clip; Gaussian blur + opacity keyframed from blurred/invisible to sharp/100% over a few frames; duplicate, change word, reposition per word. Soft cinematic word-by-word reveal. Premium/minimal titles, quotes, hooks.
- **Yo-Yo Zoom match-zoom transition** (@adamwienckowski) — Wide shot zooms rapidly into face; next shot starts zoomed on face in new location and zooms out to reveal it. Playful location change without cutaway. Vlogs, tutorials, travel, comedy.
- **Muffled audio via low-pass filter (DaVinci + Premiere)** (@adamwienckowski) — Drag Low Pass onto clip (DaVinci Audio FX / Premiere Effects), shift-drag the cutoff dot left until muffled to taste; Premiere via Effect Controls > Edit. Through-wall / memory / underwater / phone-in-pocket feel; contrast when clarity returns. Transitions, POV, flashbacks, comedy.
- **Beginner DaVinci colour: Correct / Grade / Log three-node system** (@adamwienckowski) — Shift+6 to Colour page; Alt/Option+S add nodes named Correct, Grade, and third only for LOG/flat. Correct node: make it look real (blacks black, whites white) with wheels — offset/global, gain/highlights, gamma/mids, lift/shadows — plus temperature and saturation. Grade node: creative colour or LUT, reduce LUT gain to 0.3 if too intense. Copy grade to other clips, minor adjustments. Clean, consistent colour without advanced colour science. Beginner grading, matching clips, LUT use.
- **AI caption + transition + music-description pipeline (Submagic)** (@adamwienckowski) — Rough-cut pauses first, upload to Submagic, pick/customise caption style, auto-generate transitions, pick song using generated description. Claims editing time cut 56%, videos under an hour (sponsored claim). Fast captioned short-form with animated text. Talking-head at volume, silent-viewing audiences.
- **All-in-one AI editor workflow (VEED)** (@adamwienckowski) — Text-to-video, AI B-roll, auto subtitles/customisable captions, templates in one simple platform instead of multiple subscriptions (he cites up to $200/month stack). Sponsored. Beginner-friendly creation without pro editor learning curve. Small business, quick social video.
- **Creator systems: templates, locked settings, hook-weighted effort, 8-step pipeline** (@adamwienckowski) — Don't split effort equally: hook section matters most. Lock camera settings, project/editing templates (folders: timelines/footage/audio/graphics/adjustments visible), idea routines from day one. Pipeline: gather inspiration, idea dump, (step 3 not in stored text), perfect hook, script+storyboard, shot list, shoot, edit. Rapid variant: idea prompt, 5-point script, choose song, cut pauses. No starting-from-scratch feeling; consistent quality and speed. Anyone posting weekly+.
- **Unique visual identity resources: LUTs, brand archetype, fonts** (@adamwienckowski) — Use LUTs, a brand archetype, and deliberate font choices (plus DaVinci) to make videos recognisably yours. Specific resources not recoverable from stored text. Recognisability in feed within one frame. Creators building a look.
- **Cutout flash reveal** (@sanjay_editx7) — cutout/background change/stroke; strobe & invert flash Isolate the subject with auto background removal, layer it over the original, then flash/jitter it in so the subject pops before the scene resolves. Bright subject-first reveal; viewer eye locks on person/vehicle instantly.
- **Shake / flicker / jitter transition system** (@sanjay_editx7) — keyframes & easing graphs; procedural transition library; procedural motion (Wiggle) The profile's core recipe: split/duplicate a 1–3s clip, add a graph curve, then stack CapCut Shake/Vertical Flicker/Jitter effects at tuned Speed/Intensity, often with a blur layer. Aggressive rhythmic judder on the beat; still photos feel like video.
- **Clone / duplicate subject & flipped hover** (@sanjay_editx7) — clone/dual video; cutout Cut out the subject and place a second copy beside it (clone) or rotated 180° above it (hovering mirror twin). Surreal doubling; instantly signals 'edit' skill and stops scroll.
- **Shutter / Polaroid & slide-frame overlays** (@sanjay_editx7) — movie carousel/curved panels; split-screen & rounded-border layouts Layer instant-photo/shutter frame effects over footage so the scene appears as sliding printed frames, often with a whoosh. Nostalgic scrapbook motion; multiple moments visible at once.
- **Inverted / line-art / BG-projection background treatment** (@sanjay_editx7) — strobe & invert flash; double-exposure silhouette; cutout Keep the subject normal (or outlined) while the background becomes line-art, inverted, black-and-white projection or glowing night version of itself. Graphic poster look; subject separates violently from environment.
- **Smooth zoom / slide with graph easing + blur** (@sanjay_editx7) — slide/zoom photo movement; keyframes & easing graphs; focus blur Pinch/keyframe a zoom or slide between two framings and shape it with Flow/Ease graphs, optionally keyframing oblique/blur from max to zero. Buttery camera move from a still photo; premium slow reveal.
- **Rotation transitions: spin / flip / swing / photo-swing** (@sanjay_editx7) — procedural transition library; keyframes & easing Rotate the frame/subject through a spin, flip or swing at the cut, shaped by graphs and a preset transition. Playful whip of motion hiding the cut; hair/outfit movement amplified.
- **Sketch / comic / film-wave stylisation** (@sanjay_editx7) — colour/filters/glow/curves; halftone & batch frame processing Apply chalk-sketch, comic or vintage film-wave effects, usually stacked with a shake so the stylisation flashes at the accent. Hand-drawn / retro-film texture breaking up clean footage.
- **Cutout float / flow / dark / masking reveal** (@sanjay_editx7) — masking & feathered reveals; cutout; AI Object Mask tracking Auto-cutout the subject and float/flow it over a duplicate or different background, or reveal it through a horizontal mask so it appears to move between surfaces. Subject levitates or slides between worlds; seamless composite illusion.
- **Diamond / mosaic / pixel blur transition** (@sanjay_editx7) — focus blur/bokeh/tilt-shift; halftone & batch frame processing Pixelate/diamond-blur the frame at the cut (or pixel-scan a cutout) so detail dissolves into geometric blocks then resolves. Digital dissolve; hides a jump cut while looking intentional.
- **3D chromatic text (Player 3 style)** (@sanjay_editx7) — text animation presets; RGB split/CRT screenshot animation Large title text treated with a chromatic/rotated texture effect so it looks extruded and glitchy-3D over the scene. Bold poster title; channel branding moment.
- **Cinematic / dreamy colour recipes** (@sanjay_editx7) — colour/filters/glow/curves; professional colour system (LOG/LUT/scopes) Filter-first grade: pick a named CapCut filter, then hand-tune brightness/contrast/saturation/sharpen to a repeatable recipe. Moody cinematic or soft golden look in under a minute.
- **Blur-zoom / cross-blur transition** (@sanjay_editx7) — focus blur; splice/blend & opacity transitions; motion blur Zoom/distort animation plus blur effect so the cut happens inside a soft smear. Smooth outfit/pose change without hard cut.
- **Wide / fisheye distortion** (@sanjay_editx7) — procedural transition library (distortion family) Warp the frame with wide-angle distortion parameters for a bulging, action-cam look. Exaggerated wheel/grass foreground; energetic distortion accent.
- **Speed ramp / velocity + motion blur** (@sanjay_editx7) — speed ramping/slow motion; motion blur; keyframes & easing Custom speed curve (U-shape, dip, or slow-to-fast) on a short clip, smoothed with motion blur and the same graph copied to all clips. Cinematic slow-mo hero moment inside fast montage; the other house staple.
- **Glitch / flash / inverted / exposure strobe transitions** (@sanjay_editx7) — strobe & invert flash; RGB split/CRT; procedural transitions Brief glitch, light-flash, inverted-cut or exposure blow-out at the cut, usually after a Flow/Ease graph. Electric cut; energy spike hiding shot change. Includes the profile's #3 Reel (flash distortion, 191K plays).
- **Manual velocity keyframe shake** (@sanjay_editx7) — keyframes & easing graphs; procedural motion (Wiggle) Hand-keyframed position/scale shake with the same animation graph applied to every keyframe, finished with Messy Blur distortion. Organic, dance-synced shake that follows body movement rather than a preset.
- **Zoom-cutout emerge / freeze cutout zoom** (@sanjay_editx7) — cutout; clone/dual; slide/zoom movement; AI mask Cutout of vehicle/subject scaled up from behind/inside the main subject, or frozen cutout zooming over its own shot — the profile's biggest hit (1.0M plays). Subject appears to emerge/grow toward camera; strong depth trick.
- **Ripple / shockwave dissolve** (@sanjay_editx7) — procedural transition library Water-like ripple or shock ring distorts the frame at the cut, tuned by speed/twist. Fluid transition; softer than glitch/shake accents.
- **Soft glow / delicate rays / halation** (@sanjay_editx7) — halation/light leaks/glint; colour/glow Bloom/rays effect pushed to high values for dreamy glow, balanced with sharpen so detail survives. Soft romantic/dreamy atmosphere; highlights bleed.
- **Preset cutout transitions: unfold / brush / watch-clock** (@sanjay_editx7) — cutout; procedural transition library Cutout subject plus a named preset animation that unfolds, brush-paints or clock-wipes the scene change. Themed reveal (paper unfold, paint brush, Roman clock) with subject continuity.
- **Seamless Mix / combo-animation transition** (@sanjay_editx7) — splice/blend & opacity transitions; procedural transitions Split a clip and place a Mix/combo transition with Ease In so two angles melt seamlessly. Invisible-ish cut; calm contrast to shake/glitch accents.
- **Memory-flashback translucent composite** (@sanjay_editx7) — double-exposure silhouette; masking & feathered reveals; cutout Foreground cutout subject over a translucent glowing memory scene, blended with a circular mask. Nostalgic story beat in one frame; emotional contrast to car/shake content.
- **Overlay text animation (bake + chroma)** (@sanjay_editx7) — text animation presets; chroma key; lyrics/kinetic typography (adjacent) Animated bold text exported and chroma-composited so it sits in the scene over the vehicle. (Workflow detail in bake-and-reimport skill; listed separately as text skill.) Branded title integrated with footage, not a caption sticker.
- **CapCut effect-search stacking workflow (meta-skill)** (@sanjay_editx7) — CapCut timeline basics; procedural transition library; AI auto-editing workflow (adjacent) The repeatable production system behind all 100 Reels: preview result first, screen-record timeline, split/duplicate, graph curve, search effect by keyword, apply, tune sliders, replay result, caption as '[Effect] Tutorial + Save this Reel'. Consistent daily tutorial output; viewers can copy in minutes.
- **Freeze-frame cutout transition system** (@rajxeditx_04) — Freeze a frame, duplicate as overlay, auto-remove background, then animate the cutout (In animation, slide, pop, flash) into the next shot. Subject pops/slides/flashes between poses while background changes — the dominant Raj transition grammar. Portrait, saree/fashion, car and devotional photo reels.
- **Named preset transition + SFX catalogue** (@rajxeditx_04) — Pick a named CapCut transition/animation preset (Half Slide, X-Glass, Fluid Clash, Ripple Wipe, Smooth Stretch, Slight Morph, Replica Wave, Horizon Clasp, Triplet Slice…), apply to all cuts, and spot a matching whoosh/shutter/glitch SFX on each cut. Instant professional-feeling cuts; each preset name is a searchable trend unit. Photo slideshows, fashion/car montages needing fast polish.
- **Beat-sync photo montage (zoom/swing)** (@rajxeditx_04) — Auto-generate beat markers, cut photos on beats, add Zoom Swing/zoom-rotation and Overlapping transitions so stills pulse with music. Photos feel like a music video; subject grows to fill frame on the drop. Bestie, fashion, bike/car photo reels.
- **Masking wipe transitions (diagonal/horizontal/circle/eye)** (@rajxeditx_04) — Overlay next clip and animate a shaped mask (rotated horizontal split ~30°, mirror, circle, eye-blink) with feather to wipe between scenes. Smooth directional reveal instead of hard cut; eye/circle wipes feel cinematic. Nature, travel, anime, portrait transitions.
- **Text-behind-subject layer sandwich** (@rajxeditx_04) — Duplicate clip, cut out subject, place large text between original background and cutout foreground so letters pass behind the person; optionally keyframe text slide-in. Depth illusion: typography lives inside the scene, not on top of it. Travel (place name), dance, mountain, intro titles.
- **Video-inside-text via bake, splice and chroma key** (@rajxeditx_04) — Render animated text on black/white/green, export, reimport as overlay over footage, use Splice Darken/Lighten or Chroma Key so footage shows only inside letters; split halves for split-reveal. Title becomes a window into the scene; split halves opening is a strong intro. Cinematic intros, travel titles, nature reels.
- **Colour/glow filter-stack formulas with HSL** (@rajxeditx_04) — Stack named filters/effects in a fixed recipe with numeric sliders: e.g. HD Pet + Backlight Fix + Dreamy Glow (Glow 63/Range 53/Size 27); or HD Upscale + Love City 2 + Clear II + HSL green hue -100/sat +47/light +10 + Radial Blur 2. Flat phone footage becomes dreamy, warm, 'new iPhone' cinematic in under a minute. Outdoor portraits, saree/fashion, greenery footage.
- **Translucent overlay blend (flower / old footage / noise)** (@rajxeditx_04) — Full-screen overlay clip (pink lilies, old-footage texture, noise) at reduced opacity over portrait footage. Dreamy, romantic, vintage texture without reshooting. Aesthetic portrait, devotional, nostalgic edits.
- **AI image transformation prompts (ChatGPT/Gemini photo edits)** (@rajxeditx_04) — Upload personal photo to ChatGPT/Gemini with a style prompt (glowing aesthetic, 1980s cinema portrait, matching hoodie couple, Independence Day poster, sky replacement, superhero look) and iterate. Studio/poster looks from a selfie in seconds; highly shareable. Profile photos, festival posters, couple edits, sky fixes.
- **AI video generation from reference identity + motion** (@rajxeditx_04) — Feed reference photo (identity) plus reference video/prompt (motion, scene) to Google Flow/Gemini/Omni: recreate walk/pose timing with new face, Diwali fireworks slow-mo, toy-to-real car, FPV drone from villa photo, two-person cinematic meeting. Impossible/cinematic shots from one photo; viral transition material. Flex/aura edits, festival greetings, car/drone showcases.
- **AI agent auto-editing demos (InVideo)** (@rajxeditx_04) — Prompt an in-editor AI agent with reference image + detailed shot list/timing; agent returns edited/generated sequence (firestorm, construction timelapse, astral projection, kinetic lyrics, grid/stack effects). Whole edit generated from a prompt; showcases rather than manual tutorials in this profile. Promotional demos, VFX concepts, lyric videos.
- **Trending template application with smooth slow motion** (@rajxeditx_04) — Search CapCut templates by trend/song name, insert own clip, apply Smooth slow motion (~50%), export AI Ultra HD. Instant trending lyric/aesthetic reel with minimal skill. Lyric reels, face-tracking trends, quality-upscale trend.
- **Auto Reframe horizontal to vertical with subject tracking** (@rajxeditx_04) — CapCut Auto Reframe to 9:16 automatically tracks subject in horizontal movie/drama clip; adjust camera movement speed and manual resize. Full-screen vertical drama/movie clips for Reels without manual keyframing. Movie scenes, drama clips, landscape footage repurposing.
- **AI camera/face motion tracking** (@rajxeditx_04) — CapCut Track > Body/Face: AI keeps dancer/face centred, with Rotate and Blur canvas settings; or face-motion template with smooth slow motion. Static dance clip feels like a camera operator following every move. Dance, fashion walk, face close-ups.
- **Privacy face blur via isolated face cutout layer** (@rajxeditx_04) — Duplicate clip, custom-cutout only the face, apply Blur effect to that layer so blur follows face without manual keyframes (emoji alternative shown first). Identity hidden smoothly and naturally in public footage. Privacy, bystanders, minors, client confidentiality.
- **Fake rolling wheel on a static car** (@rajxeditx_04) — Duplicate static car clip, circle-mask the tyre, place masked layer under main clip, keyframe slight zoom-out, duplicate/repeat to simulate rolling. Parked car appears to roll; showroom clip becomes dynamic. Car edits from photos/showroom clips.
- **Multi-panel / stack / carousel layouts** (@rajxeditx_04) — Duplicate one clip/photo into panels: diary-frame vertical strip, 3-layer 16:9 stack at 0.4x slow-mo, panel-pop/quarter-block/slanted slices, grid puzzle, stack-multiply trailing copies, 3D carousel duplicates with circular mask. One photo/clip fills frame with designed, moving geometry. Client photos, fashion, car grid, devotional images.
- **Smoke depth-map silhouette transition** (@rajxeditx_04) — Use AI depth tool to turn subject into depth silhouette, add smoke styling, transition between poses/players. Subject dissolves into smoky depth ghost — sports-edit staple. Football/sports, dramatic portrait transitions.
- **Speed ramping / smooth slow motion** (@rajxeditx_04) — Curve-based smooth slow motion, 0.4x stack clips, ~50% template slow-mo, flash slow-change with white overlay keyframes. Dreamy slow poses, beat-drop emphasis, flash transitions. Fashion, dance, car, template reels.
- **Export quality / AI UHD upscale workflow** (@rajxeditx_04) — Export at AI Ultra HD/1080p; 144p-to-4K template trend applies enhancement template then exports upscaled result. Crisp uploads, less Instagram compression damage. All reels, especially photo montages and templates.
- **Object/logo pop-out cutout scale animation** (@rajxeditx_04) — Custom-brush isolate a small object (car logo, shoe) or person, layer over scene, keyframe scale/position with Flow 2/Quad Ease so it floats toward viewer while background zooms. Badge/product/person leaps out of frame — premium car/product feel. Car logos, sneakers, devotional/fashion pop-ups, character intros.
- **Subject-locked background cycling on the beat** (@rajxeditx_04) — Cut out rider/subject once, keep them centred, cycle background clips behind them revealed by horizontal mirror mask wipe timed to beats. Subject rides through rapidly changing worlds without moving camera. Bike/car, travel, fashion background-swap reels.
- **Diagonal selective-colour side-slice strip** (@rajxeditx_04) — Duplicate clip desaturated to B&W, diagonal Mirror mask reveals colour version as a moving strip; second masked black overlay sharpens strip edge; repeat/invert for B&W-to-colour reveals. Comic/anime poster energy; colour slashes across monochrome frame. Anime, superhero, devotional B&W-to-colour reveals.

## Master skills index — all 113 skill groups

| # | Skill | Status | Category/source | Difficulty | Agent implementability |
|---:|---|---|---|---|---|
| 1 | CapCut timeline basics and project workflow | Existing | Foundation · @editionbykaush | Beginner | High |
| 2 | Keyframe animation and easing graphs | Existing | Foundation · @editionbykaush | Beginner | High |
| 3 | Beat-sync editing and rapid montage | Existing | Rhythm · @editionbykaush | Beginner | High |
| 4 | Masking and feathered reveals | Existing | Compositing · @editionbykaush | Intermediate | High |
| 5 | Splice/blend modes and opacity transitions | Existing | Compositing · @editionbykaush | Beginner | High |
| 6 | Text animation presets | Existing | Text · @editionbykaush | Beginner | High |
| 7 | Video-inside-text (text as a mask) | Existing | Text · @editionbykaush | Intermediate | High |
| 8 | Text-bar strip reveal | Existing | Text · @editionbykaush | Beginner | High |
| 9 | Slide, zoom and photo-movement animation | Existing | Motion · @editionbykaush | Beginner | High |
| 10 | Movie carousel and curved panel compositions | Existing | Layout · @editionbykaush | Intermediate | High |
| 11 | Cutout, background removal/replacement and stroke outlines | Existing | Compositing · @editionbykaush | Intermediate | Medium |
| 12 | Privacy face-blur that follows the subject | Existing | Compositing · @editionbykaush | Intermediate | Medium |
| 13 | Clone / dual-video effect | Existing | Compositing · @editionbykaush | Intermediate | Medium |
| 14 | Eye-masking composite | Existing | Compositing · @editionbykaush | Advanced | Medium |
| 15 | Chroma key (green-screen removal) | Existing | Compositing · @editionbykaush | Intermediate | High |
| 16 | Motion blur | Existing | Effects · @editionbykaush | Beginner | High |
| 17 | Reverse and unlink utilities | Existing | Foundation · @editionbykaush | Beginner | High |
| 18 | Speed ramping and smooth slow motion | Existing | Rhythm · @editionbykaush | Intermediate | High |
| 19 | Colour grading, filters, glow and curves | Existing | Colour · @editionbykaush | Intermediate | High |
| 20 | Export quality and AI enhancement/upscaling | Existing | Workflow · @editionbykaush | Beginner | Medium |
| 21 | AI object/person replacement and generation | Existing | AI · @editionbykaush | Intermediate | Medium |
| 22 | AI auto-editing tool workflow | Existing | AI · @editionbykaush | Beginner | Medium |
| 23 | Lyrics and kinetic-typography edits | Existing | Text · @editionbykaush | Intermediate | High |
| 24 | Depth-graph silhouette effect | Existing | Effects · @editionbykaush | Advanced | Medium |
| 25 | Scrolling-strip, blind and calendar-intro templates | Existing | Layout · @editionbykaush | Intermediate | High |
| 26 | Procedural transition library | Existing | Transitions · @justinodisho | Intermediate | High |
| 27 | Strobe and invert-flash editing | Existing | Effects · @justinodisho | Beginner | High |
| 28 | Pixel-stretch effect | Existing | Effects · @justinodisho | Intermediate | High |
| 29 | Light simulation: halation, light leaks and glint | Existing | Colour/Effects · @justinodisho | Intermediate | High |
| 30 | RGB split, chromatic aberration and CRT/mosaic animation | Existing | Effects · @justinodisho | Intermediate | High |
| 31 | Focus blur, bokeh and tilt-shift | Existing | Effects · @justinodisho | Intermediate | High |
| 32 | AI Object Mask tracking | Existing | Compositing · @justinodisho | Intermediate | Medium |
| 33 | Double-exposure silhouette | Existing | Compositing · @justinodisho | Intermediate | Medium |
| 34 | Halftone pop-art and batch frame processing | Existing | Effects · @justinodisho | Intermediate | High |
| 35 | Procedural motion graphics (Wiggle, Clone, Spacer) | Existing | Motion · @justinodisho | Intermediate | High |
| 36 | Audio design: low-pass muffle and voiceover workflow | Existing | Audio · @justinodisho | Intermediate | High |
| 37 | Word-by-word auto captions | Existing | Text/Audio · @justinodisho | Beginner | High |
| 38 | Premiere workflow system | Existing | Workflow · @justinodisho | Beginner | High |
| 39 | Split-screen and rounded-border layouts | Existing | Layout · @justinodisho | Beginner | High |
| 40 | GTA-style sliver track-matte intro | Existing | Compositing · @justinodisho | Advanced | Medium |
| 41 | Professional colour system (LOG/LUT/scopes) | Existing | Colour · @justinodisho | Advanced | High |
| 42 | AI image workflows | Existing | AI · @justinodisho | Intermediate | Medium |
| 43 | Two-stage LLM prompt compilation for AI video | **New** | @stevenwommack | Medium | — |
| 44 | AI frame-anchored continuation & first/last-frame bridge transition | **New** | @stevenwommack + @premiere_gal | Medium | Medium |
| 45 | Stop-motion by interval deletion (continuous take, cut the hands) | **New** | @stevenwommack | Easy | — |
| 46 | Freeze-step reveal with hand-drawn outline | **New** | @stevenwommack | Medium | — |
| 47 | Marker-based alignment montage (head-X / eye-dot registration) | **New** | @stevenwommack | Medium | — |
| 48 | iPhone Spatial Scene wiggle capture with sticker-depth layering | **New** | @stevenwommack | Medium | — |
| 49 | Lyric-pose photobooth strip (manual CapCut method + auto editor) | **New** | @stevenwommack | Easy | — |
| 50 | Activity-stamp choreographed overlay (Strava-style data graphic) | **New** | @stevenwommack | Easy | — |
| 51 | In-camera exposure-pull sky reveal | **New** | @stevenwommack | Easy | — |
| 52 | Lens-switch zoom-out location reveal (4x to wide, in-camera) | **New** | @stevenwommack | Easy | — |
| 53 | Composition system: gap / diagonal / grid / H-cut / V-shape / focus point / centre | **New** | @stevenwommack | Easy | — |
| 54 | Alternating-scene flicker by chunk deletion | **New** | @stevenwommack | Medium | — |
| 55 | Audio event-curve reactive generation | **New** | @premiere_gal | Intermediate | High |
| 56 | Geometry-aware (context-aware) brush painting | **New** | @premiere_gal | Beginner | Low |
| 57 | AI reframe / aspect-ratio outpainting | **New** | @premiere_gal | Beginner | Medium |
| 58 | Generative time-of-day / reference-frame shot transformation | **New** | @premiere_gal | Intermediate | Medium |
| 59 | Voice-guided generative sound effects (prompt + record guide) | **New** | @premiere_gal | Beginner | Medium |
| 60 | Transcript-based profanity censoring | **New** | @premiere_gal | Beginner | High |
| 61 | Automatic project-panel sorting by asset type | **New** | @premiere_gal | Beginner | High |
| 62 | Video-to-sound automatic ambience and transition SFX | **New** | @premiere_gal | Beginner | Medium |
| 63 | Music Remix to exact duration with natural ending | **New** | @premiere_gal | Beginner | Medium |
| 64 | Clipboard image paste straight to timeline | **New** | @premiere_gal | Beginner | High |
| 65 | Pose match-cut across changing locations | **New** | @premiere_gal | Intermediate | Medium |
| 66 | AI avatar pickup lines and multilingual dub | **New** | @premiere_gal | Intermediate | Low |
| 67 | Generative-fill selection strategy and preserve prompts | **New** | @premiere_gal | Beginner | Medium |
| 68 | Harmonize-then-composite a person into a scene | **New** | @premiere_gal | Intermediate | Medium |
| 69 | Camera-angle variants of a finished design for A/B testing | **New** | @premiere_gal | Beginner | Medium |
| 70 | Alpha effect removal of fake-PNG / solid backgrounds | **New** | @premiere_gal | Beginner | High |
| 71 | Search-by-song music matching | **New** | @premiere_gal | Beginner | Medium |
| 72 | Remote cloud filespace and camera-to-cloud team workflow | **New** | @premiere_gal | Intermediate | Medium |
| 73 | After Effects 3D camera target-layer fly-through | **New** | @premiere_gal | Intermediate | Medium |
| 74 | Distant PA / airport speaker voice chain | **New** | @premiere_gal | Intermediate | High |
| 75 | Monster / demon voice chain | **New** | @premiere_gal | Intermediate | High |
| 76 | Voice-to-voice conversion and TTS voice design | **New** | @premiere_gal | Beginner | Medium |
| 77 | Liquid-glass UI/title look | **New** | @premiere_gal | Intermediate | High |
| 78 | AI thumbnail sketch-to-designer handoff | **New** | @premiere_gal | Beginner | Medium |
| 79 | Kishotenketsu four-part story structure | **New** | @adamwienckowski | Beginner | High |
| 80 | Kuleshov-effect juxtaposition editing | **New** | @adamwienckowski | Intermediate | Medium |
| 81 | Emotion-led hook + five-person clarity test | **New** | @adamwienckowski | Beginner | High |
| 82 | BENS hook formula (Big, Easy, New, Safe) | **New** | @adamwienckowski | Beginner | High |
| 83 | Scriptwriting system: structure, one-line spacing, readability, rest | **New** | @adamwienckowski | Beginner | High |
| 84 | Storyboarding and shot-list previsualisation | **New** | @adamwienckowski | Beginner | High |
| 85 | Topic-Concept-Idea diagnostic | **New** | @adamwienckowski | Beginner | High |
| 86 | Idea-generation research system | **New** | @adamwienckowski | Beginner | Medium |
| 87 | Logline: Problem-Intention-Obstacle-Solution | **New** | @adamwienckowski | Intermediate | High |
| 88 | Dual-story braid (personal + process) | **New** | @adamwienckowski | Intermediate | Medium |
| 89 | Music restructuring: duplicate section + riser to hit the hook | **New** | @adamwienckowski | Intermediate | High |
| 90 | Automatic silence/pause removal (DaVinci, CapCut, Premiere) | **New** | @adamwienckowski | Beginner | High |
| 91 | Background-noise removal and voice isolation (Premiere, DaVinci, CapCut) | **New** | @adamwienckowski | Beginner | Medium |
| 92 | Phrase-search movie/TV clip sourcing (PlayPhrase.me) | **New** | @adamwienckowski | Beginner | Medium |
| 93 | Trending-audio and SFX resource workflow | **New** | @adamwienckowski | Beginner | Medium |
| 94 | Phone as monitor, QC screen, and teleprompter | **New** | @adamwienckowski | Beginner | Low |
| 95 | Reference mashup: steal one element from many, add twist | **New** | @adamwienckowski | Intermediate | Medium |
| 96 | Top-down lighting build for small studio | **New** | @adamwienckowski | Intermediate | Low |
| 97 | Infinite-echo motion trail | **New** | @sanjay_editx7 | Easy | High |
| 98 | Localized detail isolation & enhancement (logo / wheel) | **New** | @sanjay_editx7 | Medium | High |
| 99 | Puzzle / shatter / broken-glass transition | **New** | @sanjay_editx7 | Easy | Medium |
| 100 | Boomerang seamless loop | **New** | @sanjay_editx7 | Easy | High |
| 101 | Scan / outline tracing (body lining, flood scan, holoscan) | **New** | @sanjay_editx7 | Easy | High |
| 102 | Particle / environment VFX overlays | **New** | @sanjay_editx7 | Easy | High |
| 103 | Masked-region animation: wheel spin & colour-wheel hue cycle | **New** | @sanjay_editx7 | Medium | High |
| 104 | Invisible / liquid-refraction subject | **New** | @sanjay_editx7 | Easy | Medium |
| 105 | Bake-and-reimport effected layer + mask/chroma composite | **New** | @sanjay_editx7 | Medium | High |
| 106 | SFX spotting & sync for transitions/VFX | **New** | @sanjay_editx7 | Easy | High |
| 107 | Annular rolling text orbit around a foreground object | **New** | @rajxeditx_04 | Beginner–Intermediate | High |
| 108 | Player 3 pseudo-3D tilt for flat overlays | **New** | @rajxeditx_04 | Beginner | Medium |
| 109 | Template pre-conditioning: pre-crop and pre-trim before applying a trending template | **New** | @rajxeditx_04 | Beginner | High |
| 110 | Metadata unlock for Instagram 360-degree Story spin | **New** | @rajxeditx_04 | Beginner | Low |
| 111 | Hand-drawn Order-In stroke as a video matte | **New** | @rajxeditx_04 | Intermediate | High |
| 112 | Circular-mask tunnel zoom through a wheel/object aperture loop | **New** | @rajxeditx_04 | Intermediate | High |
| 113 | Replace-media slot cloning for photo montages | **New** | @rajxeditx_04 | Beginner–Intermediate | High |

## Phased implementation roadmap for the agent

**Phase 1 — Core timeline engine (Kaushal foundation).** Trim/split/overlay/mask/keyframe/blend primitives in FFmpeg/MoviePy; beat-sync; text animation; captions. Everything else composes from these.

**Phase 2 — High-value code effects (Justin + Sanjay + Raj).** Transition library, strobe/invert, pixel stretch, RGB split, echo trail, boomerang, scan/outline tracing, particle overlays, masked-region animation, annular text orbit, hand-drawn stroke matte, replace-media slot cloning. All High implementability, no external APIs.

**Phase 3 — Audio intelligence (Premiere Gal + Adam + Justin).** Silence removal, noise isolation, profanity censoring, voice chains (PA/monster/low-pass), music restructuring/remix, SFX spotting, word-by-word captions. Whisper + librosa + FFmpeg filters.

**Phase 4 — Story & hook QA (Adam).** BENS hook check, five-person clarity test as LLM rubric, Kishotenketsu/logline templates, Topic-Concept-Idea diagnostic, scriptwriting system. Run as pre-production gates before rendering.

**Phase 5 — AI-assisted generation (Steven + Premiere Gal).** Two-stage prompt compilation, frame-anchored continuation/first-last-frame bridges, AI reframe/outpainting, generative time-of-day, avatar/dub, harmonize-then-composite. Agent automates prep/splice/QC; generation via external model APIs.

**Phase 6 — Segmentation-dependent compositing.** Object Mask tracking, clone/dual, face-blur, cutout systems, double exposure. Needs one good segmentation model; unlocks many Medium skills at once.

**Phase 7 — Workflow & delivery.** Project sorting, template pre-conditioning, export/AI enhancement, cloud filespace, thumbnail variants/A-B testing, metadata/platform tricks last (fragile, Low).

## Appendix A — Posts analysed per profile

### @stevenwommack (100 posts)

| Date | Type | Class | Plays | Likes | Comments | Topic | Link |
|---|---|---|---:|---:|---:|---|---|
| 2026-12-22 | reel/video | tutorial | — | — | 4 | Double-horizon mirror landscape | [Reel](https://www.instagram.com/reel/DhP4WRyRD6S/) |
| 2026-12-20 | reel/video | tutorial | 987666 | 16657 | 7975 | AI anime fight via prompt compiler | [Reel](https://www.instagram.com/reel/DhLG4RjRQpE/) |
| 2026-12-19 | reel/video | tutorial | 1880725 | 39848 | 88 | Motorbike jump composite | [Reel](https://www.instagram.com/reel/DhIPQpbxNF6/) |
| 2026-12-18 | reel/video | other | — | — | 30 | Compilation: 4 running/Strava effects | [Reel](https://www.instagram.com/reel/DhGI5q6Rxjo/) |
| 2026-12-18 | reel/video | tutorial | — | — | 69 | Card/passport swipe location reveal | [Reel](https://www.instagram.com/reel/DhF8BsbxOBm/) |
| 2026-12-17 | reel/video | tutorial | 1821309 | 74601 | 340 | AI anime squad from family photos | [Reel](https://www.instagram.com/reel/DhDkISMx9DC/) |
| 2026-12-17 | reel/video | tutorial | 10122 | 145 | 1 | 2026 recap frame-in-frame template | [Reel](https://www.instagram.com/reel/DhDUH_jxybN/) |
| 2026-12-17 | reel/video | tutorial | — | — | 34 | 2026 by-month recap template | [Reel](https://www.instagram.com/reel/DhDFsPjR1NR/) |
| 2026-12-16 | reel/video | other | — | — | 40 | Compilation: 4 travel effects | [Reel](https://www.instagram.com/reel/DhA6IsNRKwM/) |
| 2026-12-16 | reel/video | tutorial | 1105364 | 21669 | 8344 | AI anime fight, Kling prompt compiler | [Reel](https://www.instagram.com/reel/DhAdmmVxmLv/) |
| 2026-12-15 | reel/video | tutorial | — | — | 755 | AI cap-throw slow-motion from references | [Reel](https://www.instagram.com/reel/Dg-bzeMRmpS/) |
| 2026-12-15 | reel/video | tutorial | 707678 | 10574 | 58 | Umbrella outfit-change match cut | [Reel](https://www.instagram.com/reel/Dg92W7exy69/) |
| 2026-12-14 | reel/video | tutorial | 729299 | 10419 | 59 | Jump-apex outfit montage | [Reel](https://www.instagram.com/reel/Dg7KFksRjkr/) |
| 2026-12-13 | reel/video | tutorial | — | — | 903 | AI stop-motion drawing kiss scene | [Reel](https://www.instagram.com/reel/Dg47fqNRuIU/) |
| 2026-12-13 | reel/video | tutorial | 1119919 | 8179 | 51 | Lean-out teleport walk-in, speed curve | [Reel](https://www.instagram.com/reel/Dg4sQLVx4-2/) |
| 2026-12-12 | reel/video | tutorial | 999890 | 20479 | 64 | Sudden car-stop opacity composite | [Reel](https://www.instagram.com/reel/Dg2wManR63X/) |
| 2026-12-11 | reel/video | tutorial | — | — | 40 | Stop-motion plate decorating | [Reel](https://www.instagram.com/reel/DgznngWxLb6/) |
| 2026-12-10 | reel/video | tutorial | 1425916 | 29092 | 67 | Finger-circle location reveal | [Reel](https://www.instagram.com/reel/DgxoAsFxB-O/) |
| 2026-12-10 | reel/video | tutorial | — | — | 74 | AI comic-story character insert | [Reel](https://www.instagram.com/reel/Dgw-pwwxXAe/) |
| 2026-12-09 | reel/video | tutorial | 1172144 | 17355 | 48 | Horizon text behind subject | [Reel](https://www.instagram.com/reel/DguVQOTx0pD/) |
| 2026-12-08 | reel/video | tutorial | 709569 | 12886 | 152 | 2026 recap frame-in-frame template (repost) | [Reel](https://www.instagram.com/reel/Dgsf544Rdpg/) |
| 2026-12-06 | reel/video | tutorial | 1024812 | 16688 | 8020 | AI anime cooking from recipe prompt | [Reel](https://www.instagram.com/reel/Dgm0iRwRjQK/) |
| 2026-12-04 | reel/video | tutorial | 2253084 | 89056 | 169 | Recursive frame-in-frame photo zoom | [Reel](https://www.instagram.com/reel/DghbHBSR8UN/) |
| 2026-12-03 | reel/video | tutorial | 818632 | 25433 | 100 | Composition techniques in Hong Kong | [Reel](https://www.instagram.com/reel/Dge7Tw1zld7/) |
| 2026-12-02 | reel/video | tutorial | 1024062 | 8123 | 52 | Exposure-pull sky reveal | [Reel](https://www.instagram.com/reel/DgcZhuBRyiu/) |
| 2026-12-01 | reel/video | other | — | — | 425 | ManyChat freebie follow-gate | [Reel](https://www.instagram.com/reel/DgadYj2SflJ/) |
| 2026-12-01 | reel/video | tutorial | 564310 | 10598 | 60 | Freeze subject over moving background carousel | [Reel](https://www.instagram.com/reel/DgZy4Say0z4/) |
| 2026-11-30 | carousel | showcase | — | 23879 | 180 | Freeze-frame Hong Kong carousel | [Reel](https://www.instagram.com/p/DgZIwtlESV2/) |
| 2026-11-30 | reel/video | tutorial | — | — | 604 | Splash freeze-frame AI orbit | [Reel](https://www.instagram.com/reel/DgXc7YxSHU8/) |
| 2026-11-29 | reel/video | tutorial | — | — | 48 | Boot-throw outfit transition | [Reel](https://www.instagram.com/reel/DgUikZpSXg8/) |
| 2026-11-26 | reel/video | tutorial | — | — | 83 | AI motion-transfer football header meme | [Reel](https://www.instagram.com/reel/DgM6pOdyia_/) |
| 2026-11-25 | reel/video | tutorial | 3594369 | 64733 | 139 | Slow-motion phone-drop outfit change | [Reel](https://www.instagram.com/reel/DgKbn2FRpt4/) |
| 2026-11-24 | reel/video | other | — | — | 414 | Brand-deal creator skills | [Reel](https://www.instagram.com/reel/DgIV4yvSvbr/) |
| 2026-11-24 | reel/video | tutorial | 3706764 | 62991 | 100 | 4x-to-wide zoom-out location reveal | [Reel](https://www.instagram.com/reel/DgH1gHNytIl/) |
| 2026-11-23 | reel/video | tutorial | — | — | 873 | AI dart/arrow-through scene from selfie | [Reel](https://www.instagram.com/reel/DgFmTKkx5Gd/) |
| 2026-11-22 | reel/video | tutorial | 7080772 | 153416 | 245 | Head-locked walking montage with message bubbles | [Reel](https://www.instagram.com/reel/DgCsD2mSzdK/) |
| 2026-11-21 | reel/video | tutorial | — | — | 105 | AI motion-transfer pet into movie scene | [Reel](https://www.instagram.com/reel/Df__JvISdAe/) |
| 2026-11-20 | reel/video | tutorial | 6570332 | 111257 | 185 | Spatial-scene 3D stars wiggle photo | [Reel](https://www.instagram.com/reel/Df9hTP1SrRE/) |
| 2026-11-19 | reel/video | tutorial | — | — | 1732 | Photo-booth trend editor demo | [Reel](https://www.instagram.com/reel/Df8-9cNRAXm/) |
| 2026-11-18 | reel/video | tutorial | 2428 | 29 | 13 | Photo-booth auto editor | [Reel](https://www.instagram.com/reel/Df6FqHrxjEO/) |
| 2026-11-18 | reel/video | tutorial | 29909 | 54 | 12 | Photo-booth auto editor (variant) | [Reel](https://www.instagram.com/reel/Df6EgPoxMmB/) |
| 2026-11-18 | reel/video | tutorial | 10060 | 339 | 246 | Photo-booth auto editor (variant) | [Reel](https://www.instagram.com/reel/Df6B3HwxmKT/) |
| 2026-11-18 | reel/video | tutorial | 4717744 | 104874 | 451 | AI motion-transfer dance, characters added | [Reel](https://www.instagram.com/reel/Df440KeSFC1/) |
| 2026-11-18 | reel/video | tutorial | 111184 | 2433 | 2914 | Photo-booth auto editor (variant) | [Reel](https://www.instagram.com/reel/Df4RqZwyFJm/) |
| 2026-11-18 | reel/video | tutorial | 4088 | 115 | 44 | Photo-booth auto editor (variant) | [Reel](https://www.instagram.com/reel/Df4Q1I4ygWK/) |
| 2026-11-18 | reel/video | tutorial | — | — | 3195 | Photo-booth auto editor (variant) | [Reel](https://www.instagram.com/reel/Df4Dll9RFPL/) |
| 2026-11-17 | reel/video | tutorial | 2347254 | 84994 | 126 | Photo-booth poses, manual CapCut method | [Reel](https://www.instagram.com/reel/Df1qbcpSxzz/) |
| 2026-11-16 | reel/video | tutorial | 1292125 | 21489 | 239 | AI motion-transfer viral clip recreation | [Reel](https://www.instagram.com/reel/Df1LJOCRvNC/) |
| 2026-11-16 | reel/video | tutorial | — | — | 51 | Story-style carousel collage template | [Reel](https://www.instagram.com/reel/DfzHOjgyRA-/) |
| 2026-11-15 | carousel | showcase | — | 13077 | 79 | China travel carousel | [Reel](https://www.instagram.com/p/DfxeEW0Eicy/) |
| 2026-11-15 | reel/video | tutorial | 1543485 | 19894 | 72 | Upside-down hands location transition | [Reel](https://www.instagram.com/reel/DfwwhKayXy9/) |
| 2026-11-12 | reel/video | tutorial | 2758209 | 34434 | 133 | Reverse shoe-catch with activity stamp | [Reel](https://www.instagram.com/reel/Dfpzqlrycmd/) |
| 2026-11-12 | reel/video | tutorial | — | — | 368 | AI wrestler continuation from screenshot | [Reel](https://www.instagram.com/reel/DfoxnPVSzcJ/) |
| 2026-11-10 | reel/video | tutorial | — | — | 75 | Anime keeper pose-swipe football montage | [Reel](https://www.instagram.com/reel/Dflln-hsED3/) |
| 2026-11-10 | reel/video | tutorial | — | — | 1046 | AI chair-fall fly continuation | [Reel](https://www.instagram.com/reel/Dfj63jbM0MH/) |
| 2026-11-09 | reel/video | tutorial | 1125611 | 16655 | 77 | Freeze-step toast with drawn outlines | [Reel](https://www.instagram.com/reel/DfhHv3WRsOD/) |
| 2026-11-08 | reel/video | tutorial | 1466119 | 18079 | 113 | Pinch-zoom small text | [Reel](https://www.instagram.com/reel/DffW35rxUSa/) |
| 2026-11-08 | reel/video | tutorial | — | — | 2013 | AI popcorn-pop logo/pet promo | [Reel](https://www.instagram.com/reel/Dfef-0uxgdu/) |
| 2026-11-07 | reel/video | tutorial | — | — | 23 | Apple-shaped photo collage template | [Reel](https://www.instagram.com/reel/DfcXIiWscUM/) |
| 2026-11-07 | reel/video | tutorial | 2286267 | 20423 | 77 | Activity-stamp kick overlay | [Reel](https://www.instagram.com/reel/Dfb9yKLxh9a/) |
| 2026-11-06 | reel/video | tutorial | — | — | 201 | AI motion-transfer elevator scene | [Reel](https://www.instagram.com/reel/DfZfjspxJfq/) |
| 2026-11-05 | reel/video | tutorial | 1444078 | 35450 | 71 | Spatial-scene 3D stars wiggle (repost) | [Reel](https://www.instagram.com/reel/DfX1tiFxk9v/) |
| 2026-11-05 | reel/video | tutorial | — | — | 1020 | Through-glasses AI animal insert | [Reel](https://www.instagram.com/reel/DfXTbu1MWO-/) |
| 2026-11-04 | reel/video | tutorial | 1396188 | 52586 | 77 | Eye-aligned childhood-photo birthday edit | [Reel](https://www.instagram.com/reel/DfU8ri-x_rD/) |
| 2026-11-03 | reel/video | tutorial | 1275705 | 16632 | 163 | Drink-grab cutout pre-echo | [Reel](https://www.instagram.com/reel/DfSOxBZsgQp/) |
| 2026-11-02 | reel/video | tutorial | 1098037 | 10667 | 255 | AI motion-transfer cafe scene | [Reel](https://www.instagram.com/reel/DfPpcIJsU5A/) |
| 2026-10-31 | reel/video | tutorial | 1019889 | 19924 | 119 | AI motion-transfer trending clip insert | [Reel](https://www.instagram.com/reel/DfKZtqCMNqw/) |
| 2026-10-31 | reel/video | tutorial | — | — | 130 | Drop-scroll gallery-to-real items | [Reel](https://www.instagram.com/reel/DfKCtxQR3Jt/) |
| 2026-10-30 | reel/video | showcase | 861142 | 19987 | 224 | Windshield-ad comedy skit | [Reel](https://www.instagram.com/reel/DfHmXzosL-4/) |
| 2026-10-29 | reel/video | tutorial | 3206777 | 46878 | 34530 | AI drift-car birthday scene from references | [Reel](https://www.instagram.com/reel/DfE18gCxPdY/) |
| 2026-10-28 | reel/video | showcase | 19537375 | 119273 | 940 | Social-circle comedy clip | [Reel](https://www.instagram.com/reel/DfCCDf0RAh_/) |
| 2026-10-27 | reel/video | tutorial | 2665855 | 86089 | 405 | AI motion-transfer character swap | [Reel](https://www.instagram.com/reel/De_t7nxsMc8/) |
| 2026-10-27 | reel/video | tutorial | 1557990 | 39781 | 153 | Phone-screen playlist wall composite | [Reel](https://www.instagram.com/reel/De_dzK1R8Jh/) |
| 2026-10-26 | reel/video | showcase | 2299170 | 58680 | 510 | Trust/bow performance clip | [Reel](https://www.instagram.com/reel/De-fpXYMTBp/) |
| 2026-10-26 | reel/video | tutorial | 881256 | 11479 | 70 | Pinch-zoom small text (repost) | [Reel](https://www.instagram.com/reel/De9CGxAsg9l/) |
| 2026-10-25 | reel/video | tutorial | 8895456 | 230276 | 257 | CapCut camera-tracking workout | [Reel](https://www.instagram.com/reel/De6rxk_MpIQ/) |
| 2026-10-24 | reel/video | tutorial | 3377666 | 108709 | 710 | AI motion-transfer model-car to real car | [Reel](https://www.instagram.com/reel/De3u1Tfxp_X/) |
| 2026-10-23 | reel/video | tutorial | 2107005 | 69726 | 154 | Alternating-scene flicker edit | [Reel](https://www.instagram.com/reel/De1Nr0ZRc6m/) |
| 2026-10-22 | reel/video | tutorial | 1148096 | 23652 | 117 | AI motion-transfer dunk scene | [Reel](https://www.instagram.com/reel/DezSQWqMtuY/) |
| 2026-10-22 | reel/video | tutorial | — | — | 62 | T-shirt-cover outfit-through transition | [Reel](https://www.instagram.com/reel/DeyrAIvsY1a/) |
| 2026-10-21 | reel/video | tutorial | — | — | 2297 | AI giant pet in city from photo | [Reel](https://www.instagram.com/reel/Dew2yfgMEa3/) |
| 2026-10-21 | reel/video | tutorial | — | — | 37 | Story-style carousel template (repost) | [Reel](https://www.instagram.com/reel/DewPjk0sFpy/) |
| 2026-10-20 | reel/video | showcase | 698985 | 12645 | 287 | Subway 'what if' short story | [Reel](https://www.instagram.com/reel/DeuDxPQRQ3w/) |
| 2026-10-19 | reel/video | tutorial | 1099138 | 29861 | 284 | AI motion-transfer celebration recreation | [Reel](https://www.instagram.com/reel/DerkGUXs3A-/) |
| 2026-10-18 | reel/video | showcase | 2555683 | 83177 | 814 | Future-of-traffic comedy clip | [Reel](https://www.instagram.com/reel/Dep28ues8ST/) |
| 2026-10-18 | reel/video | tutorial | — | — | 65 | Drink photo swipe-up match cut | [Reel](https://www.instagram.com/reel/DeoeV3qRfBX/) |
| 2026-10-17 | reel/video | tutorial | 4382200 | 81301 | 128 | Freeze-frame video carousel template | [Reel](https://www.instagram.com/reel/DelqLF1RqBK/) |
| 2026-10-16 | reel/video | tutorial | 1779734 | 44763 | 370 | AI motion-transfer character add to clip | [Reel](https://www.instagram.com/reel/Deji7PFsKTe/) |
| 2026-10-15 | reel/video | tutorial | 1690042 | 54749 | 429 | AI motion-transfer car/card trend | [Reel](https://www.instagram.com/reel/DehZ-uUsPh9/) |
| 2026-10-15 | reel/video | tutorial | 2749428 | 55969 | 105 | Finger-circle city transition | [Reel](https://www.instagram.com/reel/DehBnWis4a7/) |
| 2026-10-15 | reel/video | tutorial | 671951 | 10836 | 1751 | AI agent mixed-media paper-sketch restyle | [Reel](https://www.instagram.com/reel/DegkiPHRb_d/) |
| 2026-10-14 | reel/video | other | — | — | 42 | Smart-glasses creator uses | [Reel](https://www.instagram.com/reel/Deev8KjMITH/) |
| 2026-10-13 | reel/video | tutorial | — | — | 38 | Animated goldfish sticker depth photo | [Reel](https://www.instagram.com/reel/DebYcTrMjXb/) |
| 2026-10-12 | reel/video | tutorial | 2480962 | 69455 | 10492 | AI start/end-frame raven transition | [Reel](https://www.instagram.com/reel/DeZPDadstLx/) |
| 2026-10-12 | reel/video | tutorial | 3189625 | 116967 | 142 | Multi-jump flash composite | [Reel](https://www.instagram.com/reel/DeYx-urM9eu/) |
| 2026-10-11 | reel/video | tutorial | 3363681 | 52543 | 12643 | AI agent liquid car-logo transformation | [Reel](https://www.instagram.com/reel/DeXHJ6QscMI/) |
| 2026-10-11 | reel/video | tutorial | 7146015 | 139707 | 602 | Pinch-zoom text (repost) | [Reel](https://www.instagram.com/reel/DeWahNPRUYh/) |
| 2026-10-10 | reel/video | tutorial | 4120623 | 159916 | 445 | Card-swipe car reveal transition | [Reel](https://www.instagram.com/reel/DeUnkgTMnH_/) |
| 2026-10-10 | reel/video | tutorial | — | — | 44 | Cut-out video/photo collage template | [Reel](https://www.instagram.com/reel/DeTmPjAss48/) |
| 2026-10-09 | reel/video | tutorial | — | — | 4210 | AI agent car-celebration scene | [Reel](https://www.instagram.com/reel/DeR-rpEMmWQ/) |

### @premiere_gal (100 posts)

| Date | Type | Class | Plays | Likes | Comments | Topic | Link |
|---|---|---|---:|---:|---:|---|---|
| 2026-12-09 | reel | showcase | 4302 | 70 | 13 | Mirror-performance magic trick in costume; full tutorial offered by DM, not shown | [Reel](https://www.instagram.com/reel/DgvOdXDp69V/) |
| 2026-11-12 | reel | showcase | 38817 | 612 | 34 | Adobe MAX sneak: audio event curve drives generated music-reactive video | [Reel](https://www.instagram.com/reel/Dfp9_lMps_v/) |
| 2026-11-11 | reel | showcase | 5944 | 118 | 9 | Adobe MAX sneak: geometry-aware Photoshop brush wraps paint around 3D surfaces | [Reel](https://www.instagram.com/reel/DfoIPN5RtcC/) |
| 2026-11-11 | reel | other | 18492 | 233 | 31 | NVIDIA booth: sketch-to-character local AI printed as collectible card | [Reel](https://www.instagram.com/reel/DfnSvSopwsC/) |
| 2026-11-11 | reel | tutorial | 14169 | 594 | 35 | Premiere v27 Effects panel live previews and drag-on glitch transition | [Reel](https://www.instagram.com/reel/DfnI902J4fL/) |
| 2026-11-06 | reel | other | 20286 | 156 | 29 | Adobe MAX / NVIDIA laptop event promotion | [Reel](https://www.instagram.com/reel/DfaAEIMJkza/) |
| 2026-11-05 | reel | tutorial | 6543 | 114 | 62 | Higgsfield plugin: AI reframe to landscape and time-of-day preset fix | [Reel](https://www.instagram.com/reel/DfXlMh-plwW/) |
| 2026-10-28 | reel | showcase | 2228 | 53 | 16 | Gal Toolkit Halloween transitions and animated stickers, layered for customising | [Reel](https://www.instagram.com/reel/DfC7ergpAKN/) |
| 2026-10-22 | reel | tutorial | 530592 | 81 | 13 | Generate a day-to-night timelapse from a reference frame inside Premiere | [Reel](https://www.instagram.com/reel/DezX3usJnvD/) |
| 2026-10-14 | reel | showcase | 2166 | 41 | 21 | Gal Toolkit update montage: object transitions, complex titles, social assets | [Reel](https://www.instagram.com/reel/DefEdzfpKH7/) |
| 2026-10-07 | reel | tutorial | 801470 | 1291 | 196 | Generate Sound Effect from text prompt plus recorded voice guide | [Reel](https://www.instagram.com/reel/DeM-YzAplSf/) |
| 2026-09-29 | reel | showcase | 13814 | 388 | 155 | Fictional export-button fantasy sequence made with AI visuals | [Reel](https://www.instagram.com/reel/Dd4OPuARNp1/) |
| 2026-09-28 | image | other | — | 215 | 34 | Premiere course enrolment announcement (image) | [Reel](https://www.instagram.com/p/Dd1w7LIpeiE/) |
| 2026-09-25 | reel | other | 13567 | 218 | 109 | Course advertisement with water-splash hook | [Reel](https://www.instagram.com/reel/Ddtzgqtpmyk/) |
| 2026-09-23 | reel | other | 4055 | 18 | 6 | Course advertisement with staged-fall hook | [Reel](https://www.instagram.com/reel/DdopG1SpgA4/) |
| 2026-09-21 | reel | other | 6150 | 60 | 34 | Course advertisement with food-throw hook | [Reel](https://www.instagram.com/reel/DdjnTFgJ3cH/) |
| 2026-09-18 | reel | other | 2554 | 40 | 16 | Free workshop advertisement with BMX-crash metaphor | [Reel](https://www.instagram.com/reel/DdbvWK0JKQa/) |
| 2026-09-16 | reel | other | 4667 | 75 | 63 | Free workshop advertisement with suitcase-fall gag | [Reel](https://www.instagram.com/reel/DdWiUTgpnKg/) |
| 2026-09-14 | reel | other | 5041 | 77 | 69 | Free workshop advertisement with horse-fall hook | [Reel](https://www.instagram.com/reel/DdRZJqMpQK_/) |
| 2026-09-08 | reel | other | 4173 | 127 | 19 | Discussion debunking the five-second hook / retention-editing myth | [Reel](https://www.instagram.com/reel/DdCBRMhJGMG/) |
| 2026-08-27 | reel | other | 2292 | 47 | 7 | Course survey asking editors' biggest Premiere struggle | [Reel](https://www.instagram.com/reel/DcjzChjh0wj/) |
| 2026-08-25 | reel | tutorial | 5643 | 172 | 19 | Transcript censored-words list with bleep/mute/custom audio replacement | [Reel](https://www.instagram.com/reel/DcebMN7B-4d/) |
| 2026-08-14 | reel | tutorial | 3908 | 81 | 24 | AI title animations via start/end frames and materialised text | [Reel](https://www.instagram.com/reel/DcCAoOUJ9hG/) |
| 2026-08-13 | reel | other | 7300 | 213 | 411 | Gal Toolkit free-plan announcement | [Reel](https://www.instagram.com/reel/Db_ZTSgpxX4/) |
| 2026-08-11 | reel | tutorial | 21805 | 262 | 193 | AutoEdit/Claude plugin rough cut, silence cutter and paste-image tools | [Reel](https://www.instagram.com/reel/Db6cYhkS1o1/) |
| 2026-08-07 | carousel | other | — | 259 | 33 | Personal carousel, no editing instruction | [Reel](https://www.instagram.com/p/Dbw3u8LFE2f/) |
| 2026-08-06 | reel | tutorial | 66553 | 198 | 31 | Premiere Color Mode: colour-shift controls, object mask, style presets | [Reel](https://www.instagram.com/reel/DbtP-dJJwbN/) |
| 2026-08-04 | reel | tutorial | 7331 | 203 | 171 | Project Sorter script auto-files a messy Project panel by asset type | [Reel](https://www.instagram.com/reel/DbotW05JbAa/) |
| 2026-07-30 | reel | tutorial | 286009 | 569 | 669 | Krotos video-to-sound: auto ambience plus riser/impact transitions | [Reel](https://www.instagram.com/reel/Dbbv3iXBgyG/) |
| 2026-07-28 | reel | tutorial | 2128975 | 1096 | 192 | Object-mask tracked exposure fix inside Color Mode, feathering, before/after key | [Reel](https://www.instagram.com/reel/DbWWkuqhR22/) |
| 2026-07-15 | reel | tutorial | 7288 | 278 | 43 | Music Remix tool retimes a track to exact duration with natural ending | [Reel](https://www.instagram.com/reel/Da04PWahTPZ/) |
| 2026-07-09 | reel | tutorial | 7522 | 254 | 49 | Artlist one-click AI Apps: glam title, super zoom, car-crash effect | [Reel](https://www.instagram.com/reel/Dak_nTXpGNR/) |
| 2026-07-06 | reel | tutorial | 2848 | 71 | 12 | Search and import free stock inside Gal Toolkit at chosen resolution | [Reel](https://www.instagram.com/reel/DadoaHePQ9V/) |
| 2026-06-30 | reel | tutorial | 14065 | 180 | 64 | Copy Pasta: paste a copied web image straight onto the timeline | [Reel](https://www.instagram.com/reel/DaN48YBJpqZ/) |
| 2026-06-17 | reel | showcase | 2428 | 65 | 20 | Yoga pose match cuts across AI-generated locations | [Reel](https://www.instagram.com/reel/DZszBmpSLYr/) |
| 2026-05-29 | reel | tutorial | 3833 | 107 | 23 | AI avatar pickup lines and multilingual delivery from still plus voice clone | [Reel](https://www.instagram.com/reel/DY7iB5ep38c/) |
| 2026-05-18 | reel | showcase | 4663 | 134 | 62 | Gal Toolkit MAX launch: searchable effects, stock and scripts | [Reel](https://www.instagram.com/reel/DYfjGFGh-1O/) |
| 2026-05-05 | reel | tutorial | 6308 | 236 | 245 | Color Mode overview: clip/group/sequence-level adjustments, presets and LUTs | [Reel](https://www.instagram.com/reel/DX9rgWkJHQr/) |
| 2026-04-22 | reel | other | 1245 | 97 | 9 | Personal creator-life dance clip | [Reel](https://www.instagram.com/reel/DXcllqmEv3l/) |
| 2026-04-21 | reel | showcase | 2042 | 60 | 18 | Artlist Studio AI scene generation with characters and dialogue | [Reel](https://www.instagram.com/reel/DXaD3eHEi-q/) |
| 2026-04-02 | reel | other | 3533 | 452 | 21 | AI music / stick-horse promotional clip; no transcript or on-screen text returned | [Reel](https://www.instagram.com/reel/DWou8GHieHd/) |
| 2026-03-27 | reel | other | 2613 | 63 | 6 | Nostalgic childhood photo montage | [Reel](https://www.instagram.com/reel/DWaZZZMCXlj/) |
| 2026-03-19 | reel | tutorial | 4696 | 135 | 17 | Edit an archival childhood photo, then animate it into missing B-roll | [Reel](https://www.instagram.com/reel/DWEvcg_ifkc/) |
| 2026-03-13 | reel | other | 2941 | 67 | 17 | Premiere course enrolment announcement | [Reel](https://www.instagram.com/reel/DV1JXWgieqG/) |
| 2026-02-22 | reel | showcase | 2151 | 49 | 14 | Stick-horse mockumentary character piece | [Reel](https://www.instagram.com/reel/DVEaLHUCRj3/) |
| 2026-02-20 | reel | tutorial | 3245 | 45 | 25 | Eddie AI prompt-based rough cut with automatic B-roll placement, then Premiere polish | [Reel](https://www.instagram.com/reel/DU_TOLFAVnU/) |
| 2026-02-13 | reel | other | 2483 | 50 | 14 | Editing-competition promotion | [Reel](https://www.instagram.com/reel/DUtaQ0EksOU/) |
| 2026-02-10 | reel | other | 3039 | 96 | 72 | Course early-adopter announcement | [Reel](https://www.instagram.com/reel/DUl4Y7_kxsM/) |
| 2026-02-09 | reel | other | 3864 | 57 | 3 | Super Bowl ad editing competition promotion; no transcript returned | [Reel](https://www.instagram.com/reel/DUjPDNYkspb/) |
| 2026-01-26 | reel | tutorial | 12891 | 152 | 54 | Add a giant creature to a city photo, then animate it as first frame | [Reel](https://www.instagram.com/reel/DT-3fJ5CYH7/) |
| 2026-01-15 | carousel | other | — | 102 | 9 | Studio-setup then-vs-now carousel | [Reel](https://www.instagram.com/p/DTjLZTzkp7q/) |
| 2026-01-01 | reel | other | 5245 | 145 | 37 | New Year song recap; no transcript returned | [Reel](https://www.instagram.com/reel/DS-gMTiD5XA/) |
| 2025-12-19 | reel | showcase | 17174 | 120 | 30 | Wireless podcast microphone demonstration for voiceover and singing | [Reel](https://www.instagram.com/reel/DSdfUFNki_f/) |
| 2025-12-17 | reel | showcase | 5227 | 118 | 52 | Laptop benchmark for Premiere AI features and playback/render speed | [Reel](https://www.instagram.com/reel/DSYCesjkjqd/) |
| 2025-12-15 | reel | tutorial | 6738 | 240 | 39 | AI first/last-frame bridge transition, time remapping and directional blur | [Reel](https://www.instagram.com/reel/DSTM2s3Ek_u/) |
| 2025-12-11 | reel | other | 11745 | 475 | 94 | Client-approval meme; tips video offered by DM | [Reel](https://www.instagram.com/reel/DSJA-X8EkAC/) |
| 2025-12-08 | reel | other | 5044 | 189 | 35 | Human-versus-AI editing livestream recap | [Reel](https://www.instagram.com/reel/DSBCEjNE-TR/) |
| 2025-12-01 | reel | other | 3136 | 97 | 28 | Human-versus-AI live event promotion | [Reel](https://www.instagram.com/reel/DRvE-_VEo_3/) |
| 2025-11-29 | carousel | other | — | 184 | 26 | Community gratitude carousel | [Reel](https://www.instagram.com/p/DRpoJcIgVMj/) |
| 2025-11-26 | reel | showcase | 3505 | 65 | 22 | Firefly image edits turning clothing into tennis-ball textures | [Reel](https://www.instagram.com/reel/DRhonGBCdeq/) |
| 2025-11-24 | reel | tutorial | 3002 | 100 | 19 | Character-consistent image-to-image relocation, upscale and animate with sound | [Reel](https://www.instagram.com/reel/DRckuM_DwXQ/) |
| 2025-11-21 | reel | tutorial | 2684 | 71 | 4 | Photoshop generative-fill clothing change; whole-image selection strategy | [Reel](https://www.instagram.com/reel/DRV638mEbl1/) |
| 2025-11-13 | reel | tutorial | 4556 | 190 | 54 | Rapid tips: rounded crop, Alpha background removal, text animator, music/voice tools | [Reel](https://www.instagram.com/reel/DRASh21ift9/) |
| 2025-11-11 | reel | tutorial | 23210 | 1098 | 129 | Generative-fill camera-angle variants of a finished thumbnail for A/B testing | [Reel](https://www.instagram.com/reel/DQ76eU6gdhG/) |
| 2025-11-04 | reel | tutorial | 15138 | 415 | 75 | Harmonize lighting, then generative-fill composite a person into a scene | [Reel](https://www.instagram.com/reel/DQpuVuCEnNw/) |
| 2025-10-30 | reel | tutorial | 3002 | 111 | 33 | LucidLink remote-team filespace workflow with Adobe apps | [Reel](https://www.instagram.com/reel/DQc3bK0kqtM/) |
| 2025-10-30 | reel | other | 20721 | 376 | 46 | Adobe MAX social singing clip | [Reel](https://www.instagram.com/reel/DQcNQyQiaox/) |
| 2025-10-29 | reel | other | 6071 | 115 | 18 | Crowd-edited music video at a conference booth | [Reel](https://www.instagram.com/reel/DQaF2i2CWmz/) |
| 2025-10-29 | reel | other | 5780 | 135 | 40 | LucidLink/Frame.io integration promotion | [Reel](https://www.instagram.com/reel/DQZbmJViZzk/) |
| 2025-10-28 | reel | showcase | 7874 | 206 | 67 | Hardware for intensive 4K 10-bit codecs and timeline lag | [Reel](https://www.instagram.com/reel/DQX0Oz4iWuC/) |
| 2025-10-21 | reel | tutorial | 7336 | 125 | 47 | Spooky title stack: Wiggle, Grow scale and Echo Glow in Premiere | [Reel](https://www.instagram.com/reel/DQFSmHAkg6a/) |
| 2025-10-16 | reel | tutorial | 3734 | 70 | 11 | Remote editing team setup using LucidLink cloud storage | [Reel](https://www.instagram.com/reel/DP4KJSBEViZ/) |
| 2025-10-14 | reel | showcase | 2819 | 57 | 21 | OpusClip automated short-form editor demonstration | [Reel](https://www.instagram.com/reel/DPzfiaTkks5/) |
| 2025-10-06 | reel | tutorial | 7742 | 253 | 70 | Premiere mobile workflow: split, zoom, transitions, Enhance Speech, captions, desktop hand | [Reel](https://www.instagram.com/reel/DPed9wXifX-/) |
| 2025-09-25 | reel | other | 3666 | 84 | 55 | Shortcut keyboard-cover launch and giveaway | [Reel](https://www.instagram.com/reel/DPCMiImgXMV/) |
| 2025-09-22 | reel | showcase | 5726 | 116 | 130 | Scene rebuilt with sound effects only, no music | [Reel](https://www.instagram.com/reel/DO6cxEYCYO9/) |
| 2025-09-12 | reel | showcase | 70040 | 1300 | 705 | Film Impact effects/transitions now native in Premiere, incl. Camera Wiggle and Surprise M | [Reel](https://www.instagram.com/reel/DOglh96CRL6/) |
| 2025-09-04 | reel | tutorial | 9916 | 308 | 32 | Giant-at-carnival composite: expand stock, animate, Ultra Key, grade/grain, SFX | [Reel](https://www.instagram.com/reel/DOMLFdVAeRq/) |
| 2025-08-29 | reel | tutorial | 4485 | 109 | 67 | Consistent character images across locations with Nano Banana model | [Reel](https://www.instagram.com/reel/DN8h4qEEYYT/) |
| 2025-08-19 | reel | tutorial | 37274 | 1887 | 1345 | After Effects 3D camera script: target layers, autofocus and shake presets | [Reel](https://www.instagram.com/reel/DNjWsMcN8mq/) |
| 2025-08-12 | reel | other | 8076 | 184 | 157 | Skit teasing a video-team process breakdown | [Reel](https://www.instagram.com/reel/DNQgI2AMy5W/) |
| 2025-08-01 | reel | tutorial | 3146 | 110 | 17 | Distant PA-speaker voice with GuitarSuite, lowpass filter and Studio Reverb | [Reel](https://www.instagram.com/reel/DM0QeTXtTAA/) |
| 2025-07-24 | reel | tutorial | 3542 | 106 | 5 | Monster voice chain: pitch shift, distortion, limiter and flanger | [Reel](https://www.instagram.com/reel/DMgHvyItk1j/) |
| 2025-07-16 | reel | showcase | 6187 | 190 | 174 | AI baby-and-dog podcast skit | [Reel](https://www.instagram.com/reel/DMLxcwWNiVd/) |
| 2025-07-14 | reel | tutorial | 23044 | 1107 | 60 | Zoning-out effect: keyframed lowpass cutoff and reverb wet/dry | [Reel](https://www.instagram.com/reel/DMGaxe3N42j/) |
| 2025-07-10 | reel | tutorial | 15242 | 483 | 49 | Voice-to-voice conversion and text-to-speech voice design controls | [Reel](https://www.instagram.com/reel/DL8PZDWNDuC/) |
| 2025-07-08 | reel | other | 4726 | 134 | 48 | Shortcut keyboard-cover waitlist | [Reel](https://www.instagram.com/reel/DL2XK29Nf25/) |
| 2025-06-27 | reel | tutorial | 7610 | 191 | 97 | Liquid-glass look: blur/mask limits in Premiere versus templates/After Effects | [Reel](https://www.instagram.com/reel/DLZ92LjuSL7/) |
| 2025-06-26 | reel | tutorial | 20663 | 889 | 516 | Voice-guided generative foley for stock footage | [Reel](https://www.instagram.com/reel/DLX9c-6Oh_q/) |
| 2025-06-24 | reel | other | 3616 | 59 | 8 | Tech-support skit teasing a troubleshooting guide | [Reel](https://www.instagram.com/reel/DLSVL7Gtk-w/) |
| 2025-06-11 | reel | other | 5002 | 81 | 81 | MOGRT customisation webinar promotion | [Reel](https://www.instagram.com/reel/DKwpl1ONGu0/) |
| 2025-05-29 | reel | tutorial | 3169 | 71 | 13 | Upload a still mockup and animate it image-to-video at 1080p | [Reel](https://www.instagram.com/reel/DKPXaNaM68S/) |
| 2025-05-27 | carousel | tutorial | — | 328 | 133 | AI thumbnail sketch ideation handed to a designer for the final | [Reel](https://www.instagram.com/p/DKKvb7itUlx/) |
| 2025-05-27 | reel | tutorial | 2831 | 47 | 41 | Retro filmstrip split screen with frame overlays, dust, nesting, grade and projector SFX | [Reel](https://www.instagram.com/reel/DKKO_EqspOw/) |
| 2025-05-23 | reel | other | 4379 | 47 | 42 | Motion-graphics tips series teaser | [Reel](https://www.instagram.com/reel/DKAB0T4McxB/) |
| 2025-05-21 | reel | tutorial | 11982 | 533 | 75 | Hide jump cuts with adjustment-layer Transform motion blur and lateral push | [Reel](https://www.instagram.com/reel/DJ6tDq8s-Go/) |
| 2025-05-12 | reel | other | 5204 | 147 | 5 | History of a famous scream sound effect | [Reel](https://www.instagram.com/reel/DJjwrj8Mzua/) |
| 2025-05-03 | reel | other | 11433 | 108 | 8 | History of a viral goat-scream sound effect | [Reel](https://www.instagram.com/reel/DJMrCiKN9zi/) |
| 2025-04-29 | reel | tutorial | 3185 | 56 | 13 | Artlist text-to-image then image-to-video cinematic B-roll | [Reel](https://www.instagram.com/reel/DJCL2-Ot_5a/) |
| 2025-04-24 | reel | tutorial | 1878674 | 358 | 31 | Firefly Generate Video from a product mockup, 1080p and three aspect ratios | [Reel](https://www.instagram.com/reel/DI1oNZUNvy7/) |

### @adamwienckowski (100 posts)

| Date | Type | Class | Plays | Likes | Comments | Topic | Link |
|---|---|---|---:|---:|---:|---|---|
| 2025-10-09 | reel | showcase | 8908 | 172 | 77 | The Con-Man who snuck into the Premier League | [Reel](https://www.instagram.com/reel/DPmBjv4jvse/) |
| 2025-09-30 | reel | showcase | 194305 | 417 | 6 | When a NASCAR Driver Slams Into the Wall on Purpose 🥴 | [Reel](https://www.instagram.com/reel/DPPZqVFDqo1/) |
| 2025-09-03 | reel | showcase | 276706 | 21802 | 42 | This is the CRAZIEST origin story I’ve ever heard 🥊 | [Reel](https://www.instagram.com/reel/DOJX8U-DvDy/) |
| 2025-09-02 | reel | showcase | 8514 | 241 | 13 | Want 2 more insane underdog stories in sports? Comment the word ‘UNDERDOG’ below and I’ll  | [Reel](https://www.instagram.com/reel/DOGpBiwjkrY/) |
| 2025-08-13 | reel | showcase | 2269 | 14 | 0 | Comment “ENHANCED” to watch my full interview with the President of the Enhanced Games! 🏊🏻 | [Reel](https://www.instagram.com/reel/DNTNqKPOp42/) |
| 2025-08-13 | reel | showcase | 2393 | 31 | 0 | Comment “ENHANCED” to watch my full interview with the President of the Enhanced Games! 🏊🏻 | [Reel](https://www.instagram.com/reel/DNTNc-TOcHy/) |
| 2025-08-13 | reel | showcase | 13672 | 233 | 53 | Comment “ENHANCED” to watch my full interview with the President of the Enhanced Games! 🏊🏻 | [Reel](https://www.instagram.com/reel/DNTNKVAOHJ2/) |
| 2025-08-09 | reel | showcase | 800941 | 59610 | 44 | The world champion who learned from YouTube 🎥 | [Reel](https://www.instagram.com/reel/DNJG1qZuG5D/) |
| 2025-08-09 | reel | showcase | 17379 | 346 | 0 | The world champion who learned from YouTube 🎥 | [Reel](https://www.instagram.com/reel/DNJGlA6OGq9/) |
| 2025-07-29 | reel | showcase | 8732 | 174 | 5 | Do you think the NBA is Rigged? | [Reel](https://www.instagram.com/reel/DMs3PwkOBF8/) |
| 2025-07-22 | reel | showcase | 816303 | 56410 | 180 | The Sweestest Revenge Story in Sports 🍭 | [Reel](https://www.instagram.com/reel/DMalUvKOODb/) |
| 2025-07-05 | reel | showcase | 8543 | 188 | 1 | The Craziest Sports Contract of All Time | [Reel](https://www.instagram.com/reel/DLuk1B9Ovc7/) |
| 2025-06-23 | reel | showcase | 7266010 | 399919 | 4732 | Comment “ENHANCED” to see my full interview with the President of the Enhanced Games on Yo | [Reel](https://www.instagram.com/reel/DLPncAmuWyO/) |
| 2025-06-17 | reel | showcase | 11947732 | 311809 | 314 | When AI Fails in Sports | [Reel](https://www.instagram.com/reel/DLAS45sul4d/) |
| 2025-06-12 | reel | showcase | 948808 | 22358 | 135 | The Biggest Scam in Sports History | [Reel](https://www.instagram.com/reel/DKzqDSmuq_S/) |
| 2025-05-27 | reel | other | 16395 | 352 | 2 | The first version is never perfect, it just gets you going ✍🏼 Take the free quiz and find  | [Reel](https://www.instagram.com/reel/DKKTBZiujtt/) |
| 2025-05-18 | reel | other | 10330 | 195 | 6 | So pumped to be working with @kajabi, I’ve been using their platform for 1.5 years and I w | [Reel](https://www.instagram.com/reel/DJzP3PvOR20/) |
| 2025-05-11 | reel | showcase | 42336 | 4163 | 13 | How Kobe Bryant Won an Oscar | [Reel](https://www.instagram.com/reel/DJhDv6Wu4ad/) |
| 2025-05-01 | reel | showcase | 2701459 | 213316 | 490 | Should Elon have just given him the Tesla? | [Reel](https://www.instagram.com/reel/DJHw4mrycCn/) |
| 2025-04-03 | reel | tutorial | 9024 | 145 | 15 | No more terrible videos thanks to @veedstudio 🤝 | [Reel](https://www.instagram.com/reel/DH_dyuNubkk/) |
| 2025-03-31 | reel | showcase | 1124689 | 92678 | 42 | How one shoe cost Nike $1B | [Reel](https://www.instagram.com/reel/DH4PB7HShUJ/) |
| 2025-03-26 | carousel | other | — | 217 | 5 | 5 things every creator should keep in mind 💭 | [Reel](https://www.instagram.com/p/DHq-kGgOjD6/) |
| 2025-03-19 | reel | tutorial | 13081 | 306 | 38 | Creating videos is hard. Not with VEED.  | [Reel](https://www.instagram.com/reel/DHYYdQFRfe1/) |
| 2025-03-09 | reel | showcase | 13633 | 453 | 19 | Why Davinci Rarely Finished His Work | [Reel](https://www.instagram.com/reel/DG_CBhqu5tz/) |
| 2025-02-04 | reel | tutorial | 9172 | 235 | 7 | The Psychology Behind Viral Videos | [Reel](https://www.instagram.com/reel/DFqR4YSP2hD/) |
| 2025-01-28 | reel | showcase | 10664 | 227 | 7 | Why DEEPSEEK has everybody freaking out 🤯 | [Reel](https://www.instagram.com/reel/DFYN5GuSrvo/) |
| 2025-01-24 | reel | other | 13042 | 474 | 16 | More info about The Dip ⬇️ | [Reel](https://www.instagram.com/reel/DFN_M7yyHRx/) |
| 2025-01-22 | carousel | tutorial | — | 4083 | 32 | HOW TO STORYBOARD for beginners! If you want to grab this template for free, the link is i | [Reel](https://www.instagram.com/p/DFIgGJmP4IC/) |
| 2025-01-16 | reel | other | 13022 | 449 | 37 | Comment “SPRINT” to apply to my 10-Day Content Coaching Sprint! 🏃🏻 | [Reel](https://www.instagram.com/reel/DE5o9NTSuG_/) |
| 2025-01-08 | reel | showcase | 15762 | 503 | 19 | Why Red Bull Spends Millions on Crazy Stunts 💸 | [Reel](https://www.instagram.com/reel/DElCLFiSUep/) |
| 2025-01-03 | reel | other | 16319 | 424 | 6 | Some office upgrades to start off the new year @topjoblab 💺 | [Reel](https://www.instagram.com/reel/DEX4Ve3Slix/) |
| 2024-12-17 | reel | showcase | 11028 | 315 | 12 | “How Tyler, The Creator Built a Cult-Like Following” up on my YouTube channel now!  | [Reel](https://www.instagram.com/reel/DDsUWM_yaBf/) |
| 2024-11-20 | reel | tutorial | 530174 | 17654 | 125 | FREE Filmmaking MasterClass by @dannmace ! You guys have to check it out 📝 | [Reel](https://www.instagram.com/reel/DCmdGDSuIR5/) |
| 2024-11-19 | carousel | tutorial | — | 2460 | 59 | Here’s the blueprint to start posting consistently before 2025 📝 | [Reel](https://www.instagram.com/p/DCj_ujuyasU/) |
| 2024-11-13 | reel | tutorial | 364324 | 23709 | 70 | Try out this Japenese storytelling structure in your next video! | [Reel](https://www.instagram.com/reel/DCUekqESCDE/) |
| 2024-11-06 | carousel | other | — | 1902 | 448 | Comment “KEYNOTE” to see the full presentation. | [Reel](https://www.instagram.com/p/DCCpe-WykPa/) |
| 2024-11-05 | reel | showcase | 13136 | 248 | 7 | Back to our regularly scheduled programming 💡🌈 | [Reel](https://www.instagram.com/reel/DB_4keoSxm7/) |
| 2024-11-04 | reel | tutorial | 23687 | 643 | 12 | Getting a Voiceover in 2000 vs 2024! @motionarray #madewithmotionarray #MAVoiceover #ad | [Reel](https://www.instagram.com/reel/DB9vk-ESmgs/) |
| 2024-11-01 | carousel | other | — | 5494 | 560 | comment ‘prompt’ to break writers block for less than the cost of your morning coffee ☕️ | [Reel](https://www.instagram.com/p/DB1REGRxoLU/) |
| 2024-10-29 | reel | tutorial | 10916 | 282 | 202 | 3 Journaling Prompts for Creators! Comment “PROMPT” for access :) | [Reel](https://www.instagram.com/reel/DBtoJc8uRy8/) |
| 2024-10-28 | reel | other | 25609 | 1179 | 402 | Comment “PROMPT” to get access! It’s only $5. Originally made this for myself, so I hope y | [Reel](https://www.instagram.com/reel/DBqz47uu-le/) |
| 2024-10-25 | reel | other | 13016 | 307 | 5 | Chat GPT predicts AI is going to take over content creation in the next decade. What do yo | [Reel](https://www.instagram.com/reel/DBjihcKOjmi/) |
| 2024-10-22 | reel | showcase | 9657 | 261 | 16 | Loft series ep 1 🤗 | [Reel](https://www.instagram.com/reel/DBbl2qkOuba/) |
| 2024-10-14 | reel | tutorial | 12389 | 373 | 20 | Try to understand why some videos flop and others don’t 🧐 | [Reel](https://www.instagram.com/reel/DBHsU1BSVLj/) |
| 2024-10-10 | reel | showcase | 17278 | 554 | 100 | We moved across the country 🤯 | [Reel](https://www.instagram.com/reel/DA9cMKOSq3y/) |
| 2024-10-08 | reel | showcase | 29255 | 1296 | 22 | Is Ryan Trahan a Genius? 🤯 | [Reel](https://www.instagram.com/reel/DA4PyVfyUa4/) |
| 2024-10-03 | reel | tutorial | 24409 | 1118 | 24 | Scriptwriting tips that creators should know about ✏️ | [Reel](https://www.instagram.com/reel/DAqhvoDATlq/) |
| 2024-10-01 | reel | tutorial | 216006 | 10566 | 57 | How to do this MUFFLED AUDIO EFFECT in both Davinci ❤️ and Premiere Pro 💔 | [Reel](https://www.instagram.com/reel/DAmGGDAydcs/) |
| 2024-09-25 | reel | tutorial | 32705 | 1358 | 24 | Storytelling on short-form is HARD. Here’s 3 creators who I think have mastered storytelli | [Reel](https://www.instagram.com/reel/DAWV8oNyCAC/) |
| 2024-09-18 | reel | tutorial | 12679 | 334 | 3 | 5 Techniques to come up with quality ideas! | [Reel](https://www.instagram.com/reel/DAEyMbHSC_x/) |
| 2024-09-17 | reel | showcase | 13854 | 323 | 5 | The most immersive experience I’ve had by a mile | [Reel](https://www.instagram.com/reel/DAB4bHcyDAV/) |
| 2024-09-12 | reel | other | 17302 | 533 | 27 | What I learned from VidSummit 2024! | [Reel](https://www.instagram.com/reel/C_0wgfjvsPo/) |
| 2024-08-30 | reel | tutorial | 72956 | 5600 | 61 | The 100 year old experiment that changed how we edit | [Reel](https://www.instagram.com/reel/C_TV4gxuvmk/) |
| 2024-08-23 | reel | other | 10415 | 178 | 5 | Had a chat w/ my friend @bonusfootage | [Reel](https://www.instagram.com/reel/C_BUuYLuHFA/) |
| 2024-08-23 | reel | tutorial | 8663 | 144 | 0 | How to work with brands as a new creator: | [Reel](https://www.instagram.com/reel/C_ApBD5JlP6/) |
| 2024-08-22 | reel | tutorial | 11684 | 238 | 7 | Full convo with @adamwienckowski on the Bonus Footage Newsletter | [Reel](https://www.instagram.com/reel/C--mMaEJJy-/) |
| 2024-08-20 | reel | showcase | 13600 | 380 | 12 | Some new additions to the office 😤 | [Reel](https://www.instagram.com/reel/C-5XrPBOvvb/) |
| 2024-08-11 | reel | tutorial | 19767 | 880 | 13 | The Psychology Behind Viral Videos | [Reel](https://www.instagram.com/reel/C-h-KOpuxj1/) |
| 2024-08-07 | reel | showcase | 22713 | 809 | 12 | 3 YouTubers you need to watch if you love making videos! | [Reel](https://www.instagram.com/reel/C-YUumnSV6R/) |
| 2024-08-05 | reel | tutorial | 320176 | 17120 | 3454 | Comment the word “46” and I’ll send you a link to the whole video! 10/10 would recommend w | [Reel](https://www.instagram.com/reel/C-SnaRBudDr/) |
| 2024-08-02 | reel | tutorial | 34464 | 1251 | 7 | Save this video to use in your next edit! 📂 | [Reel](https://www.instagram.com/reel/C-LwqBdyTMG/) |
| 2024-07-29 | reel | tutorial | 242527 | 9683 | 32 | 5 Essential Skills You’ll Need as a Creator! | [Reel](https://www.instagram.com/reel/C-BaalRS-F1/) |
| 2024-07-25 | reel | tutorial | 110843 | 6160 | 76 | I didn’t want to make this to bash that creator, and I really don’t want people attacking  | [Reel](https://www.instagram.com/reel/C93FRqHywP4/) |
| 2024-07-21 | reel | tutorial | 28519 | 769 | 19 | This is how I download trending songs to use in my edits! Not sure if it’s the best way, b | [Reel](https://www.instagram.com/reel/C9sB6cPuht8/) |
| 2024-07-19 | reel | tutorial | 644820 | 40875 | 131 | Try out this Japenese storytelling structure in your next video! | [Reel](https://www.instagram.com/reel/C9m90V9uCYC/) |
| 2024-07-12 | reel | tutorial | 62700 | 2355 | 229 | Made to get your first video out ASAP! | [Reel](https://www.instagram.com/reel/C9U0QMxOkAY/) |
| 2024-07-10 | carousel | tutorial | — | 5380 | 183 | Try this out if you’re struggling to make high quality content! | [Reel](https://www.instagram.com/p/C9QYkSgykdY/) |
| 2024-07-06 | reel | other | 26913 | 684 | 36 | Want to work with me 1-on-1 for 90 days to learn how to elevate your social media game wit | [Reel](https://www.instagram.com/reel/C9F6UOKO9j6/) |
| 2024-07-03 | carousel | tutorial | — | 2494 | 36 | HOW TO STORYBOARD for beginners! | [Reel](https://www.instagram.com/p/C8-czI2SjdK/) |
| 2024-07-02 | reel | tutorial | 128923 | 6853 | 84 | Want to work with me 1-on-1 for 90 days to learn how to elevate your social media game wit | [Reel](https://www.instagram.com/reel/C873xdzSMQg/) |
| 2024-06-26 | reel | tutorial | 15810 | 557 | 37 | How I gained 50,000 followers in 10 months Pt. 2/2 | [Reel](https://www.instagram.com/reel/C8sbOD1PBiJ/) |
| 2024-06-25 | reel | tutorial | 21920 | 739 | 44 | How I gained 50,000 followers in 10 months Pt. 1 | [Reel](https://www.instagram.com/reel/C8pY94luWxn/) |
| 2024-06-15 | reel | showcase | 117660 | 6185 | 51 | Ryan Trahan is a GENIUS? 🤯 | [Reel](https://www.instagram.com/reel/C8PRom3On8w/) |
| 2024-06-12 | reel | tutorial | 31285 | 1165 | 14 | How to Instantly Remove Background Noise in Premiere, Davinci, & CapCut PC | [Reel](https://www.instagram.com/reel/C8II5uju9jr/) |
| 2024-06-10 | reel | other | 13436 | 379 | 25 | What does “good content” mean to you? | [Reel](https://www.instagram.com/reel/C8CmTBbOWz2/) |
| 2024-06-07 | reel | tutorial | 15296 | 508 | 21 | Simple cheat code to getting more views on your next video - BENS | [Reel](https://www.instagram.com/reel/C77EyGeud8k/) |
| 2024-05-28 | reel | tutorial | 1947293 | 85416 | 240 | FREE Filmmaking MasterClass by @dannmace ! You guys have to check this one out 📝 | [Reel](https://www.instagram.com/reel/C7hllRsOwMr/) |
| 2024-05-26 | reel | showcase | 18604 | 409 | 25 | Building my Dream Office: Ep 4 | [Reel](https://www.instagram.com/reel/C7ciDHGu6un/) |
| 2024-05-23 | reel | tutorial | 64084 | 2346 | 33 | Resources to make your videos more unique! | [Reel](https://www.instagram.com/reel/C7UNDthuiUB/) |
| 2024-05-22 | reel | showcase | 15983 | 404 | 5 | Would you use a light like this?? | [Reel](https://www.instagram.com/reel/C7RZ6Aau1vk/) |
| 2024-05-20 | reel | tutorial | 27549 | 913 | 14 | 3 Viral Videos, 3 Text Effects Part 3/3 | [Reel](https://www.instagram.com/reel/C7MvsbTutJt/) |
| 2024-05-18 | reel | tutorial | 24566 | 909 | 12 | 3 Viral Videos, 3 Text Effects - Part 2/3 | [Reel](https://www.instagram.com/reel/C7HFlJRLMMq/) |
| 2024-05-13 | reel | tutorial | 149036 | 7549 | 43 | 3 Viral Videos, 3 Text Effects - Part 1/3 | [Reel](https://www.instagram.com/reel/C67ONbYrYCk/) |
| 2024-05-10 | reel | tutorial | 19407 | 804 | 26 | Easy Cheatcode for Video Editing | [Reel](https://www.instagram.com/reel/C6zG8g6OBGn/) |
| 2024-05-07 | reel | other | 45191 | 1959 | 261 | 24 hrs left. Comment “CREATE” to get the Creative Cache at $25 before it goes up to $47 fo | [Reel](https://www.instagram.com/reel/C6rnJLQuVJW/) |
| 2024-05-06 | reel | tutorial | 82728 | 3590 | 45 | 3 unique ways to use your phone as a creator! | [Reel](https://www.instagram.com/reel/C6pdNYSLY0z/) |
| 2024-05-05 | reel | tutorial | 82979 | 4077 | 2337 | How I make a video in 8 steps! | [Reel](https://www.instagram.com/reel/C6mEbbYxk9z/) |
| 2024-05-02 | reel | tutorial | 30071 | 1441 | 383 | Comment the word “CREATE” to get the Template! | [Reel](https://www.instagram.com/reel/C6ewxmvu3DP/) |
| 2024-05-01 | reel | showcase | 311943 | 17949 | 32 | 3 YouTubers you need to watch if you love making videos! | [Reel](https://www.instagram.com/reel/C6b-hX7OfSt/) |
| 2024-04-26 | reel | other | 84429 | 3274 | 3595 | Comment the word “CREATE” to get the Creative Cache 📘 | [Reel](https://www.instagram.com/reel/C6Pd7qkrdS_/) |
| 2024-04-24 | reel | showcase | 11717 | 307 | 25 | If you want to see how I made this, I included a BTS video as a bonus for my newest produc | [Reel](https://www.instagram.com/reel/C6JnF2vLBL0/) |
| 2024-04-02 | reel | tutorial | 34373 | 1345 | 21 | A simple technique to get more people to watch your videos! #ad | [Reel](https://www.instagram.com/reel/C5RetoVS8EW/) |
| 2024-03-30 | reel | tutorial | 281011 | 9076 | 70 | How to download tv and movie clips by keyword! | [Reel](https://www.instagram.com/reel/C5KO0r4L3Y-/) |
| 2024-03-21 | reel | tutorial | 178574 | 7788 | 96 | How to Automatically Remove Silent Parts of Your Video! | [Reel](https://www.instagram.com/reel/C4yInejL4jD/) |
| 2024-03-08 | reel | tutorial | 19553 | 608 | 24 | A step-by-step guide on how to ruin your videos 🧐 | [Reel](https://www.instagram.com/reel/C4RIb62uoVq/) |
| 2024-03-05 | reel | tutorial | 69346 | 2129 | 36 | How to use AI to speed up ur editing workflow!  | [Reel](https://www.instagram.com/reel/C4J3OHfpaLE/) |
| 2024-02-16 | reel | other | 51957 | 2633 | 188 | Last Chance to Apply! Dm me the word “CLUB” for an application | [Reel](https://www.instagram.com/reel/C3bLjppLpxU/) |
| 2024-02-15 | reel | other | 19205 | 312 | 31 | Making quality content isn’t easy… | [Reel](https://www.instagram.com/reel/C3YL2Czr4Nb/) |
| 2024-02-13 | reel | tutorial | 97268 | 3590 | 39 | How to do The Yo-Yo Zoom! 🪀 | [Reel](https://www.instagram.com/reel/C3Tbaz_rC58/) |
| 2024-02-08 | reel | tutorial | 61954 | 3027 | 59 | How to Color Grade for BEGINNERS in Davinci Resolve! | [Reel](https://www.instagram.com/reel/C3GqumjrPWR/) |

### @sanjay_editx7 (100 posts)

| Date | Type | Class | Plays | Likes | Comments | Topic | Link |
|---|---|---|---:|---:|---:|---|---|
| 2026-12-21 | reel | tutorial | 4949 | 63 | 2 | Infinity Echo Effects | [Reel](https://www.instagram.com/reel/DhNq0uZxEQS/) |
| 2026-12-19 | reel | tutorial | 4027 | 23 | 0 | Flash Cutout Transition | [Reel](https://www.instagram.com/reel/DhIqEtCRlan/) |
| 2026-12-18 | reel | tutorial | 5156 | 82 | 0 | Vertical Flicker Effects | [Reel](https://www.instagram.com/reel/DhGAYsVRn74/) |
| 2026-12-17 | reel | tutorial | 6795 | 92 | 0 | Neon Wheel Transition | [Reel](https://www.instagram.com/reel/DhDdIakRpA6/) |
| 2026-12-16 | reel | tutorial | 13129 | 348 | 0 | Logo shining Effects | [Reel](https://www.instagram.com/reel/DhA6rGxxA_I/) |
| 2026-12-14 | reel | tutorial | 7402 | 142 | 0 | Cutout Clone Transition | [Reel](https://www.instagram.com/reel/Dg7yD75RUi-/) |
| 2026-12-13 | reel | tutorial | 6935 | 70 | 0 | Sutter Frames Effects | [Reel](https://www.instagram.com/reel/Dg5NKByRrHj/) |
| 2026-12-11 | reel | tutorial | 5249 | 44 | 1 | Inverted Background Effects | [Reel](https://www.instagram.com/reel/Dg0A3olxgfQ/) |
| 2026-12-10 | reel | tutorial | 6178 | 91 | 0 | Slides Frames Transition | [Reel](https://www.instagram.com/reel/DgxZW66RhMS/) |
| 2026-12-09 | reel | tutorial | 13303 | 228 | 1 | Smoth Zoom Out Transition | [Reel](https://www.instagram.com/reel/Dgu0aulRy2-/) |
| 2026-12-08 | reel | tutorial | 7891 | 40 | 0 | Swing Spin Transition | [Reel](https://www.instagram.com/reel/DgsRmVQRj0X/) |
| 2026-12-07 | reel | tutorial | 8953 | 116 | 0 | Sketch Shake Transition | [Reel](https://www.instagram.com/reel/DgptmZuR5q1/) |
| 2026-12-06 | reel | tutorial | 6145 | 35 | 0 | Puzzle Transition | [Reel](https://www.instagram.com/reel/DgnLOKTRoze/) |
| 2026-12-04 | reel | tutorial | 6646 | 33 | 0 | Vibration Shake Transition | [Reel](https://www.instagram.com/reel/Dgh9ikcyMMN/) |
| 2026-12-03 | reel | tutorial | 7156 | 115 | 0 | Cutout Transition | [Reel](https://www.instagram.com/reel/Dgfb57OxVqZ/) |
| 2026-12-02 | reel | tutorial | 5156 | 27 | 0 | Diamond Blur Transition | [Reel](https://www.instagram.com/reel/Dgc0sKmxGi5/) |
| 2026-12-01 | reel | tutorial | 7197 | 91 | 0 | Vertical Flicker Effects | [Reel](https://www.instagram.com/reel/DgaTO2DxLzM/) |
| 2026-11-30 | reel | tutorial | 11949 | 171 | 0 | 3d Text | [Reel](https://www.instagram.com/reel/DgXgiGCRR5W/) |
| 2026-11-29 | reel | tutorial | 5201 | 43 | 0 | Flip Cutout Transition | [Reel](https://www.instagram.com/reel/DgVJrhLR7if/) |
| 2026-11-28 | reel | tutorial | 5838 | 50 | 0 | Flip Transition | [Reel](https://www.instagram.com/reel/DgShAJjxobc/) |
| 2026-11-26 | reel | tutorial | 10457 | 262 | 4 | Cinematic Colour Grade | [Reel](https://www.instagram.com/reel/DgNcww5RCgg/) |
| 2026-11-25 | reel | tutorial | 6869 | 66 | 0 | Blurry Shake Transition | [Reel](https://www.instagram.com/reel/DgKwcVSII_g/) |
| 2026-11-24 | reel | tutorial | 9261 | 139 | 3 | Smoth Zoom In Transition | [Reel](https://www.instagram.com/reel/DgIQFxUx2Dv/) |
| 2026-11-23 | reel | tutorial | 8667 | 133 | 0 | Comic Shake Transition | [Reel](https://www.instagram.com/reel/DgFx1h0RGEK/) |
| 2026-11-22 | reel | tutorial | 7611 | 33 | 0 | Puzzle Transition | [Reel](https://www.instagram.com/reel/DgDMI7Xxg_4/) |
| 2026-11-21 | reel | tutorial | 10477 | 149 | 1 | Boomrang Effects | [Reel](https://www.instagram.com/reel/DgAWhSIBpII/) |
| 2026-11-19 | reel | tutorial | 194376 | 4369 | 7 | Vertical Shake Transition | [Reel](https://www.instagram.com/reel/Df7c8c5h67_/) |
| 2026-11-17 | reel | tutorial | 9320 | 135 | 1 | Wide Distortion Effects | [Reel](https://www.instagram.com/reel/Df2P1eqBaPw/) |
| 2026-11-16 | reel | tutorial | 8009 | 120 | 0 | Smoth Speed Ramp | [Reel](https://www.instagram.com/reel/Dfzq0TgRSkm/) |
| 2026-11-15 | reel | tutorial | 7034 | 49 | 0 | Flash Glitch Transition | [Reel](https://www.instagram.com/reel/Dfw_mziRYWW/) |
| 2026-11-14 | reel | tutorial | 14814 | 189 | 1 | Velocity Shake Transition | [Reel](https://www.instagram.com/reel/DfuiYB2IEGO/) |
| 2026-11-13 | reel | tutorial | 6991 | 44 | 1 | Body Lining Effects | [Reel](https://www.instagram.com/reel/Dfr_GwcR8Mx/) |
| 2026-11-12 | reel | tutorial | 29625 | 580 | 0 | Smoth Zoom In Transition | [Reel](https://www.instagram.com/reel/DfpPVs4ou_N/) |
| 2026-11-11 | reel | tutorial | 6927 | 57 | 0 | Fire Particles Effects | [Reel](https://www.instagram.com/reel/DfmxokwhFPm/) |
| 2026-11-10 | reel | tutorial | 15339 | 285 | 0 | Smoth Shake Transition | [Reel](https://www.instagram.com/reel/DfkKCqCh2RS/) |
| 2026-11-09 | reel | tutorial | 1005529 | 24067 | 23 | Zoom Cutout Transition | [Reel](https://www.instagram.com/reel/DfhibpaxZKS/) |
| 2026-11-08 | reel | tutorial | 6618 | 28 | 0 | Film Wave Effects | [Reel](https://www.instagram.com/reel/DffCA35RRSP/) |
| 2026-11-07 | reel | tutorial | 8474 | 40 | 1 | Bounce Shake Transition | [Reel](https://www.instagram.com/reel/DfckTbSR04x/) |
| 2026-11-05 | reel | tutorial | 29273 | 874 | 2 | Snow Partical Effects | [Reel](https://www.instagram.com/reel/DfXZUHjBXHe/) |
| 2026-11-04 | reel | tutorial | 7707 | 119 | 1 | Sunlight Effects | [Reel](https://www.instagram.com/reel/DfU0CQHIYqk/) |
| 2026-11-03 | reel | tutorial | 8151 | 75 | 0 | Glitch Transition | [Reel](https://www.instagram.com/reel/DfSRon-Bf-q/) |
| 2026-11-02 | reel | tutorial | 5838 | 31 | 0 | Ripple Shock Transition | [Reel](https://www.instagram.com/reel/DfPlBcthSJk/) |
| 2026-11-01 | reel | tutorial | 8476 | 134 | 0 | Wheel Zoom effects | [Reel](https://www.instagram.com/reel/DfM9TdyxI5L/) |
| 2026-10-31 | reel | tutorial | 12651 | 274 | 0 | Wheel Rotation Effects | [Reel](https://www.instagram.com/reel/DfKbbqJhNVZ/) |
| 2026-10-30 | reel | tutorial | 5787 | 45 | 0 | Bg Projection Effects | [Reel](https://www.instagram.com/reel/DfHsexDhdkS/) |
| 2026-10-28 | reel | tutorial | 9177 | 117 | 0 | Cross Blur Transition | [Reel](https://www.instagram.com/reel/DfColdihUxH/) |
| 2026-10-27 | reel | tutorial | 63624 | 1618 | 0 | Logo Glowing Effects | [Reel](https://www.instagram.com/reel/DfAEtpcB82M/) |
| 2026-10-26 | reel | tutorial | 6708 | 86 | 0 | Ripple Dissolve Effects | [Reel](https://www.instagram.com/reel/De9oPp6BLfL/) |
| 2026-10-25 | reel | tutorial | 68354 | 2055 | 5 | Zoom Shake Transition | [Reel](https://www.instagram.com/reel/De63of9h1Jx/) |
| 2026-10-24 | reel | tutorial | 8134 | 156 | 0 | Reverse Zoom Transition | [Reel](https://www.instagram.com/reel/De4UL5yhwtq/) |
| 2026-10-23 | reel | tutorial | 7510 | 74 | 0 | Cutout Flash Transition | [Reel](https://www.instagram.com/reel/De131ZuRAKf/) |
| 2026-10-22 | reel | tutorial | 7904 | 47 | 0 | Overlay zoom shake tutorial | [Reel](https://www.instagram.com/reel/DezWv6kxQJK/) |
| 2026-10-21 | reel | tutorial | 20815 | 398 | 0 | Soft Dreamy Retro | [Reel](https://www.instagram.com/reel/DewvxE2Bi8p/) |
| 2026-10-20 | reel | tutorial | 10022 | 215 | 0 | Smoth Speed ramp | [Reel](https://www.instagram.com/reel/DeuBUmIx0yt/) |
| 2026-10-19 | reel | tutorial | 10107 | 135 | 0 | Ripple Transition | [Reel](https://www.instagram.com/reel/DerlzSdh5BN/) |
| 2026-10-18 | reel | tutorial | 9080 | 170 | 0 | Masking Cutout Transition | [Reel](https://www.instagram.com/reel/Deouw2HBNva/) |
| 2026-10-16 | reel | tutorial | 8238 | 129 | 1 | Invisible Carecter effects | [Reel](https://www.instagram.com/reel/DejxxRsoQFH/) |
| 2026-10-15 | reel | tutorial | 7842 | 132 | 2 | Depth Effects | [Reel](https://www.instagram.com/reel/DehSiUVBLxV/) |
| 2026-10-14 | reel | tutorial | 4612 | 52 | 0 | Aggressive Shake | [Reel](https://www.instagram.com/reel/DeeklZGhFqR/) |
| 2026-10-13 | reel | tutorial | 5743 | 56 | 0 | Explosion Effects | [Reel](https://www.instagram.com/reel/Deb-UVLhvIp/) |
| 2026-10-12 | reel | tutorial | 5183 | 60 | 0 | Unfold Transition like ae in Capcut | [Reel](https://www.instagram.com/reel/DeZZZSahZsB/) |
| 2026-10-11 | reel | tutorial | 8277 | 145 | 2 | Negative Background Effects | [Reel](https://www.instagram.com/reel/DeW9JajBY2g/) |
| 2026-10-10 | reel | tutorial | 7947 | 130 | 0 | Inverted Cut Transition | [Reel](https://www.instagram.com/reel/DeUa8sbBcNB/) |
| 2026-10-09 | reel | tutorial | 6745 | 115 | 2 | Negative Shake Transition | [Reel](https://www.instagram.com/reel/DeRwBT8h1Ot/) |
| 2026-10-08 | reel | tutorial | 6519 | 86 | 0 | 3d Swing Bounce Effects | [Reel](https://www.instagram.com/reel/DePNBXpISVN/) |
| 2026-10-07 | reel | tutorial | 10984 | 252 | 0 | Wavy Shake Transition | [Reel](https://www.instagram.com/reel/DeMmGcchYg_/) |
| 2026-10-06 | reel | tutorial | 86532 | 2137 | 3 | Smoth Reverse Speed ramp | [Reel](https://www.instagram.com/reel/DeJ-27-BzOv/) |
| 2026-10-05 | reel | tutorial | 13007 | 294 | 2 | Tracking Move Effects | [Reel](https://www.instagram.com/reel/DeHSo1II3y1/) |
| 2026-10-04 | reel | tutorial | 191103 | 6534 | 6 | Flash Distortion Effects | [Reel](https://www.instagram.com/reel/DeE5QWjBFCj/) |
| 2026-10-03 | reel | tutorial | 7364 | 90 | 0 | Cutout Watch Transition | [Reel](https://www.instagram.com/reel/DeCQai3IvCn/) |
| 2026-10-02 | reel | tutorial | 6908 | 91 | 1 | Glitchfy Effects | [Reel](https://www.instagram.com/reel/Dd_rlrnBUhc/) |
| 2026-09-29 | reel | tutorial | 6652 | 98 | 1 | Scarlet Effects  in Capcut | [Reel](https://www.instagram.com/reel/Dd4Hbl1IgNq/) |
| 2026-09-28 | reel | tutorial | 6202 | 82 | 0 | Brush Transition | [Reel](https://www.instagram.com/reel/Dd1XAU1oGMy/) |
| 2026-09-24 | reel | tutorial | 11043 | 190 | 0 | Floating Rocks Effects | [Reel](https://www.instagram.com/reel/DdrEuIkzu7G/) |
| 2026-09-23 | reel | tutorial | 9314 | 182 | 0 | Broken Glass  in Capcut | [Reel](https://www.instagram.com/reel/Ddod8enB58G/) |
| 2026-09-22 | reel | tutorial | 13044 | 236 | 0 | Blur Transition | [Reel](https://www.instagram.com/reel/DdmHRR6BbHa/) |
| 2026-09-21 | reel | tutorial | 8982 | 146 | 1 | Zoom Shake Transition | [Reel](https://www.instagram.com/reel/DdjKwaDhDpn/) |
| 2026-09-19 | reel | tutorial | 6714 | 98 | 0 | Body Scaning Effects | [Reel](https://www.instagram.com/reel/DdeUnd4h_Zr/) |
| 2026-09-18 | reel | tutorial | 5588 | 35 | 0 | Unfold Transition | [Reel](https://www.instagram.com/reel/DdboO9zx1ya/) |
| 2026-09-17 | reel | tutorial | 52781 | 1163 | 5 | Colour Wheel Effects | [Reel](https://www.instagram.com/reel/DdZKf6MhA2V/) |
| 2026-09-15 | reel | tutorial | 14390 | 274 | 0 | Flicker Shake Transition | [Reel](https://www.instagram.com/reel/DdUAehdRXDj/) |
| 2026-09-14 | reel | tutorial | 14797 | 169 | 1 | Flash Cutout Transition | [Reel](https://www.instagram.com/reel/DdRY-pQh93x/) |
| 2026-09-13 | reel | tutorial | 12849 | 284 | 1 | Soft Shake Transition | [Reel](https://www.instagram.com/reel/DdOtj-iB41b/) |
| 2026-09-12 | reel | tutorial | 10090 | 123 | 1 | Dark Cutout Transition | [Reel](https://www.instagram.com/reel/DdMOzmIBgDa/) |
| 2026-09-10 | reel | tutorial | 10291 | 256 | 0 | White Texture Glow | [Reel](https://www.instagram.com/reel/DdHAlPKR5Fe/) |
| 2026-09-08 | reel | tutorial | 16664 | 412 | 0 | Soft Dreamy Glow | [Reel](https://www.instagram.com/reel/DdCCa5SyHIN/) |
| 2026-09-07 | reel | tutorial | 11701 | 208 | 0 | Flow Cutout Transition | [Reel](https://www.instagram.com/reel/Dc_axQdRs3L/) |
| 2026-09-06 | reel | tutorial | 15366 | 355 | 0 | Bounce Shake Transition | [Reel](https://www.instagram.com/reel/Dc8xM_Hh10D/) |
| 2026-09-04 | reel | tutorial | 9647 | 182 | 2 | Pixel Cutout Transition | [Reel](https://www.instagram.com/reel/Dc3nCiVBXaj/) |
| 2026-09-03 | reel | tutorial | 8430 | 115 | 0 | Cross Shake Transition | [Reel](https://www.instagram.com/reel/Dc1GbtshEaS/) |
| 2026-09-02 | reel | tutorial | 8351 | 134 | 0 | Seamless Transition | [Reel](https://www.instagram.com/reel/Dcybisuh09p/) |
| 2026-08-31 | reel | tutorial | 22685 | 482 | 0 | Overlay Text Animation | [Reel](https://www.instagram.com/reel/DctLzL6B_4a/) |
| 2026-08-30 | reel | tutorial | 9453 | 174 | 3 | HoloScan Effects  in Capcut | [Reel](https://www.instagram.com/reel/DcqoZ1mRDfF/) |
| 2026-08-29 | reel | tutorial | 22442 | 356 | 0 | Advance Velocity Effects | [Reel](https://www.instagram.com/reel/DcoHSzwBVEK/) |
| 2026-08-27 | reel | tutorial | — | — | 1 | Memorie Flashback  in Capcut | [Reel](https://www.instagram.com/reel/Dci2mOIBCRo/) |
| 2026-08-26 | reel | tutorial | — | — | 0 | Masking Transition | [Reel](https://www.instagram.com/reel/Dcgb8pyBsQ5/) |
| 2026-08-25 | reel | tutorial | — | — | 2 | Smoth Slide Transition | [Reel](https://www.instagram.com/reel/Dcd34DlhTGK/) |
| 2026-08-23 | reel | tutorial | — | — | 33 | Zoom in Cutout Transition | [Reel](https://www.instagram.com/reel/DcYpn9Vx33H/) |
| 2026-08-22 | reel | tutorial | — | — | 1 | Exposure Flash Transition | [Reel](https://www.instagram.com/reel/DcWAaRfhxc7/) |
| 2026-08-21 | reel | tutorial | — | — | 2 | Inverted Flash Transition | [Reel](https://www.instagram.com/reel/DcTigGfxTLa/) |

### @rajxeditx_04 (100 posts)

| Date | Type | Class | Plays | Likes | Comments | Topic | Link |
|---|---|---|---:|---:|---:|---|---|
| 2026-12-21 | REEL | tutorial | 16864 | 204 | 7 | Smooth cutout transition (shoe) | [Reel](https://www.instagram.com/reel/DhNyTn0o1N7/) |
| 2026-12-19 | REEL | tutorial | 281016 | 5675 | 908 | 3D annular rolling text around cup | [Reel](https://www.instagram.com/reel/DhIrEJSI8-p/) |
| 2026-12-17 | REEL | tutorial | 3368370 | 76483 | 6710 | Single-photo aesthetic: cutout + old footage + noise + lyric graphic | [Reel](https://www.instagram.com/reel/DhDgvEHTjbo/) |
| 2026-12-15 | REEL | tutorial | 145500 | 2810 | 576 | Beat-sync photo montage, Zoom Swing | [Reel](https://www.instagram.com/reel/Dg-UnZSo8ZW/) |
| 2026-12-13 | REEL | tutorial | 39081 | 449 | 59 | 2026/2027 template with 3:4 pre-crop | [Reel](https://www.instagram.com/reel/Dg5LieYTL8-/) |
| 2026-12-11 | REEL | tutorial | 93999 | 1046 | 146 | Dreamy Glow filter stack | [Reel](https://www.instagram.com/reel/Dg0EyY-TRBc/) |
| 2026-12-09 | REEL | tutorial | 135563 | 2633 | 566 | Triplet Slice transition + glitch SFX | [Reel](https://www.instagram.com/reel/Dgu4gtzo9nl/) |
| 2026-12-06 | REEL | tutorial | 852609 | 8044 | 7276 | Translucent flower overlay | [Reel](https://www.instagram.com/reel/DgnLVfvKo8u/) |
| 2026-12-04 | REEL | tutorial | 59674 | 345 | 25 | Player 3 pseudo-3D flat overlay | [Reel](https://www.instagram.com/reel/DgiAMyKzli9/) |
| 2026-12-02 | REEL | tutorial | 65163 | 319 | 1 | Sticker-mask text reveal | [Reel](https://www.instagram.com/reel/Dgc2H3lzd5r/) |
| 2026-11-30 | REEL | tutorial | 32386 | 328 | 117 | Google Flow identity recreation from photo | [Reel](https://www.instagram.com/reel/DgXuMMzILSo/) |
| 2026-11-27 | REEL | tutorial | 335130 | 4984 | 417 | Auto Reframe horizontal to 9:16 | [Reel](https://www.instagram.com/reel/DgP_xpSTCVD/) |
| 2026-11-24 | REEL | tutorial | 79103 | 2040 | 83 | Split-text video-inside-text intro | [Reel](https://www.instagram.com/reel/DgIKaq7ojIt/) |
| 2026-11-21 | REEL | tutorial | 41465 | 671 | 121 | Diary-frame vertical photo-strip memory film | [Reel](https://www.instagram.com/reel/DgAjnopznSB/) |
| 2026-11-19 | REEL | tutorial | 67351 | 914 | 97 | Moving face blur via cutout layer | [Reel](https://www.instagram.com/reel/Df7WuPSoAq9/) |
| 2026-11-17 | REEL | tutorial | 76866 | 1055 | 133 | Static car wheel rolling fake | [Reel](https://www.instagram.com/reel/Df2PbSnzCrV/) |
| 2026-11-15 | REEL | tutorial | 167595 | 1769 | 298 | Horizontal fade replace-slot photo montage | [Reel](https://www.instagram.com/reel/DfxHjZks7fK/) |
| 2026-11-13 | REEL | tutorial | 1519791 | 23975 | 4317 | Freeze cutout transition | [Reel](https://www.instagram.com/reel/Dfr8ruDTsgo/) |
| 2026-11-11 | REEL | tutorial | 70527 | 652 | 267 | Lyric template + smooth slow motion | [Reel](https://www.instagram.com/reel/Dfm0Y3JTA0Y/) |
| 2026-11-10 | REEL | tutorial | 238095 | 6403 | 931 | Beat-sync zoom photo montage | [Reel](https://www.instagram.com/reel/DfkPYafoBUj/) |
| 2026-11-09 | REEL | tutorial | 630603 | 15578 | 3165 | Multi-panel photo reel + Player 3 + cutout foreground | [Reel](https://www.instagram.com/reel/DfhrR4ksp5a/) |
| 2026-11-06 | REEL | tutorial | 59260 | 894 | 850 | Gemini Diwali photo-to-video | [Reel](https://www.instagram.com/reel/DfZ8TmEzvlY/) |
| 2026-11-03 | REEL | tutorial | 469881 | 11995 | 184 | Cutout flash transition | [Reel](https://www.instagram.com/reel/DfSN7wCskqQ/) |
| 2026-11-01 | REEL | tutorial | 1175138 | 11134 | 6223 | AI body camera tracking | [Reel](https://www.instagram.com/reel/DfNRpdHsF7j/) |
| 2026-10-31 | REEL | tutorial | 2033635 | 64176 | 4861 | Dreamy cinematic filter/HSL/radial blur stack | [Reel](https://www.instagram.com/reel/DfKabXKMu-M/) |
| 2026-10-28 | REEL | tutorial | 360074 | 8609 | 392 | Freeze-frame pop clone transition | [Reel](https://www.instagram.com/reel/DfC5IO_MLz3/) |
| 2026-10-26 | REEL | tutorial | 30996 | 435 | 167 | Gemini toy-to-real car transition | [Reel](https://www.instagram.com/reel/De9iSO1IlLI/) |
| 2026-10-25 | REEL | tutorial | 30195 | 455 | 3 | Diagonal mask wipe | [Reel](https://www.instagram.com/reel/De7Jcn-IPxj/) |
| 2026-10-24 | REEL | tutorial | 185900 | 4509 | 538 | Car logo pop-out | [Reel](https://www.instagram.com/reel/De4oYXRIUpj/) |
| 2026-10-23 | REEL | tutorial | 137624 | 5235 | 887 | Car wheel circular-mask zoom loop | [Reel](https://www.instagram.com/reel/De2Bg7zoQyd/) |
| 2026-10-21 | REEL | tutorial | 37156 | 446 | 3 | Half Slide preset transition + SFX | [Reel](https://www.instagram.com/reel/Dew5qCqIKxG/) |
| 2026-10-20 | REEL | tutorial | 230463 | 6931 | 80 | Inkstroke Fade cutout transition | [Reel](https://www.instagram.com/reel/DeuL3YZzOhM/) |
| 2026-10-18 | REEL | tutorial | 24038 | 311 | 0 | Shake Fade + smooth slow motion | [Reel](https://www.instagram.com/reel/Deo-3xBTW0L/) |
| 2026-10-17 | REEL | tutorial | 32235 | 471 | 1 | Masking Slide transition + whoosh | [Reel](https://www.instagram.com/reel/DemRbzTIibV/) |
| 2026-10-16 | REEL | tutorial | 20172 | 304 | 0 | TRAVELING video-inside-text | [Reel](https://www.instagram.com/reel/DekARnPo5Af/) |
| 2026-10-15 | REEL | tutorial | 31490 | 438 | 2 | Light Dissolve cutout transition | [Reel](https://www.instagram.com/reel/DehV-7nMQRX/) |
| 2026-10-14 | REEL | showcase | 23892 | 61 | 2 | InVideo AI car reveal showcase | [Reel](https://www.instagram.com/reel/Dee1c7Zsxg0/) |
| 2026-10-13 | REEL | tutorial | 25886 | 322 | 4 | Silhouette Pull preset + whoosh | [Reel](https://www.instagram.com/reel/DecK3USzD3d/) |
| 2026-10-12 | REEL | tutorial | 50137 | 870 | 10 | Vertical Slide cutout transition | [Reel](https://www.instagram.com/reel/DeZe9CgIwQC/) |
| 2026-10-11 | REEL | tutorial | 19568 | 370 | 1 | Annular rolling text behind character | [Reel](https://www.instagram.com/reel/DeXGRnlorzv/) |
| 2026-10-10 | REEL | tutorial | 209864 | 11650 | 19 | Side Slice B&W/colour diagonal strip | [Reel](https://www.instagram.com/reel/DeUdd39IUi8/) |
| 2026-10-09 | REEL | showcase | 27003 | 90 | 3 | InVideo car grid showcase | [Reel](https://www.instagram.com/reel/DeR3ZOQI122/) |
| 2026-10-08 | REEL | tutorial | 53957 | 1080 | 4 | Flash Puzzle cutout transition | [Reel](https://www.instagram.com/reel/DePbYp8I8nz/) |
| 2026-10-07 | REEL | tutorial | 13834 | 61 | 4 | Face-motion tracking template | [Reel](https://www.instagram.com/reel/DeMtQP1IoOR/) |
| 2026-10-06 | REEL | tutorial | 23691 | 274 | 4 | Ripple Wipe preset + swoosh | [Reel](https://www.instagram.com/reel/DeKRMGgIZSh/) |
| 2026-10-05 | REEL | tutorial | 26400 | 304 | 2 | Insert Subject selective-colour effect | [Reel](https://www.instagram.com/reel/DeHuVBnMzky/) |
| 2026-10-03 | REEL | tutorial | 25842 | 280 | 7 | Trending song template + slow motion | [Reel](https://www.instagram.com/reel/DeCfDEDM7g_/) |
| 2026-10-02 | REEL | tutorial | 24011 | 280 | 0 | Puzzle Panel / Irregular Panels cutout | [Reel](https://www.instagram.com/reel/Dd_6zZ4Mtbf/) |
| 2026-10-01 | REEL | tutorial | 13785 | 125 | 3 | Horizontal framed-window background composite | [Reel](https://www.instagram.com/reel/Dd9Uf2ssFjm/) |
| 2026-09-30 | REEL | showcase | 18899 | 44 | 4 | InVideo grid puzzle reveal showcase | [Reel](https://www.instagram.com/reel/Dd6zHrvszBr/) |
| 2026-09-29 | REEL | showcase | 16290 | 48 | 2 | InVideo AI agent firestorm prompt demo | [Reel](https://www.instagram.com/reel/Dd4TOmYM9G_/) |
| 2026-09-28 | REEL | showcase | 18188 | 115 | 0 | InVideo AI kinetic-lyric demo | [Reel](https://www.instagram.com/reel/Dd1og0GsQic/) |
| 2026-09-27 | REEL | showcase | 21188 | 46 | 1 | InVideo magic construction AI demo | [Reel](https://www.instagram.com/reel/DdzRJvUM7Wy/) |
| 2026-09-26 | REEL | tutorial | 20644 | 342 | 1 | Text behind dancing subjects | [Reel](https://www.instagram.com/reel/DdwQp2EsgrP/) |
| 2026-09-25 | REEL | showcase | 14675 | 70 | 0 | InVideo astral-projection VFX demo | [Reel](https://www.instagram.com/reel/DduDulhMMaa/) |
| 2026-09-24 | REEL | showcase | 16849 | 85 | 4 | InVideo stack/multiply effect demo | [Reel](https://www.instagram.com/reel/DdrD2qJMdfA/) |
| 2026-09-23 | REEL | tutorial | 17552 | 158 | 11 | Gemini car clip + CapCut speed curve/flash | [Reel](https://www.instagram.com/reel/DdoyDDXsNHM/) |
| 2026-09-21 | REEL | tutorial | 20375 | 229 | 2 | Mirror Mended cutout animation | [Reel](https://www.instagram.com/reel/Ddjid_es3i2/) |
| 2026-09-20 | REEL | tutorial | 27270 | 291 | 0 | 3-layer stacked slow-motion layout | [Reel](https://www.instagram.com/reel/DdgxcqlstOG/) |
| 2026-09-18 | REEL | tutorial | 89781 | 1628 | 14 | Flash Cutout preset + shutter SFX | [Reel](https://www.instagram.com/reel/Ddb51DMMW2H/) |
| 2026-09-17 | REEL | tutorial | 21659 | 242 | 2 | X-Glass preset + shutter SFX | [Reel](https://www.instagram.com/reel/DdZWVt1MNpV/) |
| 2026-09-16 | REEL | tutorial | 19261 | 352 | 0 | Beat-synced background cycling behind rider cutout | [Reel](https://www.instagram.com/reel/DdWiOJtsKtW/) |
| 2026-09-14 | REEL | tutorial | 21020 | 212 | 3 | Panel Pop preset + shutter SFX | [Reel](https://www.instagram.com/reel/DdRqMbosGM5/) |
| 2026-09-13 | REEL | tutorial | 37215 | 188 | 21 | ChatGPT glowing aesthetic photo | [Reel](https://www.instagram.com/reel/DdPDaSfIP3T/) |
| 2026-09-12 | REEL | tutorial | 312345 | 18413 | 50 | Horizontal mirror cutout B&W-to-colour reveal | [Reel](https://www.instagram.com/reel/DdMZPe2MC29/) |
| 2026-09-11 | REEL | tutorial | 15979 | 69 | 3 | ChatGPT 1980s portrait | [Reel](https://www.instagram.com/reel/DdJ8U51y7yI/) |
| 2026-09-08 | REEL | tutorial | 32877 | 597 | 3 | Sudden cutout slide-up transition | [Reel](https://www.instagram.com/reel/DdCI8tlMXD4/) |
| 2026-09-07 | REEL | tutorial | 25548 | 424 | 7 | Multi-circle reveal cutout | [Reel](https://www.instagram.com/reel/Dc_iQ0soxPm/) |
| 2026-09-05 | REEL | tutorial | 24199 | 282 | 3 | B&W cutout transition | [Reel](https://www.instagram.com/reel/Dc6g0SOswYo/) |
| 2026-09-04 | REEL | tutorial | 20850 | 408 | 2 | Hand-drawn Order-In text video matte | [Reel](https://www.instagram.com/reel/Dc3sj0hsnpm/) |
| 2026-09-03 | REEL | tutorial | 21141 | 145 | 3 | 360-degree Story spin via converted photo metadata | [Reel](https://www.instagram.com/reel/Dc1Sh9asJTO/) |
| 2026-09-01 | REEL | tutorial | 407203 | 7486 | 49 | Quarter Block cutout transition | [Reel](https://www.instagram.com/reel/DcwF30ro3Zu/) |
| 2026-08-31 | REEL | tutorial | 343650 | 14935 | 14 | Cutout pop-up over B&W background | [Reel](https://www.instagram.com/reel/DctRyYbMM5r/) |
| 2026-08-29 | REEL | tutorial | 23615 | 400 | 3 | 3D carousel duplicated panels | [Reel](https://www.instagram.com/reel/Dcoapa8MK3I/) |
| 2026-08-28 | REEL | tutorial | 15288 | 122 | 4 | Smoke depth-map silhouette | [Reel](https://www.instagram.com/reel/Dclwkz-sTkl/) |
| 2026-08-27 | REEL | tutorial | 24904 | 312 | 2 | Eye-blink masking transition | [Reel](https://www.instagram.com/reel/DcjNt3FMkJc/) |
| 2026-08-26 | REEL | tutorial | 43000 | 603 | 4 | Mist-spread cutout transition | [Reel](https://www.instagram.com/reel/DcgegRHKphr/) |
| 2026-08-25 | REEL | tutorial | 19669 | 94 | 3 | ChatGPT couple hoodie photo | [Reel](https://www.instagram.com/reel/Dcd9-8mMYa0/) |
| 2026-08-24 | REEL | tutorial | 34296 | 632 | 1 | Replica Wave distortion | [Reel](https://www.instagram.com/reel/DcbR76qM1_7/) |
| 2026-08-23 | REEL | tutorial | 202648 | 5480 | 11 | 3-split frame / Curtains Open cutout | [Reel](https://www.instagram.com/reel/DcY8BlGsJV0/) |
| 2026-08-21 | REEL | tutorial | 22122 | 156 | 14 | Trending Barsat song tutorial (media understanding unavailable) | [Reel](https://www.instagram.com/reel/DcT3DxUMsI-/) |
| 2026-08-20 | REEL | tutorial | 31534 | 444 | 4 | Paste In photo transition | [Reel](https://www.instagram.com/reel/DcRRbfxs0Fa/) |
| 2026-08-18 | REEL | tutorial | 173831 | 2472 | 31 | Slight Morph distortion transition | [Reel](https://www.instagram.com/reel/DcMAm16oUlZ/) |
| 2026-08-17 | REEL | tutorial | 273799 | 8109 | 23 | Car freeze cutout transition | [Reel](https://www.instagram.com/reel/DcJfapkMfVP/) |
| 2026-08-16 | REEL | tutorial | 14497 | 47 | 0 | Gemini FPV drone video from villa photo | [Reel](https://www.instagram.com/reel/DcGqOIYokc0/) |
| 2026-08-15 | REEL | tutorial | 106793 | 1790 | 9 | Flash slow-change white-overlay transition | [Reel](https://www.instagram.com/reel/DcEXsaToOm6/) |
| 2026-08-14 | REEL | tutorial | 20189 | 127 | 62 | ChatGPT Independence Day poster | [Reel](https://www.instagram.com/reel/DcBpWbLs0mi/) |
| 2026-08-13 | REEL | tutorial | 47476 | 696 | 9 | Flashing Close cutout transition | [Reel](https://www.instagram.com/reel/Db_NV4NsmHC/) |
| 2026-08-12 | REEL | tutorial | 33582 | 433 | 1 | Mountain text behind subject | [Reel](https://www.instagram.com/reel/Db8Yw89sCp7/) |
| 2026-08-10 | REEL | tutorial | 3413851 | 198651 | 490 | Zoom-out NATURE video-inside-text | [Reel](https://www.instagram.com/reel/Db3ae5QMn4u/) |
| 2026-08-09 | REEL | tutorial | 40355 | 524 | 9 | Fluid Clash preset + wind SFX | [Reel](https://www.instagram.com/reel/Db1AUdFohEQ/) |
| 2026-08-07 | REEL | tutorial | 19343 | 144 | 26 | ChatGPT sky replacement | [Reel](https://www.instagram.com/reel/DbvrGTRs4sO/) |
| 2026-08-06 | REEL | tutorial | 18869 | 84 | 3 | Omni Reference cinematic AI video | [Reel](https://www.instagram.com/reel/Dbs8LmzM_N0/) |
| 2026-08-05 | REEL | tutorial | 30778 | 256 | 2 | 144p-to-4K template upscale | [Reel](https://www.instagram.com/reel/DbqlPBisv2w/) |
| 2026-08-03 | REEL | tutorial | 18515 | 56 | 0 | Gemini Spider-Man look photo | [Reel](https://www.instagram.com/reel/DblXBp9MtCf/) |
| 2026-08-02 | REEL | tutorial | 40367 | 542 | 7 | Slanted Slices cutout transition | [Reel](https://www.instagram.com/reel/Dbi1haaMGSJ/) |
| 2026-08-01 | REEL | tutorial | 26158 | 171 | 2 | Horizon Clasp preset transition | [Reel](https://www.instagram.com/reel/DbgSxYRspLN/) |
| 2026-07-30 | REEL | tutorial | 29836 | 482 | 3 | Layered character intro poster | [Reel](https://www.instagram.com/reel/DbbQQpeM_TD/) |
| 2026-07-29 | REEL | tutorial | 35797 | 563 | 4 | Circular wipe transition | [Reel](https://www.instagram.com/reel/DbYd0wfsnlv/) |
| 2026-07-27 | REEL | tutorial | 26595 | 225 | 5 | Smooth Stretch distortion transition | [Reel](https://www.instagram.com/reel/DbTWznas4kG/) |

## Appendix B — Methodology and limitations

- Latest 100 public posts per profile were fetched via the connected Instagram account, paginating and excluding stories/highlights and other authors' tagged/collab posts where the API mixed them in, then merged chronologically.
- Each video was analysed through stored media understanding: narrative summary, transcript and on-screen text. This is not human playback; silent screen-recorded tutorials (especially @sanjay_editx7, 4/100 transcripts, all lyrics) were reconstructed from visual summaries and UI text, and slider values are recorded only where legible.
- Missing transcripts/on-screen text are flagged per post in each profile's reels_index.json. Comment-gated prompts, templates and DM resources were not retrieved and are not invented.
- Public metrics only: no saves, shares, reach or watch time for other creators. Metrics are a 22 December 2026 snapshot; some likes/play counts are hidden (null) on a minority of posts.
- Sponsored product claims in Reels are reported as claims, not verified facts. Several @premiere_gal skills are Adobe MAX sneak/unreleased features, flagged in their sections.
- @adamwienckowski's window (Feb 2024–Oct 2025) contains only one beginner colour tutorial despite his DaVinci billing; his contribution is story/hook/scripting and workflow, counted separately in the executive summary.
- The Instagram 360° metadata-unlock skill (@rajxeditx_04) is fragile and policy-sensitive; it is documented for completeness with a Low implementability rating and should not be relied on in production.
- Techniques are summarised in our own words for learning/implementation; do not copy creators' videos, captions, prompts or branding.
