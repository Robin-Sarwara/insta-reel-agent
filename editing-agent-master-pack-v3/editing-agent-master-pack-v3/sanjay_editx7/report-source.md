# @sanjay_editx7 — distinct editing skills (latest 100 Reels, 2026-08-21 to 2026-12-21)

Method: 100 latest public posts/Reels fetched via instagram-cli (POST,REEL filter, 2 pages of 50; story highlights and one tagged post by another account excluded). media-understanding retrieved for all 100 in batches of 10. 99/100 have narrative + on-screen text; 1 (2026-10-28 Cross Blur) returned empty understanding and is classified from caption only. Only 4/100 have transcripts, all song lyrics — teaching is visual screen-recording, no spoken instruction. Summaries are own-words; [standard practice] marks additions not shown in Reels. No app attribution beyond CapCut-style UI evidence (captions hashtag other apps, not evidenced per-Reel).

**35 skill groups: 10 NEW, 25 OVERLAP** vs existing 42-group library. All 100 posts classified tutorial; 0 showcase, 0 other.

## 1. Infinite-echo motion trail — NEW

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

## 2. Cutout flash reveal — OVERLAP

- **Overlap with:** cutout/background change/stroke; strobe & invert flash
- **What it is:** Isolate the subject with auto background removal, layer it over the original, then flash/jitter it in so the subject pops before the scene resolves.
- **Viewer effect:** Bright subject-first reveal; viewer eye locks on person/vehicle instantly.
- **When to use:** Outfit/vehicle reveal, first beat of a montage, thumbnail-like opening frame.
- **Difficulty:** Easy–Medium
- **Apps/tools:** CapCut Remove BG / Auto removal, Animations, Effects search 'flash'/'jitter'
- **Prerequisites:** Clip where subject is separable from background; duplicate layer.
- **What the Reels showed:** Reels show: duplicate clip, Remove BG auto-removal, layer cutout over base; variants use Flash animations (Flash Shake/Burst/Focus), 'Jammed Shut' + 'Jitter Flash', or a horizontal mask with a 0.3s In animation.

**Detailed steps:**
1. Duplicate the clip; put copy as overlay aligned frame-accurately.
2. Remove BG > Auto removal on overlay; clean edges with customized cutout if hair/wheel spokes fail.
3. Trim overlay to the reveal window (about 0.3–0.8s).
4. Apply flash/jitter animation or effect to overlay only; keep base clip clean underneath.
5. Scale overlay 105–120% for the pop, easing back to 100% [standard practice].
6. Check one frame before/after flash for double edges.

- **Key settings/values:** Reel: 0.3s In animation in one variant; effect names above. [standard practice] flash peak 2–4 frames, not longer.
- **Common mistakes/fixes:** Misaligned overlay causing ghosting; flash so long it reads as a white frame; auto-removal eating mirrors/hair.
- **Pro tips:** Darken base clip slightly during flash so cutout separation reads even on small screens.
- **Practice exercise:** Make the same reveal at 0.2s, 0.3s and 0.5s; pick the shortest that still registers.
- **Agent implementability:** High — subject matting (rembg/MediaPipe/OpenCV grabCut) + Pillow/MoviePy alpha composite + brightness flash envelope; FFmpeg overlay + eq brightness keyframes.

**Source Reel(s):**
- 2026-12-19 · Flash Cutout Transition Tutorial · 23 likes, 0 comments, 4,027 plays · https://www.instagram.com/reel/DhIqEtCRlan/
- 2026-10-23 · Cutout Flash Transition Tutorial · 74 likes, 0 comments, 7,510 plays · https://www.instagram.com/reel/De131ZuRAKf/
- 2026-09-14 · Flash Cutout Transition Tutorial · 169 likes, 1 comments, 14,797 plays · https://www.instagram.com/reel/DdRY-pQh93x/

## 3. Shake / flicker / jitter transition system — OVERLAP

- **Overlap with:** keyframes & easing graphs; procedural transition library; procedural motion (Wiggle)
- **What it is:** The profile's core recipe: split/duplicate a 1–3s clip, add a graph curve, then stack CapCut Shake/Vertical Flicker/Jitter effects at tuned Speed/Intensity, often with a blur layer.
- **Viewer effect:** Aggressive rhythmic judder on the beat; still photos feel like video.
- **When to use:** Car/bike photo edits, pose changes, beat-sync montage accents. This is the dominant house style (18 of 100 captions name shake).
- **Difficulty:** Easy (preset) / Medium (tuning)
- **Apps/tools:** CapCut Effects search: shake, vertical flicker, jitter, cross flash, bad TV; Graphs Flow/Ease In
- **Prerequisites:** Two poses/photos or one clip split at the beat; headroom to crop after shaking.
- **What the Reels showed:** Reels show repeated pattern with concrete values: Shake Speed 100/Intensity 14–16 (vertical/zoom variants), Speed 50/Intensity 57 (glitchfy), Intensity 72 (bounce), Speed 17/Intensity 16 (inverted flash, cross-ref), vertical blur at full intensity on second layer, Ease In/Flow graphs, duplicate+Replace+Blur layer for smooth shake. Titles vary (vibration, wavy, cross, soft, aggressive, flicker, bounce) but method is the same stack with different preset/values — merged here.

**Detailed steps:**
1. Split clip at beat/pose change; duplicate if a blur layer is needed.
2. Apply graph first: Ease In or Flow 1–3 so motion accelerates into the shake.
3. Effects > search 'shake'; apply to the transition segment only.
4. Tune: start Speed 80–100, Intensity 12–20 for clean shake; raise Intensity to 50–72 only for glitch/bounce variants.
5. Add Vertical Flicker/Jitter/Cross Flash as second effect at lower strength; add blur layer underneath if edges tear.
6. Scale clip to 105–110% to hide shaken borders [standard practice]; preview at full speed, not scrubbing.

- **Key settings/values:** Reel values: Speed/Intensity pairs 100/14, 100/16, 50/57, 17/16; Intensity 72; vertical blur full. [standard practice] shake duration 0.25–0.5s per accent.
- **Common mistakes/fixes:** Shaking the whole clip instead of the accent; intensity so high subject is unreadable; black borders appearing; shake off-beat.
- **Pro tips:** Alternate a hard shake with a soft/blur shake so the montage breathes; copy the same graph to every clip for consistency (explicitly taught in velocity Reels).
- **Practice exercise:** One photo, four accents: clean (100/14), bounce (Intensity 72), glitch (50/57), soft (blur+jitter). Label which suits car vs portrait.
- **Agent implementability:** High — OpenCV/MoviePy: per-frame affine translation/rotation from a decaying noise envelope synced to beat times; vertical flicker = alternating y-offset + brightness; FFmpeg crop with animated x/y expressions.

**Source Reel(s):**
- 2026-12-18 · Vertical Flicker Effects Tutorial · 82 likes, 0 comments, 5,156 plays · https://www.instagram.com/reel/DhGAYsVRn74/
- 2026-12-04 · Vibration Shake Transition Tutorial · 33 likes, 0 comments, 6,646 plays · https://www.instagram.com/reel/Dgh9ikcyMMN/
- 2026-12-01 · Vertical Flicker Effects Tutorial · 91 likes, 0 comments, 7,197 plays · https://www.instagram.com/reel/DgaTO2DxLzM/
- 2026-11-19 · Vertical Shake Transition Tutorial · 4,369 likes, 7 comments, 194,376 plays · https://www.instagram.com/reel/Df7c8c5h67_/
- 2026-11-10 · Smoth Shake Transition Tutorial · 285 likes, 0 comments, 15,339 plays · https://www.instagram.com/reel/DfkKCqCh2RS/
- 2026-11-07 · Bounce Shake Transition Tutorial · 40 likes, 1 comments, 8,474 plays · https://www.instagram.com/reel/DfckTbSR04x/
- 2026-10-25 · Zoom Shake Transition Tutorial · 2,055 likes, 5 comments, 68,354 plays · https://www.instagram.com/reel/De63of9h1Jx/
- 2026-10-14 · Aggressive Shake Tutorial · 52 likes, 0 comments, 4,612 plays · https://www.instagram.com/reel/DeeklZGhFqR/
- 2026-10-09 · Negative Shake Transition Tutorial · 115 likes, 2 comments, 6,745 plays · https://www.instagram.com/reel/DeRwBT8h1Ot/
- 2026-10-07 · Wavy Shake Transition Tutorial · 252 likes, 0 comments, 10,984 plays · https://www.instagram.com/reel/DeMmGcchYg_/
- 2026-10-05 · Tracking Move Effects Tutorial · 294 likes, 2 comments, 13,007 plays · https://www.instagram.com/reel/DeHSo1II3y1/
- 2026-10-02 · Glitchfy Effects Tutorial · 91 likes, 1 comments, 6,908 plays · https://www.instagram.com/reel/Dd_rlrnBUhc/
- 2026-09-15 · Flicker Shake Transition Tutorial · 274 likes, 0 comments, 14,390 plays · https://www.instagram.com/reel/DdUAehdRXDj/
- 2026-09-13 · Soft Shake Transition Tutorial · 284 likes, 1 comments, 12,849 plays · https://www.instagram.com/reel/DdOtj-iB41b/
- 2026-09-06 · Bounce Shake Transition Tutorial · 355 likes, 0 comments, 15,366 plays · https://www.instagram.com/reel/Dc8xM_Hh10D/
- 2026-09-03 · Cross Shake Transition Tutorial · 115 likes, 0 comments, 8,430 plays · https://www.instagram.com/reel/Dc1GbtshEaS/

## 4. Localized detail isolation & enhancement (logo / wheel) — NEW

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

## 5. Clone / duplicate subject & flipped hover — OVERLAP

- **Overlap with:** clone/dual video; cutout
- **What it is:** Cut out the subject and place a second copy beside it (clone) or rotated 180° above it (hovering mirror twin).
- **Viewer effect:** Surreal doubling; instantly signals 'edit' skill and stops scroll.
- **When to use:** Bike/car showcase, symmetrical compositions, loopable endings.
- **Difficulty:** Medium
- **Apps/tools:** CapCut duplicate, customized cutout brush erase, overlay transform/rotate
- **Prerequisites:** Photo/clip with space beside/above subject for the copy; clean subject edges.
- **What the Reels showed:** Reels show: duplicate bike photo, brush-erase one bike from top layer, position remaining bike over original for side-by-side clone; and duplicate car, Remove BG, rotate cutout 180°, place directly above original, trim about 0.5s, loop.

**Detailed steps:**
1. Duplicate clip; cut out subject on top layer (auto or brush).
2. For clone: move copy sideways, match scale/perspective and ground contact shadow [standard practice: add soft dark ellipse].
3. For hover: rotate copy 180°, align roof-to-roof, leave a small gap.
4. Trim to a short loop (about 0.5s shown for hover) or hold 1–2s for clone.
5. Match colour/brightness of both copies exactly.

- **Key settings/values:** Reel: 180° rotation, ~0.5s hover segment. [standard practice] clone offset = one subject width + 5% gap.
- **Common mistakes/fixes:** Floating copy with no shadow; scale mismatch breaking perspective; cutout edge halo.
- **Pro tips:** Flip the clone horizontally as well for a mirror pair; keep background identical so only subject doubles.
- **Practice exercise:** Clone a parked bike, then make the flipped-hover version from the same frame.
- **Agent implementability:** High — matting + Pillow/MoviePy affine transform (translate/rotate 180) + alpha composite; shadow synthesis with blurred mask.

**Source Reel(s):**
- 2026-12-14 · Cutout Clone Transition Tutorial · 142 likes, 0 comments, 7,402 plays · https://www.instagram.com/reel/Dg7yD75RUi-/
- 2026-11-29 · Flip Cutout Transition Tutorial · 43 likes, 0 comments, 5,201 plays · https://www.instagram.com/reel/DgVJrhLR7if/

## 6. Shutter / Polaroid & slide-frame overlays — OVERLAP

- **Overlap with:** movie carousel/curved panels; split-screen & rounded-border layouts
- **What it is:** Layer instant-photo/shutter frame effects over footage so the scene appears as sliding printed frames, often with a whoosh.
- **Viewer effect:** Nostalgic scrapbook motion; multiple moments visible at once.
- **When to use:** Travel/car beach shots, memory montages, photo-to-video conversions.
- **Difficulty:** Easy–Medium
- **Apps/tools:** CapCut Pro effects 'Shutter View', Effects search 'pulse drift', Audio sound effects
- **Prerequisites:** 2–3 related photos/clips; main clip about 2.5s.
- **What the Reels showed:** Reels show: preview with Polaroid-style overlays on beach car shot, clip trimmed ~2.5s, Flow 2 graph, Pro library 'Shutter View'; slide variant applies 'Pulse Drift' then adds a whoosh/click sound effect.

**Detailed steps:**
1. Pick a hero frame; trim main clip to about 2.5s.
2. Apply Flow 2 graph for gentle push-in.
3. Effects > Pro > Shutter View (or search 'pulse drift' for slide variant); adjust so frames do not cover subject face/logo.
4. Add whoosh/click SFX aligned to frame slide (see SFX skill).
5. Hold final composed frame 0.5s.

- **Key settings/values:** Reel: ~2.5s clip, Flow 2. [standard practice] frame border 3–5% of width, slight rotation ±3°.
- **Common mistakes/fixes:** Frames covering the subject; too many frames competing; SFX late by a few frames.
- **Pro tips:** Use frames of the same location at different angles for a mini-story.
- **Practice exercise:** Turn three phone photos into a shutter-frame Reel with one whoosh per frame.
- **Agent implementability:** High — Pillow: white-border polaroid cards with rotation/shadow, MoviePy slide-in with easing; FFmpeg overlay animated positions.

**Source Reel(s):**
- 2026-12-13 · Sutter Frames Effects Tutorial · 70 likes, 0 comments, 6,935 plays · https://www.instagram.com/reel/Dg5NKByRrHj/
- 2026-12-10 · Slides Frames Transition Tutorial · 91 likes, 0 comments, 6,178 plays · https://www.instagram.com/reel/DgxZW66RhMS/

## 7. Inverted / line-art / BG-projection background treatment — OVERLAP

- **Overlap with:** strobe & invert flash; double-exposure silhouette; cutout
- **What it is:** Keep the subject normal (or outlined) while the background becomes line-art, inverted, black-and-white projection or glowing night version of itself.
- **Viewer effect:** Graphic poster look; subject separates violently from environment.
- **When to use:** Portrait/bike/car hero shots where background is ordinary.
- **Difficulty:** Medium
- **Apps/tools:** CapCut Remove BG auto removal, Photo/Body effects: Line-art Twist, BG Projection, Scene Tree; Graphs Flow 2
- **Prerequisites:** Subject separable; duplicate layer; about 1–3s clip.
- **What the Reels showed:** Reels show: duplicate 1s clip, auto-remove subject on top layer, apply Line-art Twist for white neon outline on dark bg; BG Projection gives colour subject over B/W version on black; 'depth' variant trims 3s, Flow 2 keyframes, search 'oblique', apply Scene Tree for inverted glowing night look (title says depth, evidence is inverted-effect, not true depth mapping).

**Detailed steps:**
1. Duplicate clip; auto-remove background on top layer to get clean subject.
2. Apply chosen effect to bottom/background layer (or body effect as shown) — line-art, BG projection or inverted scene.
3. Re-align subject; add Flow 2 push-in keyframes.
4. Tune effect so background detail is graphic, not noisy; darken background 20–40% [standard practice].
5. Check subject edges against bright background areas.

- **Key settings/values:** Reel: 1s and 3s clips, Flow 2. [standard practice] background saturation 0 for projection, subject saturation +10.
- **Common mistakes/fixes:** Effect applied to whole frame including subject unintentionally; outline eating hair/tyres; background brighter than subject.
- **Pro tips:** Freeze subject pose while background effect animates for poster feel.
- **Practice exercise:** Same portrait three ways: line-art bg, B/W projection, inverted night.
- **Agent implementability:** High — matting + OpenCV edge detection/invert/desaturate on background layer, composite subject; line-art = Canny edges dilated + glow.

**Source Reel(s):**
- 2026-12-11 · Inverted Background Effects Tutorial · 44 likes, 1 comments, 5,249 plays · https://www.instagram.com/reel/Dg0A3olxgfQ/
- 2026-10-30 · Bg Projection Effects Tutorial · 45 likes, 0 comments, 5,787 plays · https://www.instagram.com/reel/DfHsexDhdkS/
- 2026-10-15 · Depth Effects Tutorial · 132 likes, 2 comments, 7,842 plays · https://www.instagram.com/reel/DehSiUVBLxV/

## 8. Smooth zoom / slide with graph easing + blur — OVERLAP

- **Overlap with:** slide/zoom photo movement; keyframes & easing graphs; focus blur
- **What it is:** Pinch/keyframe a zoom or slide between two framings and shape it with Flow/Ease graphs, optionally keyframing oblique/blur from max to zero.
- **Viewer effect:** Buttery camera move from a still photo; premium slow reveal.
- **When to use:** Car/bike photos, outfit reveals, any still-to-video conversion. Repeated many times — a house staple.
- **Difficulty:** Easy–Medium
- **Apps/tools:** CapCut Graphs Flow 2/Ease In/Linear, Animations Combo Pendulum, Effects search 'blur'/'oblique blur'
- **Prerequisites:** High-resolution photo/clip so zoom does not pixelate; two framings of same subject.
- **What the Reels showed:** Reels show: pinch-zoom first clip then Flow 2 (zoom out); Ease In graph + blur search (zoom in, twice); reverse zoom with Linear graph + oblique blur at 100/100 keyframed to zero; overlay inset resized with Ease Out/Cubic In; slide variant uses Combo 'Pendulum 1'.

**Detailed steps:**
1. Set start framing (close) and end framing (wide) or vice versa; keep subject anchor point consistent.
2. Apply graph: Flow 2 for smooth both-ends, Ease In for accelerating push, Linear for mechanical reverse zoom.
3. Optional: add blur/oblique blur effect, keyframe blur 100→0 across the move (values shown 100/100).
4. Duration 1.5–3s [standard practice]; hold end frame briefly.
5. Export and check for judder at the easing tail.

- **Key settings/values:** Reel: oblique blur/rotation 100/100 → 0; Flow 2, Ease In, Linear, Cubic In named. [standard practice] zoom ratio 1.3–1.8x max from a photo.
- **Common mistakes/fixes:** Zooming past image resolution; anchor drifting so subject slides out; blur left on at end frame.
- **Pro tips:** Zoom toward a detail (wheel, eye, logo) then cut to that detail's close-up for a matched transition.
- **Practice exercise:** One car photo: zoom-in, zoom-out and pendulum slide versions, each 2s.
- **Agent implementability:** High — FFmpeg zoompan or MoviePy/OpenCV affine scale with easing functions (cubic/flow approximations) + Gaussian/directional blur envelope.

**Source Reel(s):**
- 2026-12-09 · Smoth Zoom Out Transition Tutorial · 228 likes, 1 comments, 13,303 plays · https://www.instagram.com/reel/Dgu0aulRy2-/
- 2026-11-24 · Smoth Zoom In Transition Tutorial · 139 likes, 3 comments, 9,261 plays · https://www.instagram.com/reel/DgIQFxUx2Dv/
- 2026-11-12 · Smoth Zoom In Transition Tutorial · 580 likes, 0 comments, 29,625 plays · https://www.instagram.com/reel/DfpPVs4ou_N/
- 2026-10-24 · Reverse Zoom Transition Tutorial · 156 likes, 0 comments, 8,134 plays · https://www.instagram.com/reel/De4UL5yhwtq/
- 2026-10-22 · Overlay zoom shake tutorial · 47 likes, 0 comments, 7,904 plays · https://www.instagram.com/reel/DezWv6kxQJK/
- 2026-08-25 · Smoth Slide Transition Tutorial · likes n/a, 2 comments, plays n/a · https://www.instagram.com/reel/Dcd34DlhTGK/

## 9. Rotation transitions: spin / flip / swing / photo-swing — OVERLAP

- **Overlap with:** procedural transition library; keyframes & easing
- **What it is:** Rotate the frame/subject through a spin, flip or swing at the cut, shaped by graphs and a preset transition.
- **Viewer effect:** Playful whip of motion hiding the cut; hair/outfit movement amplified.
- **When to use:** Portrait turns, outfit changes, pose-to-pose cuts.
- **Difficulty:** Easy–Medium
- **Apps/tools:** CapCut transition 'Spin Clockwise', Graphs, Effects Motion 'Photo Cruise', rotation adjust
- **Prerequisites:** Clip with a turn/head movement to motivate rotation; split points at pose change.
- **What the Reels showed:** Reels show: 3s clip trimmed to segments, rotation adjusted 12–13°, Graphs curves, 'Spin Clockwise' transition; flip variant splits 2s clip, Flow 2 graph, browses Mosaic, result spins; photo-swing applies Flow 2 + Motion 'Photo Cruise'.

**Detailed steps:**
1. Split at the turn/pose change.
2. Pre-rotate first segment about 12–13° opposite the spin direction (value shown) so motion has wind-up.
3. Apply Spin Clockwise / flip / Photo Cruise at the join; set graph Flow 2.
4. Scale 110–120% to cover rotating corners [standard practice].
5. Land exactly upright on the new pose; hold 0.3s.

- **Key settings/values:** Reel: rotation 12–13°, 2–3s clips, Flow 2. [standard practice] spin duration 0.4–0.7s.
- **Common mistakes/fixes:** Black corners during rotation; spin direction fighting subject movement; dizziness from repeated spins.
- **Pro tips:** Match spin direction to hair/fabric movement for invisible motivation.
- **Practice exercise:** Film a turn left and right; cut with spin both ways and compare.
- **Agent implementability:** High — OpenCV/MoviePy rotate with eased angle envelope + scale compensation; FFmpeg rotate filter with time expression.

**Source Reel(s):**
- 2026-12-08 · Swing Spin Transition Tutorial · 40 likes, 0 comments, 7,891 plays · https://www.instagram.com/reel/DgsRmVQRj0X/
- 2026-11-28 · Flip Transition Tutorial · 50 likes, 0 comments, 5,838 plays · https://www.instagram.com/reel/DgShAJjxobc/
- 2026-10-08 · 3d Swing Bounce Effects Tutorial · 86 likes, 0 comments, 6,519 plays · https://www.instagram.com/reel/DePNBXpISVN/

## 10. Sketch / comic / film-wave stylisation — OVERLAP

- **Overlap with:** colour/filters/glow/curves; halftone & batch frame processing
- **What it is:** Apply chalk-sketch, comic or vintage film-wave effects, usually stacked with a shake so the stylisation flashes at the accent.
- **Viewer effect:** Hand-drawn / retro-film texture breaking up clean footage.
- **When to use:** Car edits, intro flashes, before/after grade reveals.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Effects Comics 'Chalky Sketch', Trending Shake, search 'film' (Film Wave/Vintage/Old Film)
- **Prerequisites:** Short clip; high-contrast subject reads best in sketch.
- **What the Reels showed:** Reels show: Shake Speed 20/Intensity 22 then Comics 'Chalky Sketch'; comic variant Shake Speed 100/Intensity ~15 then browse Negative/Oblique/Aura, result B/W wavy comic lines; film variant searches 'film', previews Film Wave/Vintage/Old Film, applies wavy scan-line filter.

**Detailed steps:**
1. Decide if stylisation is full-clip or accent-only; accent is usually stronger.
2. Apply shake first with shown values if flashing the style.
3. Apply sketch/comic/film effect; tune until subject shapes survive.
4. Cut back to clean footage on the beat.

- **Key settings/values:** Reel: Shake 20/22 and 100/~15. [standard practice] sketch accent 0.3–0.8s.
- **Common mistakes/fixes:** Sketch destroying detail for too long; film wave making text unreadable.
- **Pro tips:** Use sketch as a 3-frame flash between two clean poses.
- **Practice exercise:** Make clean→sketch→clean and clean→film→clean versions of one clip.
- **Agent implementability:** High — OpenCV pencil-sketch (divide by blurred inverted gray), posterize+edges for comic, sinusoidal warp + scanlines/grain for film wave.

**Source Reel(s):**
- 2026-12-07 · Sketch Shake Transition Tutorial · 116 likes, 0 comments, 8,953 plays · https://www.instagram.com/reel/DgptmZuR5q1/
- 2026-11-23 · Comic Shake Transition Tutorial · 133 likes, 0 comments, 8,667 plays · https://www.instagram.com/reel/DgFx1h0RGEK/
- 2026-11-08 · Film Wave Effects Tutorial · 28 likes, 0 comments, 6,618 plays · https://www.instagram.com/reel/DffCA35RRSP/

## 11. Puzzle / shatter / broken-glass transition — NEW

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

## 12. Cutout float / flow / dark / masking reveal — OVERLAP

- **Overlap with:** masking & feathered reveals; cutout; AI Object Mask tracking
- **What it is:** Auto-cutout the subject and float/flow it over a duplicate or different background, or reveal it through a horizontal mask so it appears to move between surfaces.
- **Viewer effect:** Subject levitates or slides between worlds; seamless composite illusion.
- **When to use:** Car on road/grass/beach swaps, portrait dark-background reveals.
- **Difficulty:** Medium
- **Apps/tools:** CapCut Remove BG auto/customized, Mask Horizontal (position/rotate/feather, X/Y), Adjust saturation/brilliance
- **Prerequisites:** Subject cleanly separable; background plate aligned in perspective.
- **What the Reels showed:** Reels show: duplicate+overlay+Remove BG car floating over road; masking variant duplicates, auto-removes car, Horizontal mask split-reveal aligning car on grass vs pavement with X/Y sliders; dark variant duplicates, auto-removes, adjusts saturation/brilliance, layers for dark reveal; flow and masking-transition variants repeat duplicate/overlay/auto-remove/horizontal mask.

**Detailed steps:**
1. Duplicate clip; auto-remove background on overlay.
2. Position cutout over new background; match scale, horizon and light direction.
3. If revealing: add Horizontal mask to overlay, keyframe mask position/feather across 0.5–1s [standard practice].
4. Grade cutout (saturation/brilliance shown) to match plate; add contact shadow.
5. Check edges at full screen, especially wheels/hair.

- **Key settings/values:** Reel: mask Horizontal with position/rotate/feather controls; segment lengths 0.7s/1.6s visible in one. [standard practice] feather 5–15.
- **Common mistakes/fixes:** Perspective/horizon mismatch; no shadow so subject floats unintentionally; mask edge visible as hard line.
- **Pro tips:** Keep camera locked; moving plates need tracking this method does not show.
- **Practice exercise:** Place same car cutout on three backgrounds with matched shadows.
- **Agent implementability:** High — matting + composite; mask reveal = animated gradient alpha (Pillow/OpenCV); shadow from blurred mask.

**Source Reel(s):**
- 2026-12-03 · Cutout Transition Tutorial · 115 likes, 0 comments, 7,156 plays · https://www.instagram.com/reel/Dgfb57OxVqZ/
- 2026-10-18 · Masking Cutout Transition Tutorial · 170 likes, 0 comments, 9,080 plays · https://www.instagram.com/reel/Deouw2HBNva/
- 2026-09-12 · Dark Cutout Transition Tutorial · 123 likes, 1 comments, 10,090 plays · https://www.instagram.com/reel/DdMOzmIBgDa/
- 2026-09-07 · Flow Cutout Transition Tutorial · 208 likes, 0 comments, 11,701 plays · https://www.instagram.com/reel/Dc_axQdRs3L/
- 2026-08-26 · Masking Transition Tutorial · likes n/a, 0 comments, plays n/a · https://www.instagram.com/reel/Dcgb8pyBsQ5/

## 13. Diamond / mosaic / pixel blur transition — OVERLAP

- **Overlap with:** focus blur/bokeh/tilt-shift; halftone & batch frame processing
- **What it is:** Pixelate/diamond-blur the frame at the cut (or pixel-scan a cutout) so detail dissolves into geometric blocks then resolves.
- **Viewer effect:** Digital dissolve; hides a jump cut while looking intentional.
- **When to use:** Outfit/pose change, privacy-adjacent blur, tech aesthetic.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Effects Classic 'Diamond Zoom', sliders Size/Intensity/Speed/Horizontal/Rotate; 'Pixel Scan' on cutout overlay
- **Prerequisites:** Two shots; effect segment short.
- **What the Reels showed:** Reels show: Classic 'Diamond Zoom' with Size/Intensity adjusted (twice; second also Speed/Horizontal/Rotate, Ease In graph, 2s split); pixel variant auto-removes car, overlays cutout, applies 'Pixel Scan' for pixelated dissolve.

**Detailed steps:**
1. Split at cut; apply Ease In graph.
2. Effects > Classic > Diamond Zoom on transition segment.
3. Keyframe/adjust Size+Intensity up then down across the join [standard practice: peak at cut frame].
4. For pixel cutout: apply Pixel Scan to cutout overlay only.
5. Ensure end frame is fully sharp.

- **Key settings/values:** Reel: slider names above, exact values not legible. [standard practice] block size peak 24–48px on 1080-wide frame.
- **Common mistakes/fixes:** Blur peak not aligned with cut; residual blur on hero frame; using it to hide a face unintentionally reads as censorship.
- **Pro tips:** Combine with a slight zoom so blocks also move.
- **Practice exercise:** Diamond, mosaic and pixel-scan versions of one pose change.
- **Agent implementability:** High — OpenCV resize-down/up pixelation or diamond-kernel blur with animated strength; FFmpeg boxblur/pixelize-style scale trick.

**Source Reel(s):**
- 2026-12-02 · Diamond Blur Transition Tutorial · 27 likes, 0 comments, 5,156 plays · https://www.instagram.com/reel/Dgc0sKmxGi5/
- 2026-09-22 · Blur Transition Tutorial · 236 likes, 0 comments, 13,044 plays · https://www.instagram.com/reel/DdmHRR6BbHa/
- 2026-09-04 · Pixel Cutout Transition Tutorial · 182 likes, 2 comments, 9,647 plays · https://www.instagram.com/reel/Dc3nCiVBXaj/

## 14. 3D chromatic text (Player 3 style) — OVERLAP

- **Overlap with:** text animation presets; RGB split/CRT screenshot animation
- **What it is:** Large title text treated with a chromatic/rotated texture effect so it looks extruded and glitchy-3D over the scene.
- **Viewer effect:** Bold poster title; channel branding moment.
- **When to use:** Intro title, name/logo sting, hallway/room backdrop shots.
- **Difficulty:** Easy–Medium
- **Apps/tools:** CapCut text overlay, Splice transition, Effects search 'player 3', adjust Longitudinal Chromatic/Rotate/Texture/Horizontal
- **Prerequisites:** Short backdrop clip (3s shown); bold font text.
- **What the Reels showed:** Reel shows: 3s corridor clip with large yellow text, same text added as overlay, position/duration adjusted, Splice transition applied, search 'player 3', select Player 3, adjust Longitudinal Chromatic, Rotate, Texture, Horizontal.

**Detailed steps:**
1. Add bold text; duplicate as overlay aligned.
2. Apply Splice transition/blend so text interacts with scene [as shown].
3. Effects > search 'player 3' > Player 3 on text segment.
4. Tune chromatic offset first, then rotate/texture; keep letterforms readable.
5. Hold final title at least 0.8s [standard practice].

- **Key settings/values:** Reel: 3s clip; parameter names above, values not legible. [standard practice] chromatic offset 4–10px at 1080p.
- **Common mistakes/fixes:** Chromatic offset so large text unreadable; text colour clashing with backdrop.
- **Pro tips:** Yellow/white text on dark backdrop (as shown) maximises separation.
- **Practice exercise:** Name title in three chromatic strengths; test readability at phone size.
- **Agent implementability:** High — Pillow text render + RGB channel shift + offset shadow layers for extrusion; MoviePy composite.

**Source Reel(s):**
- 2026-11-30 · 3d Text Tutorial · 171 likes, 0 comments, 11,949 plays · https://www.instagram.com/reel/DgXgiGCRR5W/

## 15. Cinematic / dreamy colour recipes — OVERLAP

- **Overlap with:** colour/filters/glow/curves; professional colour system (LOG/LUT/scopes)
- **What it is:** Filter-first grade: pick a named CapCut filter, then hand-tune brightness/contrast/saturation/sharpen to a repeatable recipe.
- **Viewer effect:** Moody cinematic or soft golden look in under a minute.
- **When to use:** Car/bike dusk shots, golden-hour portraits.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Filters (Hits 'Muted Str…' as shown, 'Dream Veil', 'HD Cam 2'), Adjust sliders
- **Prerequisites:** Well-exposed clip; filter applied before manual adjust.
- **What the Reels showed:** Reels show concrete recipe: cinematic = muted filter from Hits, then Brightness 11, Contrast -5, Saturation -4, Sharpen 30; dreamy retro = Dream Veil at full intensity, then raise Brightness and Sharpen; white-texture variant = overlay + Horizontal mask + HD Cam 2 at increased intensity.

**Detailed steps:**
1. Apply filter at full or stated intensity first.
2. Adjust in order: brightness, contrast, saturation, sharpen (values above for cinematic).
3. Compare before/after at full screen; protect skin/paint colour.
4. Save as preset/recipe note for series consistency [standard practice].

- **Key settings/values:** Reel: Brightness 11 / Contrast -5 / Saturation -4 / Sharpen 30 (cinematic); Dream Veil 100%.
- **Common mistakes/fixes:** Sharpen halos; filter + adjust double-crushing blacks; recipe copied to differently-lit clip without re-checking.
- **Pro tips:** Grade the hero clip first, then match others to it, not the reverse.
- **Practice exercise:** Grade one dusk car clip cinematic and dreamy; note both recipes.
- **Agent implementability:** High — FFmpeg eq/curves/unsharp or OpenCV colour ops; LUT approximation of named filters is Medium (exact CapCut filter not reproducible, look is).

**Source Reel(s):**
- 2026-11-26 · Cinematic Colour Grade Tutorial · 262 likes, 4 comments, 10,457 plays · https://www.instagram.com/reel/DgNcww5RCgg/
- 2026-10-21 · Soft Dreamy Retro Tutorial · 398 likes, 0 comments, 20,815 plays · https://www.instagram.com/reel/DewvxE2Bi8p/
- 2026-09-10 · White Texture Glow Tutorial · 256 likes, 0 comments, 10,291 plays · https://www.instagram.com/reel/DdHAlPKR5Fe/

## 16. Blur-zoom / cross-blur transition — OVERLAP

- **Overlap with:** focus blur; splice/blend & opacity transitions; motion blur
- **What it is:** Zoom/distort animation plus blur effect so the cut happens inside a soft smear.
- **Viewer effect:** Smooth outfit/pose change without hard cut.
- **When to use:** Portrait outfit change, car angle change.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Animations Combo 'Zoom 1'/'Distort Right', Trending effects Blurry Shine/Fake Zoom/Heat Rush
- **Prerequisites:** Two aligned shots.
- **What the Reels showed:** Reel 22 shows Combo Zoom 1 + Distort Right, browsing Blurry Shine/Fake Zoom/Heat Rush, resolving from black-dress to white-outfit clip. Reel 46 (Cross Blur) returned empty media-understanding (no narrative/on-screen text) — classified from caption only, method not verified; treat as same family, low evidence.

**Detailed steps:**
1. Align shots; split at change point.
2. Apply Combo Zoom 1 (and Distort Right if directional).
3. Add blur effect peaking at the cut frame.
4. Resolve to sharp new shot; hold.

- **Key settings/values:** Reel: animation/effect names above. [standard practice] blur peak 20–40px, duration 0.4–0.7s.
- **Common mistakes/fixes:** Blur not covering the cut frame; zoom anchor drift.
- **Pro tips:** Match head/eye position between shots for invisible change.
- **Practice exercise:** Outfit change with blur-zoom vs hard cut; compare.
- **Agent implementability:** High — OpenCV Gaussian/directional blur envelope + scale; FFmpeg gblur with animated sigma.

**Source Reel(s):**
- 2026-11-25 · Blurry Shake Transition Tutorial · 66 likes, 0 comments, 6,869 plays · https://www.instagram.com/reel/DgKwcVSII_g/
- 2026-10-28 · Cross Blur Transition Tutorial · 117 likes, 0 comments, 9,177 plays · https://www.instagram.com/reel/DfColdihUxH/

## 17. Boomerang seamless loop — NEW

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

## 18. Wide / fisheye distortion — OVERLAP

- **Overlap with:** procedural transition library (distortion family)
- **What it is:** Warp the frame with wide-angle distortion parameters for a bulging, action-cam look.
- **Viewer effect:** Exaggerated wheel/grass foreground; energetic distortion accent.
- **When to use:** Wheel close-ups, low-angle car/bike shots.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Effects search 'wide', 'Wide Distortion', adjust Intensity/Blur/Lateral chromatic/Horizontal/Vertical
- **Prerequisites:** Close-up with foreground subject.
- **What the Reels showed:** Reel shows: search 'wide', select Wide Distortion, adjust Intensity, Blur, Lateral chromatic, Horizontal, Vertical around wheel/grass.

**Detailed steps:**
1. Apply Wide Distortion to accent segment.
2. Raise Intensity until foreground bulges but subject stays recognisable.
3. Add small lateral chromatic for edge colour fringing.
4. Centre Horizontal/Vertical on the subject, not frame centre, if off-axis.

- **Key settings/values:** Reel: parameter names above, values not legible. [standard practice] keep distortion under the point straight lines bend obviously unless intentional.
- **Common mistakes/fixes:** Distorting faces; chromatic fringing looking like a defect at low strength.
- **Pro tips:** Pair with a zoom-in so distortion grows.
- **Practice exercise:** Wheel close-up at three distortion strengths.
- **Agent implementability:** High — OpenCV fisheye/barrel remap (initUndistortRectifyMap-style or radial polynomial) + channel shift.

**Source Reel(s):**
- 2026-11-17 · Wide Distortion Effects Tutorial · 135 likes, 1 comments, 9,320 plays · https://www.instagram.com/reel/Df2P1eqBaPw/

## 19. Speed ramp / velocity + motion blur — OVERLAP

- **Overlap with:** speed ramping/slow motion; motion blur; keyframes & easing
- **What it is:** Custom speed curve (U-shape, dip, or slow-to-fast) on a short clip, smoothed with motion blur and the same graph copied to all clips.
- **Viewer effect:** Cinematic slow-mo hero moment inside fast montage; the other house staple.
- **When to use:** Car/bike pass, hair flip, dance hit.
- **Difficulty:** Medium
- **Apps/tools:** CapCut Speed > Curve > Custom, Motion Blur effect, Graphs Ease Out/Quad/Cubic, Reverse for reverse-ramp variant
- **Prerequisites:** High-fps or short clip (2–3.8s shown); smooth motion to ramp.
- **What the Reels showed:** Reels show: 3.7s clip U-curve (slow middle, normal ends) + Motion Blur about 48–52, Blend/Direction/Times controls visible; 2s clip dip at start/end extending 2.2→3.5s; reverse-ramp 2.5s→1.3→0.7s with split+Reverse+re-curve; advanced velocity 3.8s, speed varying about 0.8x–3.1x, instruction to apply same graph to all clips (paraphrased).

**Detailed steps:**
1. Select clip; Speed > Curve > Custom.
2. Shape curve: U (slow middle) for hero, dip-ends for punch, rising for acceleration.
3. Add Motion Blur around 48–52 (shown) to smooth frame steps.
4. Copy same graph/curve to every clip in the sequence for consistent velocity language.
5. Preview at full speed; adjust curve points, not just endpoints.

- **Key settings/values:** Reel: motion blur ~48–52; durations/speeds above. [standard practice] slow point 0.3–0.5x, fast point 2–3x.
- **Common mistakes/fixes:** Ramping low-fps footage into judder without blur; curve so extreme duration collapses; different curves per clip feeling random.
- **Pro tips:** Ramp into the beat, not after it; freeze 2–3 frames at slowest point for impact [standard practice].
- **Practice exercise:** One pass-by clip: U-ramp, rising ramp, reverse-ramp versions.
- **Agent implementability:** High — FFmpeg setpts with time-remap expression / minterpolate for smoothness; MoviePy time-remap + frame blending for motion blur.

**Source Reel(s):**
- 2026-11-16 · Smoth Speed Ramp Tutorial · 120 likes, 0 comments, 8,009 plays · https://www.instagram.com/reel/Dfzq0TgRSkm/
- 2026-10-20 · Smoth Speed ramp Tutorial · 215 likes, 0 comments, 10,022 plays · https://www.instagram.com/reel/DeuBUmIx0yt/
- 2026-10-06 · Smoth Reverse Speed ramp Tutorial · 2,137 likes, 3 comments, 86,532 plays · https://www.instagram.com/reel/DeJ-27-BzOv/
- 2026-08-29 · Advance Velocity Effects Tutorial · 356 likes, 0 comments, 22,442 plays · https://www.instagram.com/reel/DcoHSzwBVEK/

## 20. Glitch / flash / inverted / exposure strobe transitions — OVERLAP

- **Overlap with:** strobe & invert flash; RGB split/CRT; procedural transitions
- **What it is:** Brief glitch, light-flash, inverted-cut or exposure blow-out at the cut, usually after a Flow/Ease graph.
- **Viewer effect:** Electric cut; energy spike hiding shot change. Includes the profile's #3 Reel (flash distortion, 191K plays).
- **When to use:** Pose/angle change, beat drop, car reveal.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Effects: Glitch Flash II, Heat Rush, Burn Light, Dazzle Flush, Inverted Cuts, Ultra Exposure (Distortion), Flash Distortion; Combo Zoom 1; Shake 17/16 in inverted variant
- **Prerequisites:** Two shots or split clip; graph applied first.
- **What the Reels showed:** Reels show: browsing Glitch Flash II/Heat Rush; Ease In + Light effects Burn Light/Dazzle Flush with diagonal colour split; multiple bike photos, Flow 3, Distortion > Inverted Cuts; Flow 2 + search 'flash distortion'; duplicate + Zoom 1 + Ultra Exposure white flash; split + Flow 2 + Shake 17/16 + overlay + Inverted Cuts.

**Detailed steps:**
1. Split/align shots; apply Flow 2/3 or Ease In graph.
2. Apply chosen flash/glitch/invert effect only across the join (2–6 frames peak [standard practice]).
3. If exposure flash: duplicate clip, Zoom 1 combo, Ultra Exposure between identical shots (shown).
4. Resolve to clean frame; do not stack two strobes.

- **Key settings/values:** Reel: Shake Speed 17/Intensity 16 in inverted variant; graph names above.
- **Common mistakes/fixes:** Strobe too long/long photosensitivity risk — keep flashes brief and avoid rapid repeated strobing [standard practice]; glitch covering face at hold.
- **Pro tips:** One flash per beat maximum; alternate with shake/zoom accents.
- **Practice exercise:** Same cut with glitch, invert and exposure versions; pick by mood.
- **Agent implementability:** High — OpenCV invert/RGB shift/slice displacement/exposure envelope per frame; FFmpeg negate, rgbashift-style channel offset, eq brightness spike.

**Source Reel(s):**
- 2026-11-15 · Flash Glitch Transition Tutorial · 49 likes, 0 comments, 7,034 plays · https://www.instagram.com/reel/Dfw_mziRYWW/
- 2026-11-03 · Glitch Transition Tutorial · 75 likes, 0 comments, 8,151 plays · https://www.instagram.com/reel/DfSRon-Bf-q/
- 2026-10-10 · Inverted Cut Transition Tutorial · 130 likes, 0 comments, 7,947 plays · https://www.instagram.com/reel/DeUa8sbBcNB/
- 2026-10-04 · Flash Distortion Effects Tutorial · 6,534 likes, 6 comments, 191,103 plays · https://www.instagram.com/reel/DeE5QWjBFCj/
- 2026-08-22 · Exposure Flash Transition Tutorial · likes n/a, 1 comments, plays n/a · https://www.instagram.com/reel/DcWAaRfhxc7/
- 2026-08-21 · Inverted Flash Transition Tutorial · likes n/a, 2 comments, plays n/a · https://www.instagram.com/reel/DcTigGfxTLa/

## 21. Manual velocity keyframe shake — OVERLAP

- **Overlap with:** keyframes & easing graphs; procedural motion (Wiggle)
- **What it is:** Hand-keyframed position/scale shake with the same animation graph applied to every keyframe, finished with Messy Blur distortion.
- **Viewer effect:** Organic, dance-synced shake that follows body movement rather than a preset.
- **When to use:** Dance clips where shake must track movement hits.
- **Difficulty:** Medium–Hard
- **Apps/tools:** CapCut keyframes, animation graphs, Distortion 'Messy Blur'
- **Prerequisites:** Clip with clear movement hits to keyframe against.
- **What the Reels showed:** Reel shows: keyframes added for shaking motion, graph instruction to use same graph with all keyframes (paraphrased), Messy Blur from Distortion category, before/after on dance clip.

**Detailed steps:**
1. Mark movement hits; add position/scale keyframes alternating offset direction.
2. Apply identical graph curve to every keyframe (shown instruction).
3. Reduce offset over time (decay) unless hits repeat.
4. Add Messy Blur at low strength to smear keyframe steps.
5. Compare with preset Shake version; keep whichever syncs better.

- **Key settings/values:** Reel: graph instruction + Messy Blur; numeric offsets not legible. [standard practice] offset 1–3% of frame width.
- **Common mistakes/fixes:** Different graphs per keyframe causing uneven rhythm; keyframing every frame (jitter, not shake).
- **Pro tips:** Keyframe on beats only; let easing do the in-between work.
- **Practice exercise:** Dance clip: manual keyframe shake vs preset shake, same beat grid.
- **Agent implementability:** High — MoviePy/OpenCV keyframe interpolation with easing + directional blur; beat times from audio onset detection [standard practice].

**Source Reel(s):**
- 2026-11-14 · Velocity Shake Transition Tutorial · 189 likes, 1 comments, 14,814 plays · https://www.instagram.com/reel/DfuiYB2IEGO/

## 22. Scan / outline tracing (body lining, flood scan, holoscan) — NEW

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

## 23. Particle / environment VFX overlays — NEW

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

## 24. Zoom-cutout emerge / freeze cutout zoom — OVERLAP

- **Overlap with:** cutout; clone/dual; slide/zoom movement; AI mask
- **What it is:** Cutout of vehicle/subject scaled up from behind/inside the main subject, or frozen cutout zooming over its own shot — the profile's biggest hit (1.0M plays).
- **Viewer effect:** Subject appears to emerge/grow toward camera; strong depth trick.
- **When to use:** Man+bike/car combos, outfit zoom, hero reveal.
- **Difficulty:** Medium
- **Apps/tools:** CapCut Auto removal, Overlay resize/position, Graphs Quad In/Cubic In/Ease Out/Ease In, Freeze function
- **Prerequisites:** Two clips (person + vehicle) or one clip to freeze; cutout quality critical.
- **What the Reels showed:** Reels show: auto-remove SUV, overlay on man clip, resize/position so car emerges from behind him, Quad In/Cubic In zoom; overlay inset zoom with Ease Out/Cubic In; freeze + auto-remove car + overlay + Cubic In/Ease Out rapid zoom-shake; duplicate + overlay car + auto-remove + position over man's lower body + Ease In zoom.

**Detailed steps:**
1. Cut out emerging subject (auto removal); place as overlay behind/over main subject as composition requires.
2. Start overlay small and aligned to emergence point; keyframe scale/position to final hero size.
3. Apply Quad In/Cubic In (accelerating) or Ease In graph; 0.8–1.5s [standard practice].
4. Add slight shake/blur at arrival for impact if desired (shown in freeze variant).
5. Hold final composition; check cutout edges against main subject.

- **Key settings/values:** Reel: graph names above. [standard practice] start scale 20–40% of final, anchor at emergence point.
- **Common mistakes/fixes:** Cutout sliding instead of growing (anchor wrong); edges halo against person; final size covering main subject's face.
- **Pro tips:** Emergence point at subject's back/shoulder sells depth; add shadow between layers.
- **Practice exercise:** Person clip + car cutout emerge; then reverse (shrink away) version.
- **Agent implementability:** High — matting + MoviePy scale/position keyframes with easing, layer ordering and shadow; anchor-point math is the key detail.

**Source Reel(s):**
- 2026-11-09 · Zoom Cutout Transition Tutorial · 24,067 likes, 23 comments, 1,005,529 plays · https://www.instagram.com/reel/DfhibpaxZKS/
- 2026-10-22 · Overlay zoom shake tutorial · 47 likes, 0 comments, 7,904 plays · https://www.instagram.com/reel/DezWv6kxQJK/
- 2026-09-21 · Zoom Shake Transition Tutorial · 146 likes, 1 comments, 8,982 plays · https://www.instagram.com/reel/DdjKwaDhDpn/
- 2026-08-23 · Zoom in Cutout Transition Tutorial · likes n/a, 33 comments, plays n/a · https://www.instagram.com/reel/DcYpn9Vx33H/

## 25. Ripple / shockwave dissolve — OVERLAP

- **Overlap with:** procedural transition library
- **What it is:** Water-like ripple or shock ring distorts the frame at the cut, tuned by speed/twist.
- **Viewer effect:** Fluid transition; softer than glitch/shake accents.
- **When to use:** Pose change, bike angle change, dreamy edits.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Trending transition 'Ripple Wipe', Effects search 'ripple' > 'Ripples' (Speed/Twist), 'Shock Ripple'; Graphs Ease In
- **Prerequisites:** Two aligned shots; about 2s segments.
- **What the Reels showed:** Reels show: trim 2s, Ease In graph, Trending 'Ripple Wipe'; search 'ripple', select Ripples between clips, adjust Speed/Twist; split + graphs + 'Shock Ripple' between poses.

**Detailed steps:**
1. Align shots; apply Ease In graph.
2. Apply ripple/shock effect across join; centre ripple on subject [standard practice].
3. Tune Speed so ripple completes on beat; Twist low for subtle, high for psychedelic.
4. Resolve sharp; hold.

- **Key settings/values:** Reel: Speed/Twist parameter names. [standard practice] duration 0.5–0.9s.
- **Common mistakes/fixes:** Ripple centre off-subject; twist making faces melt at hold frame.
- **Pro tips:** Use ripple after a shake accent as a 'settle' transition.
- **Practice exercise:** Pose change with wipe, dissolve and shock variants.
- **Agent implementability:** High — OpenCV sinusoidal displacement remap with expanding ring envelope; FFmpeg displace with generated maps.

**Source Reel(s):**
- 2026-11-02 · Ripple Shock Transition Tutorial · 31 likes, 0 comments, 5,838 plays · https://www.instagram.com/reel/DfPlBcthSJk/
- 2026-10-26 · Ripple Dissolve Effects Tutorial · 86 likes, 0 comments, 6,708 plays · https://www.instagram.com/reel/De9oPp6BLfL/
- 2026-10-19 · Ripple Transition Tutorial · 135 likes, 0 comments, 10,107 plays · https://www.instagram.com/reel/DerlzSdh5BN/

## 26. Masked-region animation: wheel spin & colour-wheel hue cycle — NEW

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

## 27. Soft glow / delicate rays / halation — OVERLAP

- **Overlap with:** halation/light leaks/glint; colour/glow
- **What it is:** Bloom/rays effect pushed to high values for dreamy glow, balanced with sharpen so detail survives.
- **Viewer effect:** Soft romantic/dreamy atmosphere; highlights bleed.
- **When to use:** Golden-hour car/bike, portrait glow.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Effects search 'duplicate rays' > 'Delicate Rays', adjust Glow/Range/Size/Soft light/Sharpen
- **Prerequisites:** Clip with bright highlights to bloom.
- **What the Reels showed:** Reel shows: search 'duplicate rays', select Delicate Rays, adjust Glow, Range, Size, Soft light toward maximum (as stored).

**Detailed steps:**
1. Apply Delicate Rays; raise Glow/Range/Size/Soft light gradually, not all to max at once [standard practice caution vs shown max].
2. Add Sharpen to recover edge detail.
3. Check faces/logos for wash-out; reduce if highlights clip.

- **Key settings/values:** Reel: parameter names, values toward max. [standard practice] glow threshold on highlights only.
- **Common mistakes/fixes:** Whole frame fogging; sharpen halos over glow.
- **Pro tips:** Glow works best on backlit/dusk shots, poorly on flat noon light.
- **Practice exercise:** Dusk clip at glow 30/60/100; note wash-out point.
- **Agent implementability:** High — OpenCV highlight extraction + Gaussian blur screen-blend; FFmpeg bloom-style split/blur/blend.

**Source Reel(s):**
- 2026-09-08 · Soft Dreamy Glow Tutorial · 412 likes, 0 comments, 16,664 plays · https://www.instagram.com/reel/DdCCa5SyHIN/

## 28. Invisible / liquid-refraction subject — NEW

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

## 29. Bake-and-reimport effected layer + mask/chroma composite — NEW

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

## 30. Preset cutout transitions: unfold / brush / watch-clock — OVERLAP

- **Overlap with:** cutout; procedural transition library
- **What it is:** Cutout subject plus a named preset animation that unfolds, brush-paints or clock-wipes the scene change.
- **Viewer effect:** Themed reveal (paper unfold, paint brush, Roman clock) with subject continuity.
- **When to use:** Man+car pose changes, outfit reveal, time-themed edits.
- **Difficulty:** Easy–Medium
- **Apps/tools:** CapCut Remove BG/AI clipper, overlay, search 'unfold' > Unfold & Fill, 'art brush' > Art Brush, 'Temporal Magic' watch effect
- **Prerequisites:** Two clips of same subject; cutout layer.
- **What the Reels showed:** Reels show: two clips (walking/posing), remove BG on posing clip, overlay, Unfold & Fill between clips (twice); duplicate + auto-remove + Art Brush; duplicate + remove BG + overlay + Temporal Magic generating glowing Roman-numeral clock around subject.

**Detailed steps:**
1. Prepare cutout overlay of incoming pose.
2. Apply named preset at join; align subject position across transition.
3. Time preset completion to beat; hold revealed pose.
4. Check preset graphics do not cover face/logo at hold.

- **Key settings/values:** Reel: preset names/search terms. [standard practice] transition 0.6–1.0s.
- **Common mistakes/fixes:** Subject position jumping after preset; themed graphics clashing with scene mood.
- **Pro tips:** Watch/clock suits time/reverse themes; brush suits art/fashion.
- **Practice exercise:** Same pose change with unfold, brush and clock presets.
- **Agent implementability:** Medium — unfold/brush/clock graphics generatable with Pillow (fold shading, brush-stroke mask, clock face drawing) but matching CapCut presets exactly is GUI-only; agent versions are approximations.

**Source Reel(s):**
- 2026-10-12 · Unfold Transition like ae in Capcut · 60 likes, 0 comments, 5,183 plays · https://www.instagram.com/reel/DeZZZSahZsB/
- 2026-10-03 · Cutout Watch Transition Tutorial · 90 likes, 0 comments, 7,364 plays · https://www.instagram.com/reel/DeCQai3IvCn/
- 2026-09-28 · Brush Transition Tutorial · 82 likes, 0 comments, 6,202 plays · https://www.instagram.com/reel/Dd1XAU1oGMy/
- 2026-09-18 · Unfold Transition Tutorial · 35 likes, 0 comments, 5,588 plays · https://www.instagram.com/reel/DdboO9zx1ya/

## 31. Seamless Mix / combo-animation transition — OVERLAP

- **Overlap with:** splice/blend & opacity transitions; procedural transitions
- **What it is:** Split a clip and place a Mix/combo transition with Ease In so two angles melt seamlessly.
- **Viewer effect:** Invisible-ish cut; calm contrast to shake/glitch accents.
- **When to use:** Same vehicle two angles, scenic B-roll joins.
- **Difficulty:** Easy
- **Apps/tools:** CapCut Trending transitions 'Mix', Graphs Ease In, Split
- **Prerequisites:** Two clips of same subject, similar framing/colour.
- **What the Reels showed:** Reel shows: split 2s motorcycle clip, Trending transitions, select Mix between clips, adjust curve Ease In.

**Detailed steps:**
1. Split/align clips; match colour first.
2. Place Mix transition at join, about 0.5s [standard practice].
3. Ease In curve; preview for ghosting.
4. Use as breathing space between hard accents.

- **Key settings/values:** Reel: 2s clip, Mix + Ease In.
- **Common mistakes/fixes:** Ghost double-image if subjects misaligned; overuse making montage mushy.
- **Pro tips:** Align horizon lines between angles.
- **Practice exercise:** Two bike angles: hard cut vs Mix vs blur-zoom.
- **Agent implementability:** High — FFmpeg xfade (fade/dissolve) or MoviePy crossfade with easing.

**Source Reel(s):**
- 2026-09-02 · Seamless Transition Tutorial · 134 likes, 0 comments, 8,351 plays · https://www.instagram.com/reel/Dcybisuh09p/

## 32. SFX spotting & sync for transitions/VFX — NEW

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

## 33. Memory-flashback translucent composite — OVERLAP

- **Overlap with:** double-exposure silhouette; masking & feathered reveals; cutout
- **What it is:** Foreground cutout subject over a translucent glowing memory scene, blended with a circular mask.
- **Viewer effect:** Nostalgic story beat in one frame; emotional contrast to car/shake content.
- **When to use:** Story/Reel narrative moments, couple/family memory edits.
- **Difficulty:** Medium
- **Apps/tools:** CapCut duplicate layers, Auto removal, Overlay image, Mask Circle, Arrange layers
- **Prerequisites:** Foreground photo, memory photo/clip, subject separable.
- **What the Reels showed:** Reel shows: duplicate waterfront photo into layers, auto-remove subject, add sunset couple overlay, circular mask, glowing translucent figure behind foreground man, RESULT hold; export 720P visible.

**Detailed steps:**
1. Cut out foreground subject; place over memory scene.
2. Lower memory layer opacity / add glow so it reads as recollection [standard practice: 40–70% opacity].
3. Circular mask with feather to blend memory into sky/background.
4. Grade memory warmer than foreground.
5. Hold result 1–2s for emotion to land.

- **Key settings/values:** Reel: Mask Circle; 720P export visible. [standard practice] feather large (30–60).
- **Common mistakes/fixes:** Memory layer competing with foreground; mask circle edge visible; mismatched light direction.
- **Pro tips:** Desaturate foreground slightly, warm memory layer.
- **Practice exercise:** Solo photo + memory overlay composite, two opacity levels.
- **Agent implementability:** High — matting + Pillow circular gradient mask + alpha/glow composite.

**Source Reel(s):**
- 2026-08-27 · Memorie Flashback Tutorial in Capcut · likes n/a, 1 comments, plays n/a · https://www.instagram.com/reel/Dci2mOIBCRo/

## 34. Overlay text animation (bake + chroma) — OVERLAP

- **Overlap with:** text animation presets; chroma key; lyrics/kinetic typography (adjacent)
- **What it is:** Animated bold text exported and chroma-composited so it sits in the scene over the vehicle. (Workflow detail in bake-and-reimport skill; listed separately as text skill.)
- **Viewer effect:** Branded title integrated with footage, not a caption sticker.
- **When to use:** Car model name, channel name, intro title.
- **Difficulty:** Medium
- **Apps/tools:** CapCut Add text, BUNGEE font, green colour, export, overlay, Chroma key intensity/shadow
- **Prerequisites:** Bold font; solid green background for text export.
- **What the Reels showed:** Reel shows: 'BMW' text, BUNGEE font, bright green, position/animate, export separate clip, re-import overlay, chroma-key green, text floats over moving car.

**Detailed steps:**
1. Set bold text, animate scale/position.
2. Export on green; re-import overlay; chroma-key.
3. Match text perspective/motion to car if camera moves [standard practice].
4. Hold readable at least 0.8s.

- **Key settings/values:** Reel: BUNGEE, green, chroma intensity/shadow controls.
- **Common mistakes/fixes:** Green fringe; text sliding against camera motion; unreadable at phone size.
- **Pro tips:** Agent version: render text with alpha directly, skip chroma (see bake skill).
- **Practice exercise:** Model-name text over car, static vs tracking versions.
- **Agent implementability:** High — Pillow text with alpha + MoviePy animation; chroma step unnecessary in code.

**Source Reel(s):**
- 2026-08-31 · Overlay Text Animation Tutorial · 482 likes, 0 comments, 22,685 plays · https://www.instagram.com/reel/DctLzL6B_4a/

## 35. CapCut effect-search stacking workflow (meta-skill) — OVERLAP

- **Overlap with:** CapCut timeline basics; procedural transition library; AI auto-editing workflow (adjacent)
- **What it is:** The repeatable production system behind all 100 Reels: preview result first, screen-record timeline, split/duplicate, graph curve, search effect by keyword, apply, tune sliders, replay result, caption as '[Effect] Tutorial + Save this Reel'.
- **Viewer effect:** Consistent daily tutorial output; viewers can copy in minutes.
- **When to use:** Building a tutorial channel / agent skill library; any preset-driven edit.
- **Difficulty:** Easy
- **Apps/tools:** CapCut mobile (interface in every Reel; captions also hashtag Alight Motion/PicsArt/VN but evidence shows CapCut-style UI — do not attribute those apps per-Reel)
- **Prerequisites:** One 1–4s clip/photo per Reel; trending audio.
- **What the Reels showed:** Evidence across 100/100: every caption is an effect-name tutorial, 99/100 include a save prompt (paraphrased), screen-recorded CapCut-style timeline, effect searched by keyword, graphs named Flow/Ease, result replayed. Transcripts are music-only or null (only 4/100 have any transcript, all song lyrics) — teaching is visual, not spoken.

**Detailed steps:**
1. Hook: show finished effect first with big title text.
2. Screen-record: import, split/duplicate, graph, effect search keyword, apply, tune.
3. Replay result clean.
4. Caption: effect name + Tutorial + save prompt + fixed hashtag block.
5. Post near-daily at a fixed morning slot (see profile overview).

- **Key settings/values:** Reel pattern: clips mostly 1–4s; posting 05:00–09:00 IST, median gap 1 day.
- **Common mistakes/fixes:** Copying hashtag block without checking app attribution; preset names changing between CapCut versions/regions; Pro effects paywalled.
- **Pro tips:** Keep a keyword→effect→values log (this skills file is that log) so searches are instant.
- **Practice exercise:** Produce one tutorial Reel end-to-end in this format under 15 minutes.
- **Agent implementability:** Medium — agent can automate edit recipes (above skills) and caption/template generation; screen-recording GUI steps and CapCut Pro preset access are GUI-only.

**Source Reel(s):**
- 2026-12-21 · Infinity Echo Effects Tutorial · 63 likes, 2 comments, 4,949 plays · https://www.instagram.com/reel/DhNq0uZxEQS/
- 2026-12-19 · Flash Cutout Transition Tutorial · 23 likes, 0 comments, 4,027 plays · https://www.instagram.com/reel/DhIqEtCRlan/
- 2026-12-18 · Vertical Flicker Effects Tutorial · 82 likes, 0 comments, 5,156 plays · https://www.instagram.com/reel/DhGAYsVRn74/
- 2026-12-17 · Neon Wheel Transition Tutorial · 92 likes, 0 comments, 6,795 plays · https://www.instagram.com/reel/DhDdIakRpA6/
- 2026-12-16 · Logo shining Effects Tutorial · 348 likes, 0 comments, 13,129 plays · https://www.instagram.com/reel/DhA6rGxxA_I/
- 2026-12-14 · Cutout Clone Transition Tutorial · 142 likes, 0 comments, 7,402 plays · https://www.instagram.com/reel/Dg7yD75RUi-/
- 2026-12-13 · Sutter Frames Effects Tutorial · 70 likes, 0 comments, 6,935 plays · https://www.instagram.com/reel/Dg5NKByRrHj/
- 2026-12-11 · Inverted Background Effects Tutorial · 44 likes, 1 comments, 5,249 plays · https://www.instagram.com/reel/Dg0A3olxgfQ/
- 2026-12-10 · Slides Frames Transition Tutorial · 91 likes, 0 comments, 6,178 plays · https://www.instagram.com/reel/DgxZW66RhMS/
- 2026-12-09 · Smoth Zoom Out Transition Tutorial · 228 likes, 1 comments, 13,303 plays · https://www.instagram.com/reel/Dgu0aulRy2-/
- …and 90 more (all 100; see reels_index.json)
