# @stevenwommack — distinct editing skills (latest 100 posts, 2026-10-09 to 2026-12-22)

88 tutorials, 7 showcase, 5 other. 37 distinct skills after merging duplicates within the profile: **12 NEW** vs the existing 42-group library, **25 OVERLAP** (with what this profile adds noted). Summaries are in my own words; steps marked [Reel] come from the Reel evidence (transcript/on-screen text/narrative), [standard practice] marks additions not shown. Where a prompt was comment-gated, its exact text was not available and is not invented.


## NEW skills

### N1. Two-stage LLM prompt compilation for AI video — NEW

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

### N2. AI frame-anchored continuation & start/end-frame transition, spliced to real footage — NEW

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

### N3. Stop-motion by interval deletion (continuous take, cut the hands) — NEW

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

### N4. Freeze-step reveal with hand-drawn outline — NEW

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

### N5. Marker-based alignment montage (head-X / eye-dot registration) — NEW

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

### N6. iPhone Spatial Scene wiggle capture with sticker-depth layering — NEW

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

### N7. Lyric-pose photobooth strip (manual CapCut method + auto editor) — NEW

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

### N8. Activity-stamp choreographed overlay (Strava-style data graphic) — NEW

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

### N9. In-camera exposure-pull sky reveal — NEW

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

### N10. Lens-switch zoom-out location reveal (4x to wide, in-camera) — NEW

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

### N11. Composition system: gap / diagonal / grid / H-cut / V-shape / focus point / centre — NEW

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

### N12. Alternating-scene flicker by chunk deletion — NEW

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


## OVERLAP skills

### O1. Double-horizon mirror mask (inception landscape) — OVERLAP

- **Overlaps existing library:** Kaushal masking & feathered reveals + clone/dual video. Adds: mirrored-duplicate horizon recipe with horizontal mask feather.
- **What it is:** Duplicate a horizon clip as an overlay, flip it vertically, and feather-mask the join so the landscape mirrors itself top-to-bottom.
- **Viewer effect:** A symmetrical inception world: skyline/water reflected as a second horizon above.
- **When to use:** Harbour, lake, mountain-ridge landscape Reels.
- **Difficulty:** Easy
- **Apps/tools (as shown):** CapCut (split, overlay, horizontal mask), as shown; export 1080p.
- **Prerequisites:** Horizon clip filmed horizontally, subject/horizon near frame middle.
- **What the Reels showed:** Reel shows: film horizontally at a harbour; split clip in middle, send back part to overlay under the front, rotate/flip it on top, horizontal mask with the line turned so both grounds show, feather pulled down; optional text; export 1080p.
- **Detailed steps:**
  1. Film horizontally with a clean horizon line.
  2. Split the clip; move one part to overlay; flip it vertically and position it as the top half.
  3. Apply a horizontal mask at the join; feather it until the seam disappears.
  4. [standard practice] Nudge scale/position so vertical elements (masts, towers) align across the seam.
- **Key settings/values:** 1080p export; mask feather amount not stated.
- **Common mistakes / fixes:** Seam visible where waves/elements don't align; horizon not level in source; text placed across the seam looking broken.
- **Pro tips:** Calm water and a straight horizon make the mirror read instantly.
- **Practice exercise:** Mirror one harbour clip and hide the seam with feather only.
- **Agent implementability: High.** FFmpeg: flip, stack, gradient alpha mask blend. Fully automatable.
- **Source Reel(s) (1):**
  - #1 Double-horizon mirror landscape — 2026-12-22 · likes n/a · comments 4 · plays n/a · https://www.instagram.com/reel/DhP4WRyRD6S/

### O2. AI motion-transfer character swap (reference video + ordered character photos) — OVERLAP

- **Overlaps existing library:** Kaushal AI replacement/generation. Adds: named tools (Higgsfield Genjutsu, Dreamina Video Recreate), community-template library, ordered multi-character photo slots, light/pro modes.
- **What it is:** Upload a trending reference video as the motion template plus photos of your characters (self, dog, product, car) in slot order; the model re-performs the clip with your cast.
- **Viewer effect:** You/your pet star in a viral dance, celebration, dunk or movie scene without filming it.
- **When to use:** Trend-jacking, pet/character comedy, sports-celebration recreations.
- **Difficulty:** Easy
- **Apps/tools (as shown):** Higgsfield Genjutsu (community trending templates or uploaded reference; light vs pro mode) and Dreamina Video Recreate / motion transfer (as shown across 13 Reels). Reference videos sometimes sourced from the creator's broadcast channel.
- **Prerequisites:** Clear photos of each character (often two angles); the reference clip; awareness of likeness/rights for other people's clips.
- **What the Reels showed:** Reels consistently show: take character photos, open Genjutsu/Dreamina, pick template or upload reference video, add photos in the correct order (first/second character), generate. Variants: dance, elevator scene, cafe scene, model-car to real car (two car photos front/back), 24-card trend (self + car + card screenshots).
- **Detailed steps:**
  1. Photograph each character cleanly, full-body where the template needs it.
  2. Choose the community template or upload the reference video.
  3. [Reel] Add character photos in slot order — order determines who plays which role.
  4. Pick light (cheaper) vs pro where offered; generate; re-roll if faces/hands break.
  5. [standard practice] Check generated clip for identity drift and extra limbs before posting; disclose AI where required.
- **Key settings/values:** Light/pro mode choice shown once; resolution adjustable in Dreamina (value not stated).
- **Common mistakes / fixes:** Photos added in wrong order swapping roles; cluttered character photos confusing identity; using reference clips without rights.
- **Pro tips:** Two photos per character (front + side) improved results in several Reels.
- **Practice exercise:** Recreate one trending clip with two characters and verify slot order.
- **Agent implementability: Medium.** Needs a motion-transfer API; agent can prepare photos, order slots and QC output, but generation is external and rights checks are human.
- **Source Reel(s) (13):**
  - #31 AI motion-transfer football header meme — 2026-11-26 · likes n/a · comments 83 · plays n/a · https://www.instagram.com/reel/DgM6pOdyia_/
  - #37 AI motion-transfer pet into movie scene — 2026-11-21 · likes n/a · comments 105 · plays n/a · https://www.instagram.com/reel/Df__JvISdAe/
  - #43 AI motion-transfer dance, characters added — 2026-11-18 · likes 104874 · comments 451 · plays 4717744 · https://www.instagram.com/reel/Df440KeSFC1/
  - #48 AI motion-transfer viral clip recreation — 2026-11-16 · likes 21489 · comments 239 · plays 1292125 · https://www.instagram.com/reel/Df1LJOCRvNC/
  - #61 AI motion-transfer elevator scene — 2026-11-06 · likes n/a · comments 201 · plays n/a · https://www.instagram.com/reel/DfZfjspxJfq/
  - #66 AI motion-transfer cafe scene — 2026-11-02 · likes 10667 · comments 255 · plays 1098037 · https://www.instagram.com/reel/DfPpcIJsU5A/
  - #67 AI motion-transfer trending clip insert — 2026-10-31 · likes 19924 · comments 119 · plays 1019889 · https://www.instagram.com/reel/DfKZtqCMNqw/
  - #72 AI motion-transfer character swap — 2026-10-27 · likes 86089 · comments 405 · plays 2665855 · https://www.instagram.com/reel/De_t7nxsMc8/
  - #77 AI motion-transfer model-car to real car — 2026-10-24 · likes 108709 · comments 710 · plays 3377666 · https://www.instagram.com/reel/De3u1Tfxp_X/
  - #79 AI motion-transfer dunk scene — 2026-10-22 · likes 23652 · comments 117 · plays 1148096 · https://www.instagram.com/reel/DezSQWqMtuY/
  - #84 AI motion-transfer celebration recreation — 2026-10-19 · likes 29861 · comments 284 · plays 1099138 · https://www.instagram.com/reel/DerkGUXs3A-/
  - #88 AI motion-transfer character add to clip — 2026-10-16 · likes 44763 · comments 370 · plays 1779734 · https://www.instagram.com/reel/Deji7PFsKTe/
  - #89 AI motion-transfer car/card trend — 2026-10-15 · likes 54749 · comments 429 · plays 1690042 · https://www.instagram.com/reel/DehZ-uUsPh9/

### O3. AI reference-image scene generation with @-referencing — OVERLAP

- **Overlaps existing library:** Kaushal AI replacement/generation + Justin AI image workflows. Adds: @-tagging uploaded references inside the prompt, multi-reference identity/product scenes, model/settings catalogue.
- **What it is:** Upload reference images (selfie, pet, car, logo, cap), write a prompt that @-references each image where it should appear, set model/duration/ratio/resolution, generate a scene that never happened.
- **Viewer effect:** A giant dog in the city, a dart through your portrait, a logo popcorn-pop promo, a drift birthday — photoreal or stylised.
- **When to use:** Product promos, impossible scenes, pet/character content.
- **Difficulty:** Easy-Medium
- **Apps/tools (as shown):** Artlist AI Video (HappyWan, Seedance 2.5, Kling 4.0 as shown), Higgsfield (Seedance 2.5), Dreamina (Seedance 2.5). Prompts usually comment-gated.
- **Prerequisites:** Sharp reference photos; a prompt naming each reference's role.
- **What the Reels showed:** Reels show: upload selfie/pet/car/logo; paste gated prompt; @-select the image at each mention (e.g. everywhere it says driver/car); set ratio/duration/resolution; generate. Settings seen: cap-throw 10s HappyWan with 3 references (throw frame, catch frame, cap photo); drift 9:16, 8s, 720p Seedance 2.5; popcorn vertical, 10s; giant dog Kling 4.0, 10s; kiss stop-motion 14s, 4:3, 480p draft for free credits.
- **Detailed steps:**
  1. Shoot references from the angles the scene needs (front/side/close-up).
  2. Write the prompt with a placeholder per reference, then @-tag the actual image at each placeholder.
  3. [Reel] Set model, ratio, duration, resolution before generating; draft/low-res first where free.
  4. [standard practice] Describe camera movement and ending pose explicitly; models default to drifting.
- **Key settings/values:** See settings above; several prompts gated, exact text unavailable.
- **Common mistakes / fixes:** Reference not @-tagged so model invents a different person/product; too many references diluting identity; final-res first burning credits.
- **Pro tips:** One hero reference + one detail reference beats five similar photos.
- **Practice exercise:** Generate a 8-10s product scene from two references with @-tags.
- **Agent implementability: Medium.** Agent can draft prompts, manage references and call generation APIs; visual QC and rights judgement remain human/vision-model work.
- **Source Reel(s) (10):**
  - #2 AI anime fight via prompt compiler — 2026-12-20 · likes 16657 · comments 7975 · plays 987666 · https://www.instagram.com/reel/DhLG4RjRQpE/
  - #10 AI anime fight, Kling prompt compiler — 2026-12-16 · likes 21669 · comments 8344 · plays 1105364 · https://www.instagram.com/reel/DhAdmmVxmLv/
  - #11 AI cap-throw slow-motion from references — 2026-12-15 · likes n/a · comments 755 · plays n/a · https://www.instagram.com/reel/Dg-bzeMRmpS/
  - #14 AI stop-motion drawing kiss scene — 2026-12-13 · likes n/a · comments 903 · plays n/a · https://www.instagram.com/reel/Dg47fqNRuIU/
  - #22 AI anime cooking from recipe prompt — 2026-12-06 · likes 16688 · comments 8020 · plays 1024812 · https://www.instagram.com/reel/Dgm0iRwRjQK/
  - #35 AI dart/arrow-through scene from selfie — 2026-11-23 · likes n/a · comments 873 · plays n/a · https://www.instagram.com/reel/DgFmTKkx5Gd/
  - #58 AI popcorn-pop logo/pet promo — 2026-11-08 · likes n/a · comments 2013 · plays n/a · https://www.instagram.com/reel/Dfef-0uxgdu/
  - #70 AI drift-car birthday scene from references — 2026-10-29 · likes 46878 · comments 34530 · plays 3206777 · https://www.instagram.com/reel/DfE18gCxPdY/
  - #81 AI giant pet in city from photo — 2026-10-21 · likes n/a · comments 2297 · plays n/a · https://www.instagram.com/reel/Dew2yfgMEa3/
  - #100 AI agent car-celebration scene — 2026-10-09 · likes n/a · comments 4210 · plays n/a · https://www.instagram.com/reel/DeR-rpEMmWQ/

### O4. AI agent inside a timeline editor (prompt-driven restyle/transformation) — OVERLAP

- **Overlaps existing library:** Kaushal AI auto-editing workflow. Adds: agent operating visibly in an editable timeline, @-referenced source media, post-generation manual adjustment.
- **What it is:** Upload footage/photos to a web timeline editor, add its AI agent, prompt a transformation (paper-sketch mixed media, liquid logo morph, celebration scene), watch the agent build it on the timeline, then tweak manually.
- **Viewer effect:** Stylised restyles and transformations with an editable timeline instead of a black-box render.
- **When to use:** Mixed-media looks, logo animations, AI scenes needing timing tweaks.
- **Difficulty:** Easy-Medium
- **Apps/tools (as shown):** invideo.io timeline editor + AI agent (as shown in 3 Reels). Prompts comment-gated.
- **Prerequisites:** Source clip/photos uploaded; prompt describing style and sequence.
- **What the Reels showed:** Reels show: film wide/horizontal, upload to the editor under the chat box, drag to timeline, add agent, paste prompt with @-referenced images, agent stylises/builds scenes in the timeline, adjust if needed, export.
- **Detailed steps:**
  1. Upload and place source media on the timeline first.
  2. Add the agent; prompt with @-references to each asset and the desired style/sequence.
  3. Review the agent's timeline edits; adjust timing/order manually.
  4. [standard practice] Keep the pre-agent timeline duplicated so you can revert.
- **Key settings/values:** No numeric settings shown.
- **Common mistakes / fixes:** Prompt too vague, agent restyles everything including faces you wanted kept; not checking timeline before export.
- **Pro tips:** Specify what must stay unchanged (face, logo shape, timing) in the prompt.
- **Practice exercise:** Restyle one clip to a paper/sketch look via an agent prompt, then fix one timing issue manually.
- **Agent implementability: Medium.** Agent-to-agent workflow is natural for an AI agent with API access; result quality is model-dependent. No local FFmpeg equivalent for the restyle.
- **Source Reel(s) (3):**
  - #91 AI agent mixed-media paper-sketch restyle — 2026-10-15 · likes 10836 · comments 1751 · plays 671951 · https://www.instagram.com/reel/DegkiPHRb_d/
  - #96 AI agent liquid car-logo transformation — 2026-10-11 · likes 52543 · comments 12643 · plays 3363681 · https://www.instagram.com/reel/DeXHJ6QscMI/
  - #100 AI agent car-celebration scene — 2026-10-09 · likes n/a · comments 4210 · plays n/a · https://www.instagram.com/reel/DeR-rpEMmWQ/

### O5. Occlusion / match-cut transition choreography (in-camera wipe family) — OVERLAP

- **Overlaps existing library:** Kaushal splice/blend & opacity transitions + Justin procedural transition library. Adds: a catalogue of phone-native occlusion gestures with exact split points.
- **What it is:** End shot 1 with an object/hand/body covering or swiping across the lens, start shot 2 with the matching motion in a new location/outfit, and split both clips at the identical occlusion moment.
- **Viewer effect:** A seamless in-camera transition: card swipe, umbrella cover, t-shirt throw, finger circle, drink swipe, card flip, upside-down hands.
- **When to use:** Travel location changes, outfit changes, product reveals.
- **Difficulty:** Easy
- **Apps/tools (as shown):** CapCut or Instagram Edits (split/delete), as shown; phone only.
- **Prerequisites:** Two shots with matched gesture, direction, speed and framing; tripod or marked position.
- **What the Reels showed:** Reels show the same edit grammar repeatedly: film gesture in location 1, repeat in location 2, split clip 1 right as occlusion completes and delete the back, split clip 2 at the same point and delete the front. Umbrella variant: 5x top-down from balcony, marked floor spot, split when umbrella covers outfit. Finger-circle: wide-angle horizontal, circle thrown in shot 1, pulled out in shot 2.
- **Detailed steps:**
  1. Choose an occluder that can fully cover the lens (card, umbrella, shirt, hand, drink).
  2. Film shot 1 ending with the cover/swipe; film shot 2 starting with the identical motion reversed/opening.
  3. Split both at the full-cover frame; delete clip 1 tail and clip 2 head.
  4. [standard practice] Match gesture speed; add 2-4 frames of motion blur or a whoosh if the cut is visible.
- **Key settings/values:** Umbrella: 5x zoom top-down. Others: wide-angle/horizontal where stated.
- **Common mistakes / fixes:** Gesture direction/speed mismatch; occluder not fully covering frame leaving a visible cut; background brightness jump.
- **Pro tips:** Over-cover: hold full occlusion for a few frames in both shots to give yourself split room.
- **Practice exercise:** Film one card-swipe transition between two rooms; split on full cover.
- **Agent implementability: High.** Given two clips and the occlusion frame, FFmpeg concat is trivial; detecting the full-cover frame is doable with frame-difference/brightness analysis in OpenCV.
- **Source Reel(s) (9):**
  - #5 Card/passport swipe location reveal — 2026-12-18 · likes n/a · comments 69 · plays n/a · https://www.instagram.com/reel/DhF8BsbxOBm/
  - #12 Umbrella outfit-change match cut — 2026-12-15 · likes 10574 · comments 58 · plays 707678 · https://www.instagram.com/reel/Dg92W7exy69/
  - #18 Finger-circle location reveal — 2026-12-10 · likes 29092 · comments 67 · plays 1425916 · https://www.instagram.com/reel/DgxoAsFxB-O/
  - #30 Boot-throw outfit transition — 2026-11-29 · likes n/a · comments 48 · plays n/a · https://www.instagram.com/reel/DgUikZpSXg8/
  - #51 Upside-down hands location transition — 2026-11-15 · likes 19894 · comments 72 · plays 1543485 · https://www.instagram.com/reel/DfwwhKayXy9/
  - #80 T-shirt-cover outfit-through transition — 2026-10-22 · likes n/a · comments 62 · plays n/a · https://www.instagram.com/reel/DeyrAIvsY1a/
  - #86 Drink photo swipe-up match cut — 2026-10-18 · likes n/a · comments 65 · plays n/a · https://www.instagram.com/reel/DeoeV3qRfBX/
  - #90 Finger-circle city transition — 2026-10-15 · likes 55969 · comments 105 · plays 2749428 · https://www.instagram.com/reel/DehBnWis4a7/
  - #98 Card-swipe car reveal transition — 2026-10-10 · likes 159916 · comments 445 · plays 4120623 · https://www.instagram.com/reel/DeUnkgTMnH_/

### O6. Jump-apex outfit montage — OVERLAP

- **Overlaps existing library:** Kaushal splice transitions + speed ramping. Adds: apex-trim method, lateral offset per outfit, 0.5x wide capture.
- **What it is:** Film straight jumps in successive outfits (each jump offset slightly sideways), trim every clip to just the airborne apex, and chain them so clothes change mid-air while you drift across frame.
- **Viewer effect:** A floating outfit-change montage, each garment appearing at the top of a jump.
- **When to use:** Fashion/ski/outfit showcases.
- **Difficulty:** Easy-Medium
- **Apps/tools (as shown):** CapCut (split, speed), phone wide-angle, as shown.
- **Prerequisites:** Fixed tripod, marked jump spot, outfits pre-staged in change order.
- **What the Reels showed:** Reel shows: wide-angle, jump in outfit 1, change pants jump slightly aside, change top, add jacket; in CapCut split each clip in the air deleting front, split before landing deleting back; speed adjusted (0.7 mentioned for first clip in transcript).
- **Detailed steps:**
  1. Lock tripod; mark the jump spot; plan lateral offsets left-to-right.
  2. Film one clean jump per outfit, same height/effort.
  3. Trim each clip to apex-only (split in air, split before descent).
  4. Chain apexes; [standard practice] keep each apex 0.4-0.7s and match body height across cuts.
- **Key settings/values:** Wide-angle capture; 0.7x speed mentioned. Exact trims not stated.
- **Common mistakes / fixes:** Jump heights differing so body pops up/down between outfits; background objects moving; apex trims including landing anticipation.
- **Pro tips:** Jump to touch a fixed height marker every time for consistent apex.
- **Practice exercise:** Film 4 outfit jumps and chain apexes only.
- **Agent implementability: High.** Apex detection via subject centroid tracking (OpenCV) + FFmpeg trimming/concat. Agent-implementable.
- **Source Reel(s) (1):**
  - #13 Jump-apex outfit montage — 2026-12-14 · likes 10419 · comments 59 · plays 729299 · https://www.instagram.com/reel/Dg7KFksRjkr/

### O7. Lean-out teleport walk-in with custom speed curve — OVERLAP

- **Overlaps existing library:** Kaushal splice transitions + speed ramping/slow motion. Adds: lean-out-of-frame exit/entrance pairing and fast-to-slow curve shape.
- **What it is:** Lean/fall out of frame in shot 1; without moving the phone, walk in closer (ideally with a partner) in shot 2; join at the out-of-frame moment and add a speed curve that starts fast and slows at the end.
- **Viewer effect:** You teleport closer to camera in a smooth slow-motion settle.
- **When to use:** Couple/travel entrances, viewpoint reveals.
- **Difficulty:** Easy
- **Apps/tools (as shown):** CapCut (split, speed curve custom, smooth/better quality), tripod, as shown.
- **Prerequisites:** Locked tripod; second position closer to lens.
- **What the Reels showed:** Reel shows: tripod shot leaning out of frame; second shot walking in from the left closer with partner; split clip 1 when out of frame delete back, split clip 2 before entering delete front; custom curve high/fast at start, slow at end, smoothing on.
- **Detailed steps:**
  1. Lock the tripod; rehearse lean-out direction and walk-in path.
  2. Join at the fully-out / just-entering frames.
  3. Apply custom speed curve: fast entry, decelerating to slow settle; enable smoothing.
  4. [standard practice] Shoot 60fps if available so the slow end stays smooth.
- **Key settings/values:** Curve shape described, numeric points not shown.
- **Common mistakes / fixes:** Tripod bumped between shots; curve slowing too early making entry drag; partner entering at mismatched scale.
- **Pro tips:** Mark both floor positions with tape before filming.
- **Practice exercise:** Film a lean-out/walk-in pair and shape a fast-to-slow curve.
- **Agent implementability: High.** Cut + setpts speed-curve in FFmpeg; agent can apply a preset curve automatically.
- **Source Reel(s) (1):**
  - #15 Lean-out teleport walk-in, speed curve — 2026-12-13 · likes 8179 · comments 51 · plays 1119919 · https://www.instagram.com/reel/Dg4sQLVx4-2/

### O8. Opacity-aligned sudden-stop composite — OVERLAP

- **Overlaps existing library:** Kaushal splice/blend & opacity transitions. Adds: 50% opacity alignment workflow for a moving-to-stopped object.
- **What it is:** Film a car driving past, then the same car stopped mid-frame; overlay the stopped shot at ~50% opacity to align positions, split, restore 100%, and promote to main track so the car appears to stop instantly mid-drive.
- **Viewer effect:** Impossible sudden stop: vehicle freezes in place while the scene continues, driver gets out.
- **When to use:** Car content, product/vehicle reveals, comedy stops.
- **Difficulty:** Medium
- **Apps/tools (as shown):** CapCut (overlay, opacity, split, main track), as shown.
- **Prerequisites:** Locked tripod, same street/framing, car positioned at the alignment point.
- **What the Reels showed:** Reel shows: shot 1 car driving by fast; shot 2 car standing mid-frame (driver may get out); overlay shot 2, opacity ~50 to align, drag under shot 1, split at alignment, opacity back to 100, push to main track.
- **Detailed steps:**
  1. Lock the camera; film the pass, then the stopped position at the chosen frame point.
  2. Overlay stopped clip; lower opacity to ~50% and align car position/scale.
  3. Split both clips at the alignment moment; restore opacity to 100%; join.
  4. [standard practice] Add a subtle brake sound / suspension dip (scale keyframe) to sell the stop.
- **Key settings/values:** Opacity ~50% for alignment, 100% final.
- **Common mistakes / fixes:** Camera moved between shots; car angle/lighting mismatch; alignment a few frames late so car jumps.
- **Pro tips:** Use road markings as alignment references at 50% opacity.
- **Practice exercise:** Composite a sudden stop for any moving object (bike, skateboard).
- **Agent implementability: High.** Alignment via template matching (OpenCV) + FFmpeg overlay/cut. Agent-implementable given locked-off shots.
- **Source Reel(s) (1):**
  - #16 Sudden car-stop opacity composite — 2026-12-12 · likes 20479 · comments 64 · plays 999890 · https://www.instagram.com/reel/Dg2wManR63X/

### O9. Freeze-overlay action composite (motorbike jump) — OVERLAP

- **Overlaps existing library:** Kaushal clone/dual video + masking + speed ramping. Adds: frozen duplicate layer under the action so vehicle enters beneath a slowed jump.
- **What it is:** Film a jump in riding gear and a bike pass at the same spot; freeze-duplicate the bike clip as an overlay under the join and slow the jump with a custom curve so the bike drives under the airborne rider.
- **Viewer effect:** Rider leaps over their own moving motorbike in slow motion.
- **When to use:** Vehicle/sports stunt illusions.
- **Difficulty:** Medium-Hard
- **Apps/tools (as shown):** CapCut (split, duplicate, freeze, overlay, speed curve custom, custom removal mentioned in summary), as shown.
- **Prerequisites:** Same spot/framing for jump and pass; safety planning — never actually jump a moving bike.
- **What the Reels showed:** Reel shows: film jump/turn in full gear; film bike driving by same spot; split jump clip before landing delete back; split bike clip as it passes the point delete front; duplicate bike clip, freeze, overlay under the join; custom speed curve pulled down at the airborne beat.
- **Detailed steps:**
  1. Film jump and pass from identical locked framing.
  2. Trim jump to pre-landing, bike to the pass point.
  3. Duplicate/freeze the bike layer as overlay beneath the join to extend its entry.
  4. Slow the jump with a custom curve dipping at airborne moment.
  5. [standard practice] Mask/feather the overlay edge where layers meet; match shadows.
- **Key settings/values:** Curve dip at airtime; numeric values not shown.
- **Common mistakes / fixes:** Framing mismatch between jump and pass; freeze layer visibly static against moving background; shadow direction inconsistent.
- **Pro tips:** Shoot both plates within minutes for identical light.
- **Practice exercise:** Composite a jump over a passing bicycle using freeze-overlay.
- **Agent implementability: Medium.** Layering/speed in FFmpeg is easy; clean subject separation may need matting (rembg/OpenCV). Agent-feasible with QC.
- **Source Reel(s) (1):**
  - #3 Motorbike jump composite — 2026-12-19 · likes 39848 · comments 88 · plays 1880725 · https://www.instagram.com/reel/DhIPQpbxNF6/

### O10. Horizon text behind subject (keyframed rise + duplicate cutout) — OVERLAP

- **Overlaps existing library:** Kaushal text animation presets + cutout/background change. Adds: text rising from behind horizon/subject as arms raise.
- **What it is:** Place large location text at the horizon, keyframe it rising into the sky as the subject raises their arms, then duplicate the video as overlay and cut out the horizon/subject so text sits behind them.
- **Viewer effect:** Epic travel title emerging from the landscape behind the person.
- **When to use:** Location intros, summit/viewpoint Reels.
- **Difficulty:** Medium
- **Apps/tools (as shown):** CapCut (text, keyframe, duplicate, overlay, cutout), horizontal filming, as shown.
- **Prerequisites:** Horizon shot from behind, arms-raise gesture, bold display font.
- **What the Reels showed:** Reel shows: film horizontally in front of horizon raising arms; add city text, place under horizon, keyframe, scroll to hands-raised and move text to sky; duplicate video layer to overlay under original, keyframe and cut out the horizon so text is behind subject.
- **Detailed steps:**
  1. Film from behind with clear horizon and slow arm raise.
  2. Add large text low at horizon; keyframe start; move up at arm-raise peak; keyframe end.
  3. Duplicate clip to overlay on top; cut out subject/horizon so text layer is occluded correctly.
  4. [standard practice] Match text colour to sky/landscape palette; add slight blur as it rises for depth.
- **Key settings/values:** No numeric settings; orange serif example in summary.
- **Common mistakes / fixes:** Text in front of subject breaking illusion; cutout edge halo; text rise not synced to arms.
- **Pro tips:** Sync text movement to the arm gesture, not to a fixed duration.
- **Practice exercise:** Make a horizon-text intro for any viewpoint clip.
- **Agent implementability: Medium.** Text animation in MoviePy/FFmpeg drawtext with keyframed y; subject matting via rembg. Agent-feasible.
- **Source Reel(s) (1):**
  - #20 Horizon text behind subject — 2026-12-09 · likes 17355 · comments 48 · plays 1172144 · https://www.instagram.com/reel/DguVQOTx0pD/

### O11. Pinch-zoom small-text keyframes (finger gesture) — OVERLAP

- **Overlaps existing library:** Kaushal text animation presets + keyframes & easing. Adds: text scaled between fingers across repeated pinch gestures in Edits app.
- **What it is:** Walk toward camera repeatedly pinching fingers apart; place tiny text on the fingers and keyframe it growing with each pinch.
- **Viewer effect:** A message that zooms out of your fingers, growing with every gesture — highly rewatchable.
- **When to use:** Announcements, quotes, message Reels.
- **Difficulty:** Easy
- **Apps/tools (as shown):** Instagram Edits app (text, keyframe), as shown in 3 near-identical Reels.
- **Prerequisites:** Tripod, walk-in path, 4-5 pinch gestures, short message.
- **What the Reels showed:** Reels show: film walking in doing finger-zoom gesture 4-5 times then smile; add text, extend across track, shrink tiny onto fingers, keyframe; at fingers-spread enlarge and keyframe; repeat per gesture; export.
- **Detailed steps:**
  1. Film 4-5 clear pinch gestures while walking in.
  2. Place text tiny at finger position; keyframe closed state.
  3. At each spread, scale text up and keyframe; repeat.
  4. [standard practice] Ease keyframes and add slight rotation matching hand angle.
- **Key settings/values:** 4-5 gestures; font matched to video (no sizes stated).
- **Common mistakes / fixes:** Text drifting off fingers as hand moves; scaling without repositioning so text centre wanders; message too long to read at final size.
- **Pro tips:** Keyframe position and scale together at both gesture extremes.
- **Practice exercise:** Keyframe a 3-word message across 4 pinches.
- **Agent implementability: High.** Hand-landmark tracking (MediaPipe) + animated text overlay in MoviePy/FFmpeg. Agent-implementable.
- **Source Reel(s) (3):**
  - #57 Pinch-zoom small text — 2026-11-08 · likes 18079 · comments 113 · plays 1466119 · https://www.instagram.com/reel/DffW35rxUSa/
  - #75 Pinch-zoom small text (repost) — 2026-10-26 · likes 11479 · comments 70 · plays 881256 · https://www.instagram.com/reel/De9CGxAsg9l/
  - #97 Pinch-zoom text (repost) — 2026-10-11 · likes 139707 · comments 602 · plays 7146015 · https://www.instagram.com/reel/DeWahNPRUYh/

### O12. Recursive frame-in-frame photo zoom with FPS-lag choppiness — OVERLAP

- **Overlaps existing library:** Kaushal slide/zoom photo movement + reverse & unlink. Adds: nested-photo preparation, zoom into the inset, FPS lag effect.
- **What it is:** Prepare a composite where photo 2 sits small inside photo 1 (and duplicated into the next slot), then keyframe-zoom into the inset, overlay the next prepared frame, add an FPS-lag effect for choppy motion, optionally reverse.
- **Viewer effect:** Infinite-zoom recursion through your own photos with a stuttery lo-fi feel.
- **When to use:** Photo recaps, travel series, portfolio loops.
- **Difficulty:** Medium
- **Apps/tools (as shown):** Crsel (blank post, ratio, duplicate image into slots) + CapCut (keyframe zoom, overlay, FPS lag video effect, reverse), as shown.
- **Prerequisites:** Series of photos that can nest; consistent aspect ratio (4:3 chosen).
- **What the Reels showed:** Reel shows: in Crsel blank post 4:3, place photo 1 in slot 1, photo 2 small on top, duplicate photo 2 into slot 2; in CapCut keyframe at start, zoom into small photo by end; overlay second prepared photo; FPS lag effect; reverse clip.
- **Detailed steps:**
  1. Prepare nested composites for each step (next photo small inside current).
  2. Keyframe zoom from full frame into the inset photo.
  3. Overlay the next composite at the zoom end; repeat.
  4. [Reel] Add FPS lag for choppiness; reverse if the loop reads better backwards.
- **Key settings/values:** 4:3 ratio chosen; FPS lag preset (no values).
- **Common mistakes / fixes:** Inset photo position/scale mismatch causing jump at handover; zoom too fast to register recursion.
- **Pro tips:** Use the exact same inset coordinates in every prepared frame.
- **Practice exercise:** Build a 4-photo recursive zoom loop.
- **Agent implementability: High.** Nested compositing with Pillow + zoompan in FFmpeg; frame-rate reduction for lag. Fully automatable.
- **Source Reel(s) (1):**
  - #23 Recursive frame-in-frame photo zoom — 2026-12-04 · likes 89056 · comments 169 · plays 2253084 · https://www.instagram.com/reel/DghbHBSR8UN/

### O13. Template carousel/recap maker workflow (auto-mined photos, motion/BPM settings) — OVERLAP

- **Overlaps existing library:** Kaushal scrolling-strip/calendar templates + Justin split-screen layouts. Adds: camera-roll auto-mining by month, up-to-50-photo recap templates, motion drift/BPM controls.
- **What it is:** Pick a trend template in a carousel app, let it auto-fill from your camera roll (by month or favourites album), swap photos, adjust motion/speed/background, export carousel or recap video.
- **Viewer effect:** Polished story-style carousels and year recaps in minutes without manual layout.
- **When to use:** Recaps, vacation dumps, collage posts (apple-shape, story grid, split-mood cutout).
- **Difficulty:** Easy
- **Apps/tools (as shown):** Crsel app templates (as shown in ~10 Reels): My 2026 in pictures, My 2026 by month, story-time grid, apple collage, split-mood cutout.
- **Prerequisites:** Curated favourites album; photos/videos from the trip/year.
- **What the Reels showed:** Reels show: create a year album in Photos; open template; import up to 50 photos or let the app auto-search the camera roll per month; reorder/swap; motion settings (drift, speed/BPM, zoom direction; on-screen Motion Drift 110 BPM, Speed 132 BPM in one summary); change background colour; save/export. Story-grid variant accepts videos in slots and duplicated slides.
- **Detailed steps:**
  1. Curate a favourites album first — templates amplify selection quality.
  2. Open the trend template; auto-fill, then swap weak photos manually.
  3. Adjust motion style, speed and background; check text/sticker customisation.
  4. Export; [standard practice] check every slide's crop for cut-off faces.
- **Key settings/values:** Up to 50 photos (recap); BPM/motion values as on screen in one Reel; background colour customisable.
- **Common mistakes / fixes:** Auto-mined photos including screenshots/duplicates; faces cropped by template slots; identical template look to everyone else.
- **Pro tips:** Swap at least the cover photo for a personal hero shot to stand out.
- **Practice exercise:** Build a by-month recap from auto-mined photos, then hand-swap 3 slides.
- **Agent implementability: High.** Template layout, photo selection by date/quality, motion rendering: Pillow + FFmpeg. Agent can generate carousels/recaps end-to-end; taste in photo choice is the limit.
- **Source Reel(s) (9):**
  - #7 2026 recap frame-in-frame template — 2026-12-17 · likes 145 · comments 1 · plays 10122 · https://www.instagram.com/reel/DhDUH_jxybN/
  - #8 2026 by-month recap template — 2026-12-17 · likes n/a · comments 34 · plays n/a · https://www.instagram.com/reel/DhDFsPjR1NR/
  - #21 2026 recap frame-in-frame template (repost) — 2026-12-08 · likes 12886 · comments 152 · plays 709569 · https://www.instagram.com/reel/Dgsf544Rdpg/
  - #27 Freeze subject over moving background carousel — 2026-12-01 · likes 10598 · comments 60 · plays 564310 · https://www.instagram.com/reel/DgZy4Say0z4/
  - #49 Story-style carousel collage template — 2026-11-16 · likes n/a · comments 51 · plays n/a · https://www.instagram.com/reel/DfzHOjgyRA-/
  - #59 Apple-shaped photo collage template — 2026-11-07 · likes n/a · comments 23 · plays n/a · https://www.instagram.com/reel/DfcXIiWscUM/
  - #82 Story-style carousel template (repost) — 2026-10-21 · likes n/a · comments 37 · plays n/a · https://www.instagram.com/reel/DewPjk0sFpy/
  - #87 Freeze-frame video carousel template — 2026-10-17 · likes 81301 · comments 128 · plays 4382200 · https://www.instagram.com/reel/DelqLF1RqBK/
  - #99 Cut-out video/photo collage template — 2026-10-10 · likes n/a · comments 44 · plays n/a · https://www.instagram.com/reel/DeTmPjAss48/

### O14. Freeze subject over moving background plate (paired photo + clean plate) — OVERLAP

- **Overlaps existing library:** Kaushal cutout/background change/stroke. Adds: paired capture method (lean-in photo + background-only video per location) inside a template.
- **What it is:** At each location, lean in and take a still pose photo, then film the busy background alone; the template cuts out your frozen subject and composites it over the moving background across carousel slides.
- **Viewer effect:** You frozen mid-pose while the city moves behind you, slide after slide.
- **When to use:** Travel carousels, busy-street portraits.
- **Difficulty:** Easy-Medium
- **Apps/tools (as shown):** Crsel freeze-video template (auto background removal), phone horizontal, as shown; also the showcase carousel made the same way.
- **Prerequisites:** Busy background; identical framing for photo and background video.
- **What the Reels showed:** Reels show: phone horizontal before busy background, lean in for photo (shot 1), film background moving (shot 2), repeat at many locations; in template, set background video first, then add the photo — app removes background automatically; adjust size/position; share.
- **Detailed steps:**
  1. Lock framing; take the pose photo, then immediately film the empty background.
  2. Repeat per location with the same lean/pose for series consistency.
  3. In template: background video in the back slot, cutout photo in front; adjust scale/position.
  4. [standard practice] Keep subject scale consistent across slides.
- **Key settings/values:** Horizontal capture; template auto-removal (no values).
- **Common mistakes / fixes:** Camera moved between photo and plate; subject shadow missing making cutout float; background too static to notice the effect.
- **Pro tips:** Choose backgrounds with obvious motion: traffic, crowds, water.
- **Practice exercise:** Shoot 3 paired photo/plate locations and build the carousel.
- **Agent implementability: High.** Matting (rembg) + compositing still over video in FFmpeg. Fully agent-implementable.
- **Source Reel(s) (4):**
  - #27 Freeze subject over moving background carousel — 2026-12-01 · likes 10598 · comments 60 · plays 564310 · https://www.instagram.com/reel/DgZy4Say0z4/
  - #28 Freeze-frame Hong Kong carousel — 2026-11-30 · likes 23879 · comments 180 · plays n/a · https://www.instagram.com/p/DgZIwtlESV2/
  - #87 Freeze-frame video carousel template — 2026-10-17 · likes 81301 · comments 128 · plays 4382200 · https://www.instagram.com/reel/DelqLF1RqBK/
  - #99 Cut-out video/photo collage template — 2026-10-10 · likes n/a · comments 44 · plays n/a · https://www.instagram.com/reel/DeTmPjAss48/

### O15. Reverse-action illusion (phone drop / shoe catch / boot throw) — OVERLAP

- **Overlaps existing library:** Kaushal reverse & unlink + speed ramping. Adds: slow-mo wide capture, soft-landing setup, reverse-only-second-clip variant.
- **What it is:** Film the action in reverse logic: drop the phone in outfit 2 and reverse that clip so it flies up into your hand in the new outfit; or throw a shoe away and reverse the whole clip so it flies into your hand.
- **Viewer effect:** Objects defy gravity into your hand; outfit changes on the catch.
- **When to use:** Outfit transitions, sports/Strava gags, product catches.
- **Difficulty:** Easy-Medium
- **Apps/tools (as shown):** Phone slow-mo + 0.5x wide, CapCut split/reverse (as shown).
- **Prerequisites:** Soft landing (jacket/cloth) for phone drop; mirror for outfit variant; rehearsed throw.
- **What the Reels showed:** Reels show: phone-drop — soft cloth before mirror, slow-mo wide, shot 1 drop phone upside down, shot 2 new outfit pose then drop; split both at contact, delete backs, reverse clip 2. Shoe-catch — kneel, remove shoe, throw sideways holding pose, reverse whole clip. Boot variant uses match-cut plus optional custom speed curves.
- **Detailed steps:**
  1. Plan the reversed logic first: film the end state, perform backwards.
  2. Capture slow-mo wide for smooth reversal.
  3. Split at contact/catch frame; reverse the required clip only (or whole clip for shoe).
  4. [standard practice] Hide reversal tells: hair/clothing falling upward — keep clips short.
- **Key settings/values:** Slow-mo + 0.5x wide (phone drop). Speed curves optional (boot).
- **Common mistakes / fixes:** Reversal obvious from hair/liquid physics; contact frame split off by a few frames causing bounce; phone damage without soft landing.
- **Pro tips:** Hold the final pose still for a beat so the reversed catch lands cleanly.
- **Practice exercise:** Film a reverse shoe/book catch in slow-mo.
- **Agent implementability: High.** FFmpeg reverse + trim/concat; agent-automatable given the take.
- **Source Reel(s) (3):**
  - #30 Boot-throw outfit transition — 2026-11-29 · likes n/a · comments 48 · plays n/a · https://www.instagram.com/reel/DgUikZpSXg8/
  - #32 Slow-motion phone-drop outfit change — 2026-11-25 · likes 64733 · comments 139 · plays 3594369 · https://www.instagram.com/reel/DgKbn2FRpt4/
  - #52 Reverse shoe-catch with activity stamp — 2026-11-12 · likes 34434 · comments 133 · plays 2758209 · https://www.instagram.com/reel/Dfpzqlrycmd/

### O16. Colour-flame aura & flash-beat accents — OVERLAP

- **Overlaps existing library:** Kaushal colour/filters/glow + Justin strobe & invert flash. Adds: CapCut Color Flame effect split at action beat, flash-beats preset.
- **What it is:** Split the clip at the action moment and apply a coloured flame aura around the body, or add flash-beat effects on pose transitions.
- **Viewer effect:** Superhero aura on a catch; photobooth flashes on each pose.
- **When to use:** Sports gags, pose/trend edits, music beats.
- **Difficulty:** Easy
- **Apps/tools (as shown):** CapCut video effects (Color Flame, flash beats), as shown.
- **Prerequisites:** Action clip with clear beat; subject separated from background.
- **What the Reels showed:** Reels show: split at shoe flying in, apply Color Flame, adjust colour/intensity; photobooth variant adds flash-beats effect after B&W film filter; multi-jump variant splits tip of jump for white flash (details truncated in transcript).
- **Detailed steps:**
  1. Split at the exact action/beat frame.
  2. Apply effect to the post-beat segment only; tune colour/intensity to outfit/scene.
  3. [standard practice] Keep aura/flash under ~0.5s so it accents rather than obscures.
- **Key settings/values:** Effect names as searched; intensity values not stated.
- **Common mistakes / fixes:** Effect applied to whole clip diluting impact; aura colour clashing with background; flash too frequent (photosensitivity — keep flashes sparse).
- **Pro tips:** Match aura colour to outfit or activity-stamp colour.
- **Practice exercise:** Add a 0.4s aura/flash accent to one action beat.
- **Agent implementability: Medium.** Glow/flash can be approximated in FFmpeg (edge glow, exposure pulse); exact CapCut preset look is GUI-only.
- **Source Reel(s) (3):**
  - #47 Photo-booth poses, manual CapCut method — 2026-11-17 · likes 84994 · comments 126 · plays 2347254 · https://www.instagram.com/reel/Df1qbcpSxzz/
  - #52 Reverse shoe-catch with activity stamp — 2026-11-12 · likes 34434 · comments 133 · plays 2758209 · https://www.instagram.com/reel/Dfpzqlrycmd/
  - #95 Multi-jump flash composite — 2026-10-12 · likes 116967 · comments 142 · plays 3189625 · https://www.instagram.com/reel/DeYx-urM9eu/

### O17. CapCut camera-tracking head lock (workout) — OVERLAP

- **Overlaps existing library:** Justin AI Object Mask tracking + procedural motion. Adds: CapCut custom camera tracking on head, zoom-in, fit adjustment to remove blurry corners.
- **What it is:** Film exercise staying in frame, apply CapCut camera tracking with a custom tracking point/box on your head, zoom in, track, then adjust fit to remove blurry corners — the frame follows your head as if a cameraman is locked on.
- **Viewer effect:** Dynamic tracked workout footage from a static phone.
- **When to use:** Workout/winter-arc videos, dance, movement demos.
- **Difficulty:** Easy
- **Apps/tools (as shown):** CapCut camera tracking (custom), as shown. Top tutorial by likes in this set (230k).
- **Prerequisites:** Static wide shot, subject stays in frame, head visible throughout.
- **What the Reels showed:** Reel shows: film jumping/exercise in frame; in CapCut select clip, camera tracking, custom, zoom in, place tracking point over head adjusting the box, track; adjust fit to remove blurry corners (transcript truncated at final step).
- **Detailed steps:**
  1. Film wide with headroom; stay in frame.
  2. Apply camera tracking > custom; zoom in; box the head tightly; track.
  3. Adjust fit/crop to remove blurry corners from stabilisation.
  4. [standard practice] Export and check tracking doesn't drift during fast reps.
- **Key settings/values:** Zoom amount not stated.
- **Common mistakes / fixes:** Tracking box too loose drifting to background; zooming so far corners blur; head leaving frame.
- **Pro tips:** Box the head plus shoulders for a more stable track target.
- **Practice exercise:** Track one exercise clip head-locked and compare with static version.
- **Agent implementability: High.** Head/face tracking (MediaPipe/OpenCV) + crop-window following with smoothing in FFmpeg. Agent-implementable; this is a flagship automatable skill.
- **Source Reel(s) (1):**
  - #76 CapCut camera-tracking workout — 2026-10-25 · likes 230276 · comments 257 · plays 8895456 · https://www.instagram.com/reel/De6rxk_MpIQ/

### O18. Multi-clone jump flash composite — OVERLAP

- **Overlaps existing library:** Kaushal clone/dual video + Justin strobe flash. Adds: background plate + multiple slowed cutout jumps positioned across frame.
- **What it is:** Film the empty background, then many jump variations without moving the camera; slow each jump, remove backgrounds, overlay them all at different positions over the plate, add white flash accents.
- **Viewer effect:** Several copies of you frozen mid-jump across a landscape, flashing in.
- **When to use:** Travel/scenic portraits, group-effect solos.
- **Difficulty:** Medium
- **Apps/tools (as shown):** CapCut (speed, auto removal, overlay, split for flash), horizontal filming, as shown.
- **Prerequisites:** Locked tripod, empty plate first, consistent light.
- **What the Reels showed:** Reel shows: horizontal phone in scenery, film background, then jumps centre and variations without moving camera; slow first jump to ~0.4, auto-remove background; repeat per jump, overlay under background track order as described, position creatively; split tip of a jump for white flash (transcript truncated).
- **Detailed steps:**
  1. Film clean plate, then each jump variation from locked tripod.
  2. Slow jumps (~0.4x), remove backgrounds, overlay at varied positions/scales.
  3. Stagger entrances; add brief white flash on entry.
  4. [standard practice] Add soft contact shadows under clones to ground them.
- **Key settings/values:** ~0.4x speed on jumps.
- **Common mistakes / fixes:** Clones overlapping unnaturally; cutout edges against sky; inconsistent clone scale vs position depth.
- **Pro tips:** Vary clone size with vertical position to fake depth.
- **Practice exercise:** Composite 4 jump clones over one plate.
- **Agent implementability: High.** Matting + multi-overlay in FFmpeg/MoviePy; agent-automatable.
- **Source Reel(s) (1):**
  - #95 Multi-jump flash composite — 2026-10-12 · likes 116967 · comments 142 · plays 3189625 · https://www.instagram.com/reel/DeYx-urM9eu/

### O19. Animated sticker depth layering (goldfish photo) — OVERLAP

- **Overlaps existing library:** Kaushal cutout/background change + keyframes. Adds: sticker paths keyframed front/behind subject via layer order.
- **What it is:** Duplicate a photo, cut out the subject, add animated stickers (goldfish) as overlays, keyframe each sticker's path across frame, and order layers so some pass behind and some in front of the subject.
- **Viewer effect:** A still photo comes alive: fish swim around and behind you.
- **When to use:** Creative portraits, travel photos, seasonal stickers.
- **Difficulty:** Easy-Medium
- **Apps/tools (as shown):** CapCut (duplicate, overlay, auto removal, stickers, keyframes, layers), phone self-timer + AE/AF lock, as shown.
- **Prerequisites:** Sharp portrait photo; sticker set matching scene.
- **What the Reels showed:** Reel shows: self-timer photo with focus lock; duplicate, overlay under original, auto-remove background on duplicate; add goldfish stickers as overlays; drag fish along timeline creating keyframes for swim paths; use layers to set front/behind; export 1080p.
- **Detailed steps:**
  1. Take the portrait; duplicate and cut out the subject layer.
  2. Add stickers between background and subject layers for behind-pass, above for front-pass.
  3. Keyframe each sticker's path with varied timing/speed.
  4. [standard practice] Flip stickers to face travel direction; ease path ends.
- **Key settings/values:** 1080p export; sticker counts/paths not stated.
- **Common mistakes / fixes:** All stickers on one layer (no depth); uniform speeds looking mechanical; sticker style clashing with photo.
- **Pro tips:** Vary sticker size/speed/blur by layer for depth.
- **Practice exercise:** Animate 5 stickers around a portrait, 2 behind, 3 in front.
- **Agent implementability: High.** Pillow/MoviePy compositing with keyframed paths; matting via rembg. Agent-automatable with supplied sticker assets.
- **Source Reel(s) (1):**
  - #93 Animated goldfish sticker depth photo — 2026-10-13 · likes n/a · comments 38 · plays n/a · https://www.instagram.com/reel/DebYcTrMjXb/

### O20. Through-glasses ellipse-mask AI insert — OVERLAP

- **Overlaps existing library:** Kaushal masking & feathered reveals + AI generation. Adds: glasses-drop filming, ellipse mask fitted to lens, AI animal animation inside lens only.
- **What it is:** Film dropping one glasses lens over the camera in everyday scenes; screenshot the scene, generate a small animated character in it with AI, then mask the generated clip with an ellipse so the character is visible only through the lens.
- **Viewer effect:** A hand-drawn-style animal lives inside your coffee/scene, revealed only through the glasses.
- **When to use:** Artistic travel/cafe content, cute character inserts.
- **Difficulty:** Medium-Hard
- **Apps/tools (as shown):** Artlist AI (Seedance 2.5, 5s), Instagram Edits overlay + ellipse mask (as shown; transcript truncated at mask step, narrative confirms ellipse mask). Prompt comment-gated.
- **Prerequisites:** Glasses, still-life scenes, steady hand for lens drop.
- **What the Reels showed:** Reel shows: film glasses frame dropping over camera in scenes (coffee, building, trees); screenshot first frame per scene; Artlist Seedance 2.5, 5s, upload screenshot, gated prompt adjusted for animal (dolphin in coffee); in Edits overlay generated clip, ellipse-mask to lens area, align.
- **Detailed steps:**
  1. Film the lens-drop with the scene static behind it.
  2. Screenshot the clean scene; generate the character animation from it.
  3. Overlay generated clip; ellipse-mask to the lens; align/scale to scene.
  4. [standard practice] Feather the ellipse edge slightly; track mask if glasses move.
- **Key settings/values:** Seedance 2.5, 5s duration (one summary says 6s/9:16 — treat as approximate).
- **Common mistakes / fixes:** Mask ellipse not matching lens shape/angle; generated scene shifting perspective vs real scene; character too large for lens.
- **Pro tips:** Keep character motion slow/minimal (prompt specifies idle motion) so alignment holds.
- **Practice exercise:** Make one through-glasses insert for a coffee scene.
- **Agent implementability: Medium.** Masking/compositing in FFmpeg/OpenCV is automatable; character animation needs generation API.
- **Source Reel(s) (1):**
  - #63 Through-glasses AI animal insert — 2026-11-05 · likes n/a · comments 1020 · plays n/a · https://www.instagram.com/reel/DfXTbu1MWO-/

### O21. Phone-screen playlist wall composite (UI capture + chroma/mask + red grade) — OVERLAP

- **Overlaps existing library:** Kaushal chroma key + colour/curves + masking. Adds: green-background screen-recording capture method for phone UI.
- **What it is:** Film yourself against a white wall tapping your phone; screen-record Control Centre/playlist against a green background; composite the UI floating behind you with mask/chroma, grade the scene red via curves, add black-flash transitions.
- **Viewer effect:** A glowing music-player interface hovers behind you in a red-lit room.
- **When to use:** Music/playlist Reels, aesthetic edits.
- **Difficulty:** Medium
- **Apps/tools (as shown):** CapCut (adjust graphs/curves, overlay, rectangle mask + feather, black flash), phone screen recording, as shown.
- **Prerequisites:** White wall, chair, phone with green background set for UI capture.
- **What the Reels showed:** Reel shows: chair against white wall, tap phone case, lean head back; set phone background green, screen-record volume/brightness/DND and playlist shuffle; in CapCut grade subject clip red by boosting reds in graphs; overlay screen recording with rectangle mask, feather pulled; black-flash transition; export. Narrative also mentions chroma key for the green.
- **Detailed steps:**
  1. Film subject plate against plain wall with a head-back beat.
  2. Screen-record UI against green/plain background, slow deliberate gestures.
  3. Composite UI behind/around subject with rectangle mask + feather (chroma if needed).
  4. Grade subject clip (red curves); add black-flash on UI changes.
  5. [standard practice] Lower UI opacity slightly so it feels projected, not pasted.
- **Key settings/values:** Mask feather and curve values not stated.
- **Common mistakes / fixes:** UI rectangle edges visible; grade making skin unreadable; UI gestures too fast to read.
- **Pro tips:** Record UI gestures slower than natural; speed up in edit if needed.
- **Practice exercise:** Composite one playlist UI behind a seated subject with a colour grade.
- **Agent implementability: Medium.** Compositing/grade in FFmpeg is automatable; capturing authentic phone UI is a human/device step.
- **Source Reel(s) (1):**
  - #73 Phone-screen playlist wall composite — 2026-10-27 · likes 39781 · comments 153 · plays 1557990 · https://www.instagram.com/reel/De_dzK1R8Jh/

### O22. Product cutout pre-echo grab — OVERLAP

- **Overlaps existing library:** Kaushal cutout/background change. Adds: cutout photo of the item overlaid before the grab so it appears to fly into the hand.
- **What it is:** Film walking in and grabbing at empty air, hold the hand still while the item is placed in it, finish the grab; delete the placement interval and overlay a background-removed photo of the item aligned to the real item, extended back to the clip start.
- **Viewer effect:** The product materialises/flies into your hand before you grab it.
- **When to use:** Product/drink promos, UGC ads.
- **Difficulty:** Medium
- **Apps/tools (as shown):** CapCut (split/delete middle, overlay photo, auto removal), as shown; explicitly no AI.
- **Prerequisites:** Tripod, item photo from same angle, steady hand hold.
- **What the Reels showed:** Reel shows: film walk/grab, freeze hand, place item, finish grab; photograph item same angle; split at hand-raise and at grab, delete middle; overlay item photo, auto-remove background, align onto real item, extend to clip beginning, trim to split; export.
- **Detailed steps:**
  1. Film the grab with a deliberate still-hand hold for placement.
  2. Photograph the item from the identical angle/distance.
  3. Delete the placement interval; overlay cutout aligned to the real item, extended to start.
  4. [standard practice] Keyframe cutout scale/position if hand moves slightly.
- **Key settings/values:** No numeric settings shown.
- **Common mistakes / fixes:** Cutout angle/lighting mismatch vs real item; hand movement during hold; cutout edge halo.
- **Pro tips:** Take the item photo without moving the tripod, immediately after the take.
- **Practice exercise:** Make one product pre-echo grab for a bottle/book.
- **Agent implementability: High.** Matting + overlay alignment (template matching) in OpenCV/FFmpeg. Agent-implementable.
- **Source Reel(s) (1):**
  - #65 Drink-grab cutout pre-echo — 2026-11-03 · likes 16632 · comments 163 · plays 1275705 · https://www.instagram.com/reel/DfSOxBZsgQp/

### O23. Drop-scroll split-mask reveal (gallery scroll to real falling items) — OVERLAP

- **Overlaps existing library:** Kaushal masking & feathered reveals + cutout. Adds: repeated split-mask-invert procedure per falling item in Edits app.
- **What it is:** Film scrolling item photos in your gallery holding the phone over a line; film dropping the real items from above that line in the same order; composite with cutout + split mask inverted per item so photos become falling real objects.
- **Viewer effect:** Books/cosmetics/sneakers drop out of your phone gallery into reality.
- **When to use:** UGC product, book/music recommendations.
- **Difficulty:** Hard
- **Apps/tools (as shown):** Instagram Edits app (overlay, duplicate, cutout auto, mask split, invert), as shown; transcript truncated mid-procedure.
- **Prerequisites:** Items photographed in gallery order; matched drop line/height.
- **What the Reels showed:** Reel shows: photograph items; film gallery scroll over a line; film dropping real items from roughly that line in same order; in Edits overlay/duplicate scroll clip, cutout auto, split mask, invert; repeat cutout/mask/invert steps as each item falls (full sequence truncated in transcript).
- **Detailed steps:**
  1. Photograph items in drop order; film scroll with phone held over a fixed line.
  2. Film drops from the same line/height, same order and spacing.
  3. Composite per item: duplicate, auto-cutout, split mask, invert, timed to each fall.
  4. [standard practice] Add drop shadows/sound thuds on landing.
- **Key settings/values:** No numeric settings; procedure partially truncated in evidence — flag as incomplete.
- **Common mistakes / fixes:** Drop order/line mismatch; mask inversion applied to wrong layer; items falling at different speeds than scroll.
- **Pro tips:** Rehearse drops with soft items; mark the line on the wall/floor.
- **Practice exercise:** Drop-scroll 3 books from gallery to desk.
- **Agent implementability: Medium.** Compositing logic is automatable in MoviePy/OpenCV, but per-item timing/mask alignment needs careful QC; evidence for exact steps is partial.
- **Source Reel(s) (1):**
  - #68 Drop-scroll gallery-to-real items — 2026-10-31 · likes n/a · comments 130 · plays n/a · https://www.instagram.com/reel/DfKCtxQR3Jt/

### O24. Pose-swipe sports montage (anime keeper) — OVERLAP

- **Overlaps existing library:** Kaushal beat-sync rapid montage + splice transitions. Adds: camera follows ball, swipe-in cuts landing on held poses.
- **What it is:** Film a kick and follow the ball with the camera; film keeper poses with swipe-in camera moves landing on each held pose; split mid-movement as the ball flies by and chain pose shots.
- **Viewer effect:** Real-life anime football: ball flies, keeper appears in impossible poses.
- **When to use:** Sports comedy, football/keeper content.
- **Difficulty:** Medium
- **Apps/tools (as shown):** CapCut split mid-movement (as shown; transcript truncated).
- **Prerequisites:** Two players, open space, exaggerated poses held still.
- **What the Reels showed:** Reel shows: player 1 kicks toward goal, camera follows ball; player 2 keeper poses filmed swiping in from left landing on pose; repeat with different poses; in CapCut split when ball flies by, mid-movement, delete back (rest truncated).
- **Detailed steps:**
  1. Film the kick with a fast pan following the ball.
  2. Film each pose with a swipe-in move ending locked on the held pose.
  3. Cut on the ball-pass / mid-swipe frames to chain poses.
  4. [standard practice] Hold each pose 0.5-1s with a zoom punch or shake for anime impact.
- **Key settings/values:** No numeric settings shown.
- **Common mistakes / fixes:** Pose not held still (motion blur); swipe direction inconsistent; ball-pass cut mistimed.
- **Pro tips:** Exaggerate poses and hold them longer than feels natural.
- **Practice exercise:** Chain 4 keeper poses after one kick.
- **Agent implementability: Medium.** Cutting is FFmpeg-trivial; pose/apex detection and comedic timing need human judgement.
- **Source Reel(s) (1):**
  - #54 Anime keeper pose-swipe football montage — 2026-11-10 · likes n/a · comments 75 · plays n/a · https://www.instagram.com/reel/Dflln-hsED3/

### O25. Isekai anime/comic template transformation (photos into animated story) — OVERLAP

- **Overlaps existing library:** Kaushal AI replacement/generation. Adds: Higgsfield Isekai feature, community template, reference-animation + character photo inputs.
- **What it is:** Upload photos of people/pets (and optionally a reference animation) to an anime-template tool that re-renders them as characters in a trending anime squad/comic story.
- **Viewer effect:** Family dinner becomes an anime squad intro; you and your partner become comic-story characters.
- **When to use:** Family/group content, comic-story trends.
- **Difficulty:** Easy
- **Apps/tools (as shown):** Higgsfield Isekai (community templates; Animated memories), as shown.
- **Prerequisites:** Clear photos of each person/pet; reference clip for comic variant.
- **What the Reels showed:** Reels show: select Isekai, community template, add family photos one by one (works best), generate; comic variant uploads original reference animation plus self/partner photos, generate.
- **Detailed steps:**
  1. Choose template matching your group size.
  2. Add one clear photo per character, in order.
  3. Generate; check likeness per character, re-roll if one face drifts.
  4. [standard practice] Get consent from everyone depicted.
- **Key settings/values:** No numeric settings shown.
- **Common mistakes / fixes:** Group photos instead of individual photos confusing characters; likeness drift; template rights/consent issues.
- **Pro tips:** Individual, front-facing, well-lit photos per character.
- **Practice exercise:** Transform a 3-person group into an anime squad still/clip.
- **Agent implementability: Medium.** Needs the template/generation service API; agent can prepare inputs and QC outputs.
- **Source Reel(s) (2):**
  - #6 AI anime squad from family photos — 2026-12-17 · likes 74601 · comments 340 · plays 1821309 · https://www.instagram.com/reel/DhDkISMx9DC/
  - #19 AI comic-story character insert — 2026-12-10 · likes n/a · comments 74 · plays n/a · https://www.instagram.com/reel/Dgw-pwwxXAe/
