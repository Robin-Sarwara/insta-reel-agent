# @adamwienckowski — distinct editing/creator skills (latest 100 posts)

Scope: latest 100 POST/REEL items (2024-02-08 to 2025-10-09), 93 Reels + 7 carousels, 48 tutorials. Important framing: despite the DaVinci/colour billing, this window is mostly creator-education, storytelling and (from mid-2025) narrated sports stories. Only one dedicated colour tutorial and a handful of pure editing-effect tutorials appear; most teachable value is hooks, scripting, story structure and workflow systems. Summaries are in own words. Anything labelled [standard practice] is an added implementation note, not attributed to the creator. Sponsored claims are flagged as claims.

**Totals: 28 distinct skills — 18 NEW, 10 OVERLAP** vs the existing 42-group library.

## Index

1. [NEW] Kishotenketsu four-part story structure
2. [NEW] Kuleshov-effect juxtaposition editing
3. [NEW] Emotion-led hook + five-person clarity test
4. [NEW] BENS hook formula (Big, Easy, New, Safe)
5. [NEW] Scriptwriting system: structure, one-line spacing, readability, rest
6. [NEW] Storyboarding and shot-list previsualisation
7. [NEW] Topic-Concept-Idea diagnostic
8. [NEW] Idea-generation research system
9. [NEW] Logline: Problem-Intention-Obstacle-Solution
10. [NEW] Dual-story braid (personal + process)
11. [NEW] Music restructuring: duplicate section + riser to hit the hook
12. [NEW] Automatic silence/pause removal (DaVinci, CapCut, Premiere)
13. [NEW] Background-noise removal and voice isolation (Premiere, DaVinci, CapCut)
14. [NEW] Phrase-search movie/TV clip sourcing (PlayPhrase.me)
15. [NEW] Trending-audio and SFX resource workflow
16. [NEW] Phone as monitor, QC screen, and teleprompter
17. [NEW] Reference mashup: steal one element from many, add twist
18. [NEW] Top-down lighting build for small studio
19. [OVERLAP] AI voiceover generation with emotion/speed/comma control
20. [OVERLAP] Text-behind-subject sandwich with Magic Mask
21. [OVERLAP] Gaussian-blur word fade-in text (Fusion Text+)
22. [OVERLAP] Yo-Yo Zoom match-zoom transition
23. [OVERLAP] Muffled audio via low-pass filter (DaVinci + Premiere)
24. [OVERLAP] Beginner DaVinci colour: Correct / Grade / Log three-node system
25. [OVERLAP] AI caption + transition + music-description pipeline (Submagic)
26. [OVERLAP] All-in-one AI editor workflow (VEED)
27. [OVERLAP] Creator systems: templates, locked settings, hook-weighted effort, 8-step pipeline
28. [OVERLAP] Unique visual identity resources: LUTs, brand archetype, fonts

## 1. Kishotenketsu four-part story structure — NEW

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

## 2. Kuleshov-effect juxtaposition editing — NEW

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

## 3. Emotion-led hook + five-person clarity test — NEW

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

## 4. BENS hook formula (Big, Easy, New, Safe) — NEW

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

## 5. Scriptwriting system: structure, one-line spacing, readability, rest — NEW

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

## 6. Storyboarding and shot-list previsualisation — NEW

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

## 7. Topic-Concept-Idea diagnostic — NEW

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

## 8. Idea-generation research system — NEW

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

## 9. Logline: Problem-Intention-Obstacle-Solution — NEW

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

## 10. Dual-story braid (personal + process) — NEW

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

## 11. Music restructuring: duplicate section + riser to hit the hook — NEW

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

## 12. Automatic silence/pause removal (DaVinci, CapCut, Premiere) — NEW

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

## 13. Background-noise removal and voice isolation (Premiere, DaVinci, CapCut) — NEW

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

## 14. Phrase-search movie/TV clip sourcing (PlayPhrase.me) — NEW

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

## 15. Trending-audio and SFX resource workflow — NEW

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

## 16. Phone as monitor, QC screen, and teleprompter — NEW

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

## 17. Reference mashup: steal one element from many, add twist — NEW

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

## 18. Top-down lighting build for small studio — NEW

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

## 19. AI voiceover generation with emotion/speed/comma control — OVERLAP

**Overlap:** Justin: audio design (low-pass muffle + voiceover) — adds MotionArray-specific generation workflow

- **What it is:** Filter voices by emotion, paste script, generate, then adjust speed/emotion and use commas to shape pacing before dropping into timeline.
- **Viewer effect:** Studio-style VO in minutes, controllable emotion.
- **When to use:** Explainers, ads, faceless channels.
- **Difficulty:** Beginner
- **Apps/tools:** MotionArray AI voiceover (named, sponsored)
- **Prerequisites:** Final script
- **What the Reel(s) showed:** Contrasts 2000 studio process with 2024 generation; emotion-first voice choice, filters, generate, tweak speed/emotion/commas.
- **Detailed steps:**
  1. Choose emotion before voice timbre
  2. Filter voices; audition with hardest line
  3. Paste script; generate
  4. Adjust speed/emotion; add commas for pauses
  5. Place in timeline; duck music under VO
- **Key settings/values:** No numeric speed/emotion values stated.
- **Common mistakes/fixes:** Flat emotion mismatch; comma-stuffing causing choppy delivery.
- **Pro tips:** One line per script segment gives clean generation chunks.
- **Practice exercise:** Generate same paragraph in 3 emotions; pick by blind listen.
- **Agent implementability:** High — TTS APIs + FFmpeg loudnorm/ducking; agent-native. Check voice licensing terms.
- **Source Reel(s):**
  - 2024-11-04 · 643 likes · 12 comments · 23,687 plays · https://www.instagram.com/reel/DB9vk-ESmgs/

## 20. Text-behind-subject sandwich with Magic Mask — OVERLAP

**Overlap:** Kaushal masking & feathered reveals; Justin AI Object Mask tracking — adds DaVinci Fusion Magic Mask layer order

- **What it is:** Stack: main clip, text above it, duplicated clip on top masked around subject, so text appears sandwiched between subject and background.
- **Viewer effect:** Depth; subject pops over typography.
- **When to use:** Titles, hooks, fashion/product Reels.
- **Difficulty:** Intermediate
- **Apps/tools:** DaVinci Resolve Fusion Magic Mask (his choice); alt-drag duplicate in most apps
- **Prerequisites:** Subject with clean edges
- **What the Reel(s) showed:** Part 2 of text-effects series: layer order, alt-drag duplication, Magic Mask to remove background of top copy.
- **Detailed steps:**
  1. Place main clip
  2. Add text layer above
  3. Duplicate clip to top (alt-drag)
  4. Magic Mask subject on top copy; refine edges
  5. Animate text in/out behind subject
- **Key settings/values:** No mask settings stated. [standard practice] slight feather 1-3px equivalent to avoid halo.
- **Common mistakes/fixes:** Hair/edge fringing; text unreadable where subject covers key words.
- **Pro tips:** Keep text large and few words; subject occlusion is the effect.
- **Practice exercise:** One word behind subject, animate scale; check edges frame by frame.
- **Agent implementability:** Medium — Code: rembg/MediaPipe segmentation + Pillow text + FFmpeg composite; edge quality below Magic Mask, needs QA.
- **Source Reel(s):**
  - 2024-05-18 · 909 likes · 12 comments · 24,566 plays · https://www.instagram.com/reel/C7HFlJRLMMq/

## 21. Gaussian-blur word fade-in text (Fusion Text+) — OVERLAP

**Overlap:** Kaushal text animation presets; Justin word-by-word captions — adds blur+opacity keyframe recipe

- **What it is:** One word per Text+ clip; Gaussian blur + opacity keyframed from blurred/invisible to sharp/100% over a few frames; duplicate, change word, reposition per word.
- **Viewer effect:** Soft cinematic word-by-word reveal.
- **When to use:** Premium/minimal titles, quotes, hooks.
- **Difficulty:** Intermediate
- **Apps/tools:** DaVinci Resolve Text+ / Fusion (shown); style credited to another creator, Premiere preset mentioned in caption
- **Prerequisites:** Font choice
- **What the Reel(s) showed:** Part 3 of series with exact keyframe logic; caption credits style populariser and a Premiere blur-font preset.
- **Detailed steps:**
  1. Create Text+ with one word
  2. Add Gaussian blur effect
  3. Keyframe blur high + opacity 0 at start
  4. Few frames later: blur 0, opacity 100%
  5. Duplicate per word; change text/position; stagger
- **Key settings/values:** Blur amount not stated ('a few frames' for ramp). [standard practice] 6-12 frames at 30fps, blur radius ~20-40px at 1080p as starting point, labelled as practice not his value.
- **Common mistakes/fixes:** Blur too long = unreadable; all words same position = static.
- **Pro tips:** Repositioning each word creates eye movement across frame.
- **Practice exercise:** Animate a 5-word quote; export loop; check readability at phone size.
- **Agent implementability:** High — Pillow render word PNGs with GaussianBlur + alpha ramp, FFmpeg overlay sequence; fully codeable.
- **Source Reel(s):**
  - 2024-05-20 · 913 likes · 14 comments · 27,549 plays · https://www.instagram.com/reel/C7MvsbTutJt/

## 22. Yo-Yo Zoom match-zoom transition — OVERLAP

**Overlap:** Kaushal keyframes & easing graphs, slide/zoom photo movement — adds two-wide-shot face-aligned location change

- **What it is:** Wide shot zooms rapidly into face; next shot starts zoomed on face in new location and zooms out to reveal it.
- **Viewer effect:** Playful location change without cutaway.
- **When to use:** Vlogs, tutorials, travel, comedy.
- **Difficulty:** Intermediate
- **Apps/tools:** DaVinci Resolve (screen shown); any keyframe editor
- **Prerequisites:** Two wide shots, similar face position/scale
- **What the Reel(s) showed:** Full steps in transcript: keyframe start/end of clip 1 zoom-in, zoom clip 2 to line up face, keyframe end zoom-out. Stored description mentions animation curves/motion blur options; transcript itself does not — treat as secondary.
- **Detailed steps:**
  1. Shoot two wide shots, face near same frame position
  2. Keyframe clip1 start (normal) and end (zoomed to face)
  3. Scale clip2 start to match face size/position
  4. Keyframe clip2 end zoomed out to wide
  5. Ease curves; add motion blur if available [secondary evidence]
- **Key settings/values:** Zoom amounts not stated. [standard practice] 100%->250-400% over 8-15 frames each side, matched face centre.
- **Common mistakes/fixes:** Face misalignment = jump; digital zoom softness on low-res footage.
- **Pro tips:** Shoot wider/higher-res than delivery to keep zoom clean.
- **Practice exercise:** Film two rooms, match face position with grid overlay, edit transition.
- **Agent implementability:** High — OpenCV face detection to compute crop/scale, FFmpeg zoompan/crop animation; agent-feasible with alignment QA.
- **Source Reel(s):**
  - 2024-02-13 · 3,590 likes · 39 comments · 97,268 plays · https://www.instagram.com/reel/C3Tbaz_rC58/

## 23. Muffled audio via low-pass filter (DaVinci + Premiere) — OVERLAP

**Overlap:** Justin: audio design low-pass muffle — adds cross-app shift-drag recipe

- **What it is:** Drag Low Pass onto clip (DaVinci Audio FX / Premiere Effects), shift-drag the cutoff dot left until muffled to taste; Premiere via Effect Controls > Edit.
- **Viewer effect:** Through-wall / memory / underwater / phone-in-pocket feel; contrast when clarity returns.
- **When to use:** Transitions, POV, flashbacks, comedy.
- **Difficulty:** Beginner
- **Apps/tools:** DaVinci Resolve, Premiere Pro (both shown)
- **Prerequisites:** Audio clip to treat
- **What the Reel(s) showed:** 15-second cross-app tutorial; his best-performing pure editing tutorial in set by plays (216K).
- **Detailed steps:**
  1. Duplicate/split clip where muffle applies
  2. Apply Low Pass effect
  3. Shift-drag cutoff left while listening
  4. Automate cutoff back up for reveal [standard practice]
  5. Check dialogue intelligibility intent
- **Key settings/values:** No cutoff Hz stated. [standard practice] 400-800Hz strong muffle, 1-2kHz mild; label as practice.
- **Common mistakes/fixes:** Muffling whole video; abrupt on/off without ramp.
- **Pro tips:** Pair with visual blur/darkening for POV coherence.
- **Practice exercise:** Muffle intro, sweep to clear on hook payoff.
- **Agent implementability:** High — FFmpeg lowpass=f=600 with timeline automation via volume/filter expressions or segment crossfades.
- **Source Reel(s):**
  - 2024-10-01 · 10,566 likes · 57 comments · 216,006 plays · https://www.instagram.com/reel/DAmGGDAydcs/

## 24. Beginner DaVinci colour: Correct / Grade / Log three-node system — OVERLAP

**Overlap:** Justin professional colour system (LOG/LUT/scopes); Kaushal colour/filters/glow/curves — adds simplified beginner node order and LUT intensity value

- **What it is:** Shift+6 to Colour page; Alt/Option+S add nodes named Correct, Grade, and third only for LOG/flat. Correct node: make it look real (blacks black, whites white) with wheels — offset/global, gain/highlights, gamma/mids, lift/shadows — plus temperature and saturation. Grade node: creative colour or LUT, reduce LUT gain to 0.3 if too intense. Copy grade to other clips, minor adjustments.
- **Viewer effect:** Clean, consistent colour without advanced colour science.
- **When to use:** Beginner grading, matching clips, LUT use.
- **Difficulty:** Beginner
- **Apps/tools:** DaVinci Resolve (named)
- **Prerequisites:** Footage; optional LUT
- **What the Reel(s) showed:** Only dedicated colour tutorial in latest 100; split-screen screen recording, before/after. Despite profile billing as colour, colour content is a single beginner Reel in this window.
- **Detailed steps:**
  1. Shift+6 Colour page
  2. Alt/Option+S x3 nodes: Correct / Grade / (Log if needed)
  3. Correct: exposure wheels, temperature, saturation
  4. Grade: creative look or LUT; set LUT node gain ~0.3
  5. Copy/paste grade to clips; tweak per clip
- **Key settings/values:** LUT gain 0.3 is his stated value. Shortcuts Shift+6, Alt/Option+S stated. Wheel directions: drag left darker, right brighter (his simplification).
- **Common mistakes/fixes:** Grading before correcting; full-strength LUT; copying grade without per-clip exposure check.
- **Pro tips:** Name nodes — future-you and collaborators can read the tree.
- **Practice exercise:** Grade 3 clips with 3-node system; match skin tones across cuts.
- **Agent implementability:** Medium — FFmpeg eq/curves/lut3d with intensity blend (split+opacity 0.3) replicates structure; aesthetic judgement needs reference frames/human QA. No scopes workflow taught here.
- **Source Reel(s):**
  - 2024-02-08 · 3,027 likes · 59 comments · 61,954 plays · https://www.instagram.com/reel/C3GqumjrPWR/

## 25. AI caption + transition + music-description pipeline (Submagic) — OVERLAP

**Overlap:** Justin word-by-word auto captions; Kaushal AI auto-editing workflow — adds Submagic-specific order of operations

- **What it is:** Rough-cut pauses first, upload to Submagic, pick/customise caption style, auto-generate transitions, pick song using generated description. Claims editing time cut 56%, videos under an hour (sponsored claim).
- **Viewer effect:** Fast captioned short-form with animated text.
- **When to use:** Talking-head at volume, silent-viewing audiences.
- **Difficulty:** Beginner
- **Apps/tools:** Submagic (named, sponsored)
- **Prerequisites:** Rough-cut video
- **What the Reel(s) showed:** Two sponsored Reels: captions rationale (loud/quiet viewing) and full pipeline with 56% claim — treat claim as marketing, not measured evidence.
- **Detailed steps:**
  1. Script, record, rough-cut pauses in editor
  2. Upload to Submagic
  3. Choose/customise caption template
  4. Auto-generate transitions; review each
  5. Pick song from generated description; export
- **Key settings/values:** 56% / under-an-hour are his sponsored claims, not settings.
- **Common mistakes/fixes:** Auto transitions on every cut = chaos; caption errors on names/numbers.
- **Pro tips:** Customise captions for brand recognition.
- **Practice exercise:** Caption one video manually vs pipeline; compare time/errors.
- **Agent implementability:** High — Whisper word timestamps + Pillow/ASS captions + FFmpeg transitions; agent-native without Submagic.
- **Source Reel(s):**
  - 2024-03-05 · 2,129 likes · 36 comments · 69,346 plays · https://www.instagram.com/reel/C4J3OHfpaLE/
  - 2024-04-02 · 1,345 likes · 21 comments · 34,373 plays · https://www.instagram.com/reel/C5RetoVS8EW/

## 26. All-in-one AI editor workflow (VEED) — OVERLAP

**Overlap:** Kaushal AI auto-editing workflow / AI replacement-generation — adds VEED feature set

- **What it is:** Text-to-video, AI B-roll, auto subtitles/customisable captions, templates in one simple platform instead of multiple subscriptions (he cites up to $200/month stack). Sponsored.
- **Viewer effect:** Beginner-friendly creation without pro editor learning curve.
- **When to use:** Small business, quick social video.
- **Difficulty:** Beginner
- **Apps/tools:** VEED (named, sponsored)
- **Prerequisites:** Script or footage
- **What the Reel(s) showed:** Two sponsored Reels; one transcript missing, on-screen text + description show feature list. No step-level settings taught.
- **Detailed steps:**
  1. Start from text or upload footage
  2. Generate/select AI B-roll
  3. Auto subtitles; customise style
  4. Apply template; adjust pacing
  5. Export; QC on phone
- **Key settings/values:** Subscription figures are his on-screen claims, not verified pricing.
- **Common mistakes/fixes:** Generic AI B-roll mismatched to script; template look identical to everyone.
- **Pro tips:** Use for drafts/speed, pro editor for signature work.
- **Practice exercise:** Make same 30s video in VEED-style pipeline vs manual; compare.
- **Agent implementability:** Medium — Agent can replicate pipeline with LLM+TTS+stock+FFmpeg; VEED itself is GUI/API-dependent.
- **Source Reel(s):**
  - 2025-03-19 · 306 likes · 38 comments · 13,081 plays · https://www.instagram.com/reel/DHYYdQFRfe1/
  - 2025-04-03 · 145 likes · 15 comments · 9,024 plays · https://www.instagram.com/reel/DH_dyuNubkk/

## 27. Creator systems: templates, locked settings, hook-weighted effort, 8-step pipeline — OVERLAP

**Overlap:** Justin Premiere workflow system — adds Adam's specific system components and effort allocation

- **What it is:** Don't split effort equally: hook section matters most. Lock camera settings, project/editing templates (folders: timelines/footage/audio/graphics/adjustments visible), idea routines from day one. Pipeline: gather inspiration, idea dump, (step 3 not in stored text), perfect hook, script+storyboard, shot list, shoot, edit. Rapid variant: idea prompt, 5-point script, choose song, cut pauses.
- **Viewer effect:** No starting-from-scratch feeling; consistent quality and speed.
- **When to use:** Anyone posting weekly+.
- **Difficulty:** Beginner
- **Apps/tools:** Notion template (Creative Cache, promoted), editor templates
- **Prerequisites:** Recurring format
- **What the Reel(s) showed:** Growth post-mortem + 8-step Reel (step 3 missing in on-screen text — flagged) + habits Reel (keyboard shortcuts, planning, camera settings).
- **Detailed steps:**
  1. Create project template: folders, timeline, caption/text presets
  2. Lock camera settings; save as preset
  3. Idea routine: weekly capture + scoring
  4. Allocate most effort to hook/first seconds
  5. Follow pipeline checklist per video
- **Key settings/values:** Effort split criticised: equal thirds. No replacement percentages stated.
- **Common mistakes/fixes:** Templates so rigid every video looks identical; systems before any posting (procrastination).
- **Pro tips:** Keyboard shortcuts + planning named as speed multipliers.
- **Practice exercise:** Build template project; time next 3 edits vs previous.
- **Agent implementability:** High — Agent: folder/template scaffolding, checklist state, preset JSON for captions/exports; fully codeable.
- **Source Reel(s):**
  - 2024-06-25 · 739 likes · 44 comments · 21,920 plays · https://www.instagram.com/reel/C8pY94luWxn/
  - 2024-05-05 · 4,077 likes · 2,337 comments · 82,979 plays · https://www.instagram.com/reel/C6mEbbYxk9z/
  - 2024-05-02 · 1,441 likes · 383 comments · 30,071 plays · https://www.instagram.com/reel/C6ewxmvu3DP/
  - 2024-07-12 · 2,355 likes · 229 comments · 62,700 plays · https://www.instagram.com/reel/C9U0QMxOkAY/

## 28. Unique visual identity resources: LUTs, brand archetype, fonts — OVERLAP

**Overlap:** Kaushal colour/filters; text animation — adds identity-level framing. LOW EVIDENCE: no transcript/on-screen text

- **What it is:** Use LUTs, a brand archetype, and deliberate font choices (plus DaVinci) to make videos recognisably yours. Specific resources not recoverable from stored text.
- **Viewer effect:** Recognisability in feed within one frame.
- **When to use:** Creators building a look.
- **Difficulty:** Intermediate
- **Apps/tools:** DaVinci Resolve, LUTs, fonts (mentioned in description)
- **Prerequisites:** Existing footage/style references
- **What the Reel(s) showed:** Single Reel, transcript and on-screen text both missing; only stored description mentions LUTs/archetype/fonts. Included for completeness, flagged low-confidence — do not attribute specific products.
- **Detailed steps:**
  1. Define archetype/personality in one line
  2. Pick 1-2 fonts, use consistently
  3. Build/choose LUT; apply at reduced intensity
  4. Repeat background/framing cues
  5. Audit grid: recognisable without username?
- **Key settings/values:** No settings recoverable.
- **Common mistakes/fixes:** Changing look every video; LUT overpowering skin tones.
- **Pro tips:** Consistency beats novelty for identity.
- **Practice exercise:** Create one-page style sheet: font, colours, LUT, framing.
- **Agent implementability:** Medium — Agent can enforce style tokens (fonts, colour palette, LUT blend) across renders via Pillow/FFmpeg.
- **Source Reel(s):**
  - 2024-05-23 · 2,346 likes · 33 comments · 64,084 plays · https://www.instagram.com/reel/C7UNDthuiUB/

## Not extractable / flagged

- Text-effects Part 1 (2024-05-13, 149,036 plays): transcript and on-screen text both missing; stored description confirms a text-effect tutorial but not which effect. Not invented.
- 'Resources to make videos unique' (2024-05-23): no transcript/on-screen text; included only as low-evidence identity skill #28.
- 'How to ruin your videos' (2024-03-08): satirical anti-tutorial, no transcript; no distinct skill extracted.
- Carousels (7): slides not transcribed; storyboard/blueprint skills rest on captions + corroborating Reels only.
- 23 of 93 videos lack transcripts, 12 lack on-screen text (see reels_index.json evidence flags).