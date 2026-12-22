# @rajxeditx_04 — distinct editing skills (latest 100 posts)

Raj Bhavsar, Indian CapCut editing tutorials. Latest 100 own public posts analysed: 2026-12-21 to 2026-07-27, all Reels (no photo posts returned; highlight stories excluded). 92 tutorials, 8 showcase/promo demos. Media understanding available for 99/100; 2026-08-21 Barsat-song reel had empty stored understanding, classified tutorial from caption only and not used as skill evidence.

Tags: NEW = genuinely distinct from the 42-group library plus Kaushal/Justin/Steven/Premiere Gal/Adam/Sanjay expansion lists supplied. OVERLAP = distinct within this profile but already covered. Reel evidence is summarised in own words; [standard practice] marks added general guidance, not attributed to Raj.

**30 distinct skills: 7 NEW, 23 OVERLAP.**

## 1. Annular rolling text orbit around a foreground object — NEW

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

## 2. Player 3 pseudo-3D tilt for flat overlays — NEW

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

## 3. Template pre-conditioning: pre-crop and pre-trim before applying a trending template — NEW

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

## 4. Metadata unlock for Instagram 360-degree Story spin — NEW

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

## 5. Hand-drawn Order-In stroke as a video matte — NEW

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

## 6. Circular-mask tunnel zoom through a wheel/object aperture loop — NEW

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

## 7. Replace-media slot cloning for photo montages — NEW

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

## 8. Freeze-frame cutout transition system — OVERLAP

**Overlaps:** Kaushal masking/feathered reveals; cutout/background change

- **What:** Freeze a frame, duplicate as overlay, auto-remove background, then animate the cutout (In animation, slide, pop, flash) into the next shot.
- **Viewer effect:** Subject pops/slides/flashes between poses while background changes — the dominant Raj transition grammar.
- **When to use:** Portrait, saree/fashion, car and devotional photo reels.
- **Difficulty:** Beginner
- **Apps:** CapCut Freeze/Overlay/Remove BG/Animations
- **Prerequisites:** Layer order, background removal.
- **Reel evidence:** Reel evidence: repeated recipe across 20+ reels with named In animations (Flash Puzzle, Mirror Mended, Quarter Block, Slanted Slices, Curtains Open, Sudden Impact) plus shutter/whoosh SFX.
- **Detailed steps:**
  1. Freeze best frame of clip A.
  2. Overlay duplicate; Remove BG auto/custom.
  3. Apply In animation or keyframed slide/scale with easing (Flow 2/Quad Ease seen).
  4. Align cutout exactly over original subject at start/end.
  5. Add shutter/whoosh at transition point.
- **Settings:** Flow 2 / Quad Ease graphs (evidence); short 0.3–0.8s animation [standard practice].
- **Common mistakes:** Cutout misaligned by a few pixels; hair-edge halo; animation longer than beat.
- **Tips:** Use custom brush for objects (shoe/logo); check alignment at 200% zoom [standard practice].
- **Practice exercise:** Make freeze-pop between two poses of same subject.
- **Agent implementability:** High — Segment subject (rembg/SAM), animate alpha layer transform/opacity over next clip in FFmpeg; alignment from segmentation bbox.
- **Source Reels:**
- 2026-12-21 · Smooth cutout transition (shoe) · likes 204 · comments 7 · plays 16,864 · https://www.instagram.com/reel/DhNyTn0o1N7/
- 2026-11-13 · Freeze cutout transition · likes 23,975 · comments 4,317 · plays 1,519,791 · https://www.instagram.com/reel/Dfr8ruDTsgo/
- 2026-11-03 · Cutout flash transition · likes 11,995 · comments 184 · plays 469,881 · https://www.instagram.com/reel/DfSN7wCskqQ/
- 2026-10-28 · Freeze-frame pop clone transition · likes 8,609 · comments 392 · plays 360,074 · https://www.instagram.com/reel/DfC5IO_MLz3/
- 2026-10-20 · Inkstroke Fade cutout transition · likes 6,931 · comments 80 · plays 230,463 · https://www.instagram.com/reel/DeuL3YZzOhM/
- 2026-10-15 · Light Dissolve cutout transition · likes 438 · comments 2 · plays 31,490 · https://www.instagram.com/reel/DehV-7nMQRX/
- 2026-10-12 · Vertical Slide cutout transition · likes 870 · comments 10 · plays 50,137 · https://www.instagram.com/reel/DeZe9CgIwQC/
- 2026-10-08 · Flash Puzzle cutout transition · likes 1,080 · comments 4 · plays 53,957 · https://www.instagram.com/reel/DePbYp8I8nz/
- 2026-10-02 · Puzzle Panel / Irregular Panels cutout · likes 280 · comments 0 · plays 24,011 · https://www.instagram.com/reel/Dd_6zZ4Mtbf/
- 2026-09-21 · Mirror Mended cutout animation · likes 229 · comments 2 · plays 20,375 · https://www.instagram.com/reel/Ddjid_es3i2/
- 2026-09-18 · Flash Cutout preset + shutter SFX · likes 1,628 · comments 14 · plays 89,781 · https://www.instagram.com/reel/Ddb51DMMW2H/
- 2026-09-12 · Horizontal mirror cutout B&W-to-colour reveal · likes 18,413 · comments 50 · plays 312,345 · https://www.instagram.com/reel/DdMZPe2MC29/
- 2026-09-08 · Sudden cutout slide-up transition · likes 597 · comments 3 · plays 32,877 · https://www.instagram.com/reel/DdCI8tlMXD4/
- 2026-09-07 · Multi-circle reveal cutout · likes 424 · comments 7 · plays 25,548 · https://www.instagram.com/reel/Dc_iQ0soxPm/
- 2026-09-05 · B&W cutout transition · likes 282 · comments 3 · plays 24,199 · https://www.instagram.com/reel/Dc6g0SOswYo/
- 2026-09-01 · Quarter Block cutout transition · likes 7,486 · comments 49 · plays 407,203 · https://www.instagram.com/reel/DcwF30ro3Zu/
- 2026-08-31 · Cutout pop-up over B&W background · likes 14,935 · comments 14 · plays 343,650 · https://www.instagram.com/reel/DctRyYbMM5r/
- 2026-08-26 · Mist-spread cutout transition · likes 603 · comments 4 · plays 43,000 · https://www.instagram.com/reel/DcgegRHKphr/
- 2026-08-23 · 3-split frame / Curtains Open cutout · likes 5,480 · comments 11 · plays 202,648 · https://www.instagram.com/reel/DcY8BlGsJV0/
- 2026-08-20 · Paste In photo transition · likes 444 · comments 4 · plays 31,534 · https://www.instagram.com/reel/DcRRbfxs0Fa/
- 2026-08-17 · Car freeze cutout transition · likes 8,109 · comments 23 · plays 273,799 · https://www.instagram.com/reel/DcJfapkMfVP/
- 2026-08-13 · Flashing Close cutout transition · likes 696 · comments 9 · plays 47,476 · https://www.instagram.com/reel/Db_NV4NsmHC/
- 2026-08-02 · Slanted Slices cutout transition · likes 542 · comments 7 · plays 40,367 · https://www.instagram.com/reel/Dbi1haaMGSJ/

## 9. Named preset transition + SFX catalogue — OVERLAP

**Overlaps:** Justin procedural transitions; Sanjay SFX spotting/sync

- **What:** Pick a named CapCut transition/animation preset (Half Slide, X-Glass, Fluid Clash, Ripple Wipe, Smooth Stretch, Slight Morph, Replica Wave, Horizon Clasp, Triplet Slice…), apply to all cuts, and spot a matching whoosh/shutter/glitch SFX on each cut.
- **Viewer effect:** Instant professional-feeling cuts; each preset name is a searchable trend unit.
- **When to use:** Photo slideshows, fashion/car montages needing fast polish.
- **Difficulty:** Beginner
- **Apps:** CapCut transitions/effects + Sound FX library
- **Prerequisites:** Timeline cuts, audio spotting.
- **Reel evidence:** Reel evidence: preset searched by name, applied (often Apply to all, e.g. Fluid Clash 0.9s), SFX searched (whoosh/shutter/glitch/cutter) and placed at cuts, repeatedly.
- **Detailed steps:**
  1. Trim clips to beat/pose changes.
  2. Tap transition slot, search preset name, apply to all.
  3. Set duration ~0.5–0.9s.
  4. Audio > Sound FX, search whoosh/shutter/glitch; place at each cut, trim tails.
  5. Preview loudness vs music.
- **Settings:** Fluid Clash 0.9s (evidence); SFX short and low under music [standard practice].
- **Common mistakes:** Preset on every cut becomes monotonous; SFX louder than music; duration eats short clips.
- **Tips:** Alternate two related presets; duck SFX [standard practice].
- **Practice exercise:** Same 5 photos with 3 presets; compare feel.
- **Agent implementability:** Medium — Agent can implement generic wipes/zooms/morph approximations in FFmpeg xfade + SFX placement; exact proprietary presets not reproducible.
- **Source Reels:**
- 2026-12-09 · Triplet Slice transition + glitch SFX · likes 2,633 · comments 566 · plays 135,563 · https://www.instagram.com/reel/Dgu4gtzo9nl/
- 2026-10-21 · Half Slide preset transition + SFX · likes 446 · comments 3 · plays 37,156 · https://www.instagram.com/reel/Dew5qCqIKxG/
- 2026-10-18 · Shake Fade + smooth slow motion · likes 311 · comments 0 · plays 24,038 · https://www.instagram.com/reel/Deo-3xBTW0L/
- 2026-10-17 · Masking Slide transition + whoosh · likes 471 · comments 1 · plays 32,235 · https://www.instagram.com/reel/DemRbzTIibV/
- 2026-10-15 · Light Dissolve cutout transition · likes 438 · comments 2 · plays 31,490 · https://www.instagram.com/reel/DehV-7nMQRX/
- 2026-10-13 · Silhouette Pull preset + whoosh · likes 322 · comments 4 · plays 25,886 · https://www.instagram.com/reel/DecK3USzD3d/
- 2026-10-12 · Vertical Slide cutout transition · likes 870 · comments 10 · plays 50,137 · https://www.instagram.com/reel/DeZe9CgIwQC/
- 2026-10-08 · Flash Puzzle cutout transition · likes 1,080 · comments 4 · plays 53,957 · https://www.instagram.com/reel/DePbYp8I8nz/
- 2026-10-06 · Ripple Wipe preset + swoosh · likes 274 · comments 4 · plays 23,691 · https://www.instagram.com/reel/DeKRMGgIZSh/
- 2026-10-02 · Puzzle Panel / Irregular Panels cutout · likes 280 · comments 0 · plays 24,011 · https://www.instagram.com/reel/Dd_6zZ4Mtbf/
- 2026-09-21 · Mirror Mended cutout animation · likes 229 · comments 2 · plays 20,375 · https://www.instagram.com/reel/Ddjid_es3i2/
- 2026-09-18 · Flash Cutout preset + shutter SFX · likes 1,628 · comments 14 · plays 89,781 · https://www.instagram.com/reel/Ddb51DMMW2H/
- 2026-09-17 · X-Glass preset + shutter SFX · likes 242 · comments 2 · plays 21,659 · https://www.instagram.com/reel/DdZWVt1MNpV/
- 2026-09-14 · Panel Pop preset + shutter SFX · likes 212 · comments 3 · plays 21,020 · https://www.instagram.com/reel/DdRqMbosGM5/
- 2026-09-08 · Sudden cutout slide-up transition · likes 597 · comments 3 · plays 32,877 · https://www.instagram.com/reel/DdCI8tlMXD4/
- 2026-09-07 · Multi-circle reveal cutout · likes 424 · comments 7 · plays 25,548 · https://www.instagram.com/reel/Dc_iQ0soxPm/
- 2026-09-01 · Quarter Block cutout transition · likes 7,486 · comments 49 · plays 407,203 · https://www.instagram.com/reel/DcwF30ro3Zu/
- 2026-08-26 · Mist-spread cutout transition · likes 603 · comments 4 · plays 43,000 · https://www.instagram.com/reel/DcgegRHKphr/
- 2026-08-24 · Replica Wave distortion · likes 632 · comments 1 · plays 34,296 · https://www.instagram.com/reel/DcbR76qM1_7/
- 2026-08-23 · 3-split frame / Curtains Open cutout · likes 5,480 · comments 11 · plays 202,648 · https://www.instagram.com/reel/DcY8BlGsJV0/
- 2026-08-20 · Paste In photo transition · likes 444 · comments 4 · plays 31,534 · https://www.instagram.com/reel/DcRRbfxs0Fa/
- 2026-08-18 · Slight Morph distortion transition · likes 2,472 · comments 31 · plays 173,831 · https://www.instagram.com/reel/DcMAm16oUlZ/
- 2026-08-15 · Flash slow-change white-overlay transition · likes 1,790 · comments 9 · plays 106,793 · https://www.instagram.com/reel/DcEXsaToOm6/
- 2026-08-13 · Flashing Close cutout transition · likes 696 · comments 9 · plays 47,476 · https://www.instagram.com/reel/Db_NV4NsmHC/
- 2026-08-09 · Fluid Clash preset + wind SFX · likes 524 · comments 9 · plays 40,355 · https://www.instagram.com/reel/Db1AUdFohEQ/
- 2026-08-02 · Slanted Slices cutout transition · likes 542 · comments 7 · plays 40,367 · https://www.instagram.com/reel/Dbi1haaMGSJ/
- 2026-08-01 · Horizon Clasp preset transition · likes 171 · comments 2 · plays 26,158 · https://www.instagram.com/reel/DbgSxYRspLN/
- 2026-07-29 · Circular wipe transition · likes 563 · comments 4 · plays 35,797 · https://www.instagram.com/reel/DbYd0wfsnlv/
- 2026-07-27 · Smooth Stretch distortion transition · likes 225 · comments 5 · plays 26,595 · https://www.instagram.com/reel/DbTWznas4kG/

## 10. Beat-sync photo montage (zoom/swing) — OVERLAP

**Overlaps:** Kaushal beat-sync montage; slide/zoom photo movement

- **What:** Auto-generate beat markers, cut photos on beats, add Zoom Swing/zoom-rotation and Overlapping transitions so stills pulse with music.
- **Viewer effect:** Photos feel like a music video; subject grows to fill frame on the drop.
- **When to use:** Bestie, fashion, bike/car photo reels.
- **Difficulty:** Beginner–Intermediate
- **Apps:** CapCut Beats, effects, transitions
- **Prerequisites:** Music beat structure, keyframes.
- **Reel evidence:** Reel evidence: 7 photos, Beats markers aligned (first marker to fourth beat), Zoom Swing on first clip extended, Overlapping to all (2026-12-15); zoom/rotation/opacity/brightness variant (2026-11-10).
- **Detailed steps:**
  1. Add photos + trending audio.
  2. Audio > Beats, generate markers; align first marker to strong beat.
  3. Trim each photo to beat intervals.
  4. Zoom Swing or keyframed zoom+slight rotation per photo.
  5. Overlapping transition to all; slight contrast lift.
- **Settings:** 7 photos in evidence; zoom toward face centre.
- **Common mistakes:** Beat markers off by half-beat; zoom centre on background; photos too short to register.
- **Tips:** Zoom toward eyes/face [standard practice]; keep rotation tiny.
- **Practice exercise:** 7 photos, one song, cuts only on downbeats.
- **Agent implementability:** High — Beat track audio (librosa), cut/scale photos per beat in FFmpeg; face-centre zoom via detection.
- **Source Reels:**
- 2026-12-15 · Beat-sync photo montage, Zoom Swing · likes 2,810 · comments 576 · plays 145,500 · https://www.instagram.com/reel/Dg-UnZSo8ZW/
- 2026-11-10 · Beat-sync zoom photo montage · likes 6,403 · comments 931 · plays 238,095 · https://www.instagram.com/reel/DfkPYafoBUj/
- 2026-09-24 · InVideo stack/multiply effect demo · likes 85 · comments 4 · plays 16,849 · https://www.instagram.com/reel/DdrD2qJMdfA/
- 2026-09-16 · Beat-synced background cycling behind rider cutout · likes 352 · comments 0 · plays 19,261 · https://www.instagram.com/reel/DdWiOJtsKtW/

## 11. Masking wipe transitions (diagonal/horizontal/circle/eye) — OVERLAP

**Overlaps:** Kaushal masking/feathered reveals; eye-masking composite

- **What:** Overlay next clip and animate a shaped mask (rotated horizontal split ~30°, mirror, circle, eye-blink) with feather to wipe between scenes.
- **Viewer effect:** Smooth directional reveal instead of hard cut; eye/circle wipes feel cinematic.
- **When to use:** Nature, travel, anime, portrait transitions.
- **Difficulty:** Intermediate
- **Apps:** CapCut Mask (Horizontal/Mirror/Circle/Rectangle, invert, feather)
- **Prerequisites:** Mask geometry, keyframes.
- **Reel evidence:** Reel evidence: horizontal mask rotated ~30°, feather, position animated (2026-10-25); eye-blink mask with feather/blur (2026-08-27); circular wipe (2026-07-29); framed rectangle window (2026-10-01).
- **Detailed steps:**
  1. Stack clip B as overlay over A.
  2. Mask shape matching reveal direction; rotate if diagonal.
  3. Keyframe mask position across frame; feather edge.
  4. Invert if reveal direction reversed.
  5. Sync whoosh to wipe midpoint [standard practice].
- **Settings:** ~30° diagonal (evidence); feather moderate.
- **Common mistakes:** Hard mask edge; wipe direction fights subject motion; feather reveals ghosting.
- **Tips:** Move mask with subject gaze/motion direction [standard practice].
- **Practice exercise:** Diagonal wipe between two landscapes.
- **Agent implementability:** High — Animated alpha matte (rotated rectangle/circle/ellipse) in FFmpeggeq/alphaextract; feather via blur on matte.
- **Source Reels:**
- 2026-10-25 · Diagonal mask wipe · likes 455 · comments 3 · plays 30,195 · https://www.instagram.com/reel/De7Jcn-IPxj/
- 2026-10-17 · Masking Slide transition + whoosh · likes 471 · comments 1 · plays 32,235 · https://www.instagram.com/reel/DemRbzTIibV/
- 2026-10-10 · Side Slice B&W/colour diagonal strip · likes 11,650 · comments 19 · plays 209,864 · https://www.instagram.com/reel/DeUdd39IUi8/
- 2026-10-01 · Horizontal framed-window background composite · likes 125 · comments 3 · plays 13,785 · https://www.instagram.com/reel/Dd9Uf2ssFjm/
- 2026-09-16 · Beat-synced background cycling behind rider cutout · likes 352 · comments 0 · plays 19,261 · https://www.instagram.com/reel/DdWiOJtsKtW/
- 2026-09-12 · Horizontal mirror cutout B&W-to-colour reveal · likes 18,413 · comments 50 · plays 312,345 · https://www.instagram.com/reel/DdMZPe2MC29/
- 2026-09-07 · Multi-circle reveal cutout · likes 424 · comments 7 · plays 25,548 · https://www.instagram.com/reel/Dc_iQ0soxPm/
- 2026-08-27 · Eye-blink masking transition · likes 312 · comments 2 · plays 24,904 · https://www.instagram.com/reel/DcjNt3FMkJc/
- 2026-07-29 · Circular wipe transition · likes 563 · comments 4 · plays 35,797 · https://www.instagram.com/reel/DbYd0wfsnlv/

## 12. Text-behind-subject layer sandwich — OVERLAP

**Overlaps:** Kaushal masking reveals; text animation presets

- **What:** Duplicate clip, cut out subject, place large text between original background and cutout foreground so letters pass behind the person; optionally keyframe text slide-in.
- **Viewer effect:** Depth illusion: typography lives inside the scene, not on top of it.
- **When to use:** Travel (place name), dance, mountain, intro titles.
- **Difficulty:** Beginner–Intermediate
- **Apps:** CapCut Remove BG, Arrange layers, text
- **Prerequisites:** Layer order, cutout.
- **Reel evidence:** Reel evidence: text added, duplicate cut out, overlay repositioned, Arrange layers puts text behind dancers (2026-09-26); vertical place-name sliding behind subject (2026-08-12); sticker emerging behind baked text (2026-12-02).
- **Detailed steps:**
  1. Base clip bottom.
  2. Add large bold text middle layer.
  3. Duplicate base, Remove BG, overlay cutout top, aligned exactly.
  4. Keyframe text position/scale if revealing.
  5. Check hair/shoulder edges.
- **Settings:** Bold condensed font, large size; exact cutout alignment.
- **Common mistakes:** Cutout offset creates double edge; text too small to read behind subject.
- **Tips:** Choose word related to place/subject; keep subject centred.
- **Practice exercise:** Place-name behind a standing subject.
- **Agent implementability:** High — Segment person, composite text layer between background and person alpha in FFmpeg/Pillow.
- **Source Reels:**
- 2026-12-02 · Sticker-mask text reveal · likes 319 · comments 1 · plays 65,163 · https://www.instagram.com/reel/Dgc2H3lzd5r/
- 2026-10-16 · TRAVELING video-inside-text · likes 304 · comments 0 · plays 20,172 · https://www.instagram.com/reel/DekARnPo5Af/
- 2026-09-26 · Text behind dancing subjects · likes 342 · comments 1 · plays 20,644 · https://www.instagram.com/reel/DdwQp2EsgrP/
- 2026-08-12 · Mountain text behind subject · likes 433 · comments 1 · plays 33,582 · https://www.instagram.com/reel/Db8Yw89sCp7/

## 13. Video-inside-text via bake, splice and chroma key — OVERLAP

**Overlaps:** Kaushal video-inside-text; Sanjay bake-and-reimport effected layer

- **What:** Render animated text on black/white/green, export, reimport as overlay over footage, use Splice Darken/Lighten or Chroma Key so footage shows only inside letters; split halves for split-reveal.
- **Viewer effect:** Title becomes a window into the scene; split halves opening is a strong intro.
- **When to use:** Cinematic intros, travel titles, nature reels.
- **Difficulty:** Intermediate
- **Apps:** CapCut text animation, Splice blend, Chroma Key
- **Prerequisites:** Bake-and-reimport, blend modes.
- **Reel evidence:** Reel evidence: bold text + Dotty Cursor 2.3s exported, overlay with Darken splice, duplicate masked top/bottom halves, Ease In (2026-11-24); TRAVELING zoom-out Cubic In + splice (2026-10-16); NATURE green text chroma intensity ~45 (2026-08-10).
- **Detailed steps:**
  1. Black canvas, huge bold word, entrance animation; export.
  2. New project: footage base, text clip overlay.
  3. Splice Darken (white text) or Chroma Key coloured text.
  4. For split: duplicate overlay, mask top/bottom halves, keyframe apart.
  5. Ease graph for smooth settle.
- **Settings:** Dotty Cursor 2.3s; chroma intensity ~45 (evidence).
- **Common mistakes:** Grey fringe; text not filling frame; blend mode inverted for text colour.
- **Tips:** Export text at final resolution [standard practice]; test brightest frame.
- **Practice exercise:** One-word nature title with split reveal.
- **Agent implementability:** High — Text alpha matte from Pillow font rendering, composite footage through matte; split halves by cropping matte.
- **Source Reels:**
- 2026-11-24 · Split-text video-inside-text intro · likes 2,040 · comments 83 · plays 79,103 · https://www.instagram.com/reel/DgIKaq7ojIt/
- 2026-10-16 · TRAVELING video-inside-text · likes 304 · comments 0 · plays 20,172 · https://www.instagram.com/reel/DekARnPo5Af/
- 2026-08-10 · Zoom-out NATURE video-inside-text · likes 198,651 · comments 490 · plays 3,413,851 · https://www.instagram.com/reel/Db3ae5QMn4u/
- 2026-12-17 · Single-photo aesthetic: cutout + old footage + noise + lyric graphic · likes 76,483 · comments 6,710 · plays 3,368,370 · https://www.instagram.com/reel/DhDgvEHTjbo/

## 14. Colour/glow filter-stack formulas with HSL — OVERLAP

**Overlaps:** Kaushal colour/filters/glow/curves; Justin halation/light leaks

- **What:** Stack named filters/effects in a fixed recipe with numeric sliders: e.g. HD Pet + Backlight Fix + Dreamy Glow (Glow 63/Range 53/Size 27); or HD Upscale + Love City 2 + Clear II + HSL green hue -100/sat +47/light +10 + Radial Blur 2.
- **Viewer effect:** Flat phone footage becomes dreamy, warm, 'new iPhone' cinematic in under a minute.
- **When to use:** Outdoor portraits, saree/fashion, greenery footage.
- **Difficulty:** Beginner
- **Apps:** CapCut Filters/Effects/Adjust HSL
- **Prerequisites:** Basic colour vocabulary.
- **Reel evidence:** Reel evidence: exact slider values above from captions/understanding (2026-12-11, 2026-10-31); selective-colour Insert Subject (2026-10-05); B&W-to-colour cutouts (2026-09-05, 2026-10-10).
- **Detailed steps:**
  1. Apply filters in recipe order, moderate intensity.
  2. Add glow/radial blur effect; set sliders to recipe values.
  3. HSL: shift dominant background hue, lift saturation/lightness.
  4. Compare before/after; protect skin tones [standard practice].
  5. Save as preset if app allows [standard practice].
- **Settings:** Glow 63, Range 53, Size 27; HSL green -100/+47/+10 (evidence).
- **Common mistakes:** Over-glow washes face; HSL shift makes skin green/yellow; stacking order changes result.
- **Tips:** Dial back 20% for darker skin/indoors [standard practice]; check on phone brightness.
- **Practice exercise:** Apply recipe to 3 lighting conditions; note adjustments.
- **Agent implementability:** Medium — Approximate with FFmpeg eq/huesaturation/gblur screen-blend glow; exact CapCut filters proprietary, but look is reproducible in spirit.
- **Source Reels:**
- 2026-12-11 · Dreamy Glow filter stack · likes 1,046 · comments 146 · plays 93,999 · https://www.instagram.com/reel/Dg0EyY-TRBc/
- 2026-10-31 · Dreamy cinematic filter/HSL/radial blur stack · likes 64,176 · comments 4,861 · plays 2,033,635 · https://www.instagram.com/reel/DfKabXKMu-M/
- 2026-12-17 · Single-photo aesthetic: cutout + old footage + noise + lyric graphic · likes 76,483 · comments 6,710 · plays 3,368,370 · https://www.instagram.com/reel/DhDgvEHTjbo/
- 2026-10-05 · Insert Subject selective-colour effect · likes 304 · comments 2 · plays 26,400 · https://www.instagram.com/reel/DeHuVBnMzky/
- 2026-09-05 · B&W cutout transition · likes 282 · comments 3 · plays 24,199 · https://www.instagram.com/reel/Dc6g0SOswYo/
- 2026-10-10 · Side Slice B&W/colour diagonal strip · likes 11,650 · comments 19 · plays 209,864 · https://www.instagram.com/reel/DeUdd39IUi8/

## 15. Translucent overlay blend (flower / old footage / noise) — OVERLAP

**Overlaps:** Kaushal splice/blend/opacity; Sanjay particle/environment VFX overlays

- **What:** Full-screen overlay clip (pink lilies, old-footage texture, noise) at reduced opacity over portrait footage.
- **Viewer effect:** Dreamy, romantic, vintage texture without reshooting.
- **When to use:** Aesthetic portrait, devotional, nostalgic edits.
- **Difficulty:** Beginner
- **Apps:** CapCut Overlay + Opacity
- **Prerequisites:** Opacity, layer order.
- **Reel evidence:** Reel evidence: flower overlay full screen at 57% opacity (2026-12-06); Old Footage + Noise 2 tracks over cutout photo (2026-12-17).
- **Detailed steps:**
  1. Base portrait clip.
  2. Add overlay video full-screen, stretch to duration.
  3. Opacity ~50–60% (57% evidence).
  4. Blend/splice if overlay has black/white background [standard practice].
  5. Keep face readable; lower opacity over eyes if needed.
- **Settings:** 57% opacity (evidence).
- **Common mistakes:** Overlay hides expression; loop seam visible; overlay motion distracts.
- **Tips:** Choose slow overlay motion; fade overlay in/out [standard practice].
- **Practice exercise:** Flower overlay at 30/57/80% compare.
- **Agent implementability:** High — FFmpeg blend/screen with opacity; generate noise/grain procedurally.
- **Source Reels:**
- 2026-12-06 · Translucent flower overlay · likes 8,044 · comments 7,276 · plays 852,609 · https://www.instagram.com/reel/DgnLVfvKo8u/
- 2026-12-17 · Single-photo aesthetic: cutout + old footage + noise + lyric graphic · likes 76,483 · comments 6,710 · plays 3,368,370 · https://www.instagram.com/reel/DhDgvEHTjbo/
- 2026-10-13 · Silhouette Pull preset + whoosh · likes 322 · comments 4 · plays 25,886 · https://www.instagram.com/reel/DecK3USzD3d/

## 16. AI image transformation prompts (ChatGPT/Gemini photo edits) — OVERLAP

**Overlaps:** Justin AI image workflows; Kaushal AI replacement/generation

- **What:** Upload personal photo to ChatGPT/Gemini with a style prompt (glowing aesthetic, 1980s cinema portrait, matching hoodie couple, Independence Day poster, sky replacement, superhero look) and iterate.
- **Viewer effect:** Studio/poster looks from a selfie in seconds; highly shareable.
- **When to use:** Profile photos, festival posters, couple edits, sky fixes.
- **Difficulty:** Beginner
- **Apps:** ChatGPT / Gemini image generation
- **Prerequisites:** Prompt writing, photo selection.
- **Reel evidence:** Reel evidence: six reels showing upload + prompt + generated results in these styles (Aug–Sep 2026). Prompts themselves often gated behind comments — not reproduced here.
- **Detailed steps:**
  1. Pick clear, front-lit photo.
  2. Prompt: subject preservation + style + lighting + background + aspect ratio [standard practice].
  3. Generate variants; pick best face likeness.
  4. Upscale/crop to 4:5 or 9:16 [standard practice].
  5. Disclose AI edit where appropriate [standard practice].
- **Settings:** Photorealistic, preserve face/identity wording in evidence summaries.
- **Common mistakes:** Face drift; extra fingers/text gibberish; style overwhelms identity.
- **Tips:** Ask for one change at a time; keep original clothing/pose anchors [standard practice].
- **Practice exercise:** Same photo in vintage, poster and sky-replace styles.
- **Agent implementability:** Medium — Agent can call image-edit APIs with structured prompts; quality/likeness depends on model, needs human pick.
- **Source Reels:**
- 2026-09-13 · ChatGPT glowing aesthetic photo · likes 188 · comments 21 · plays 37,215 · https://www.instagram.com/reel/DdPDaSfIP3T/
- 2026-09-11 · ChatGPT 1980s portrait · likes 69 · comments 3 · plays 15,979 · https://www.instagram.com/reel/DdJ8U51y7yI/
- 2026-08-25 · ChatGPT couple hoodie photo · likes 94 · comments 3 · plays 19,669 · https://www.instagram.com/reel/Dcd9-8mMYa0/
- 2026-08-14 · ChatGPT Independence Day poster · likes 127 · comments 62 · plays 20,189 · https://www.instagram.com/reel/DcBpWbLs0mi/
- 2026-08-07 · ChatGPT sky replacement · likes 144 · comments 26 · plays 19,343 · https://www.instagram.com/reel/DbvrGTRs4sO/
- 2026-08-03 · Gemini Spider-Man look photo · likes 56 · comments 0 · plays 18,515 · https://www.instagram.com/reel/DblXBp9MtCf/

## 17. AI video generation from reference identity + motion — OVERLAP

**Overlaps:** Kaushal AI replacement/generation; Premiere Gal pose match-cut AI locations; Steven frame-anchored continuation

- **What:** Feed reference photo (identity) plus reference video/prompt (motion, scene) to Google Flow/Gemini/Omni: recreate walk/pose timing with new face, Diwali fireworks slow-mo, toy-to-real car, FPV drone from villa photo, two-person cinematic meeting.
- **Viewer effect:** Impossible/cinematic shots from one photo; viral transition material.
- **When to use:** Flex/aura edits, festival greetings, car/drone showcases.
- **Difficulty:** Intermediate
- **Apps:** Google Flow, Gemini Flash video, Omni Reference
- **Prerequisites:** Prompting, reference selection, credits/settings.
- **Reel evidence:** Reel evidence: Flow 720p/10s, prompt preserving movement/timing with new face (2026-11-30); photo + fireworks reference video + prompt (2026-11-06); villa photo to FPV drone (2026-08-16).
- **Detailed steps:**
  1. Choose sharp identity photo + clear motion reference.
  2. Prompt: preserve pose/timing/camera, change identity/scene, list negatives (extra people/text/logos) as seen on screen.
  3. Set 9:16, duration, resolution; generate.
  4. Pick take with stable face/hands; trim to best seconds.
  5. Finish in CapCut: speed, flash, music [standard practice].
- **Settings:** 720p, 10s, 9:16 options shown (evidence).
- **Common mistakes:** Face morphing mid-clip; physics errors; prompt too vague; credit burn on retries.
- **Tips:** Short 4–6s generations, one action per prompt [standard practice].
- **Practice exercise:** One photo, one walking reference, compare two prompts.
- **Agent implementability:** Medium — Agent can orchestrate video-gen APIs + trim/grade; generation quality external, needs take selection.
- **Source Reels:**
- 2026-11-30 · Google Flow identity recreation from photo · likes 328 · comments 117 · plays 32,386 · https://www.instagram.com/reel/DgXuMMzILSo/
- 2026-11-06 · Gemini Diwali photo-to-video · likes 894 · comments 850 · plays 59,260 · https://www.instagram.com/reel/DfZ8TmEzvlY/
- 2026-10-26 · Gemini toy-to-real car transition · likes 435 · comments 167 · plays 30,996 · https://www.instagram.com/reel/De9iSO1IlLI/
- 2026-09-23 · Gemini car clip + CapCut speed curve/flash · likes 158 · comments 11 · plays 17,552 · https://www.instagram.com/reel/DdoyDDXsNHM/
- 2026-08-16 · Gemini FPV drone video from villa photo · likes 47 · comments 0 · plays 14,497 · https://www.instagram.com/reel/DcGqOIYokc0/
- 2026-08-06 · Omni Reference cinematic AI video · likes 84 · comments 3 · plays 18,869 · https://www.instagram.com/reel/Dbs8LmzM_N0/

## 18. AI agent auto-editing demos (InVideo) — OVERLAP

**Overlaps:** Kaushal AI auto-editing; Premiere Gal voice-guided generative SFX / two-stage prompt compilation (Steven)

- **What:** Prompt an in-editor AI agent with reference image + detailed shot list/timing; agent returns edited/generated sequence (firestorm, construction timelapse, astral projection, kinetic lyrics, grid/stack effects).
- **Viewer effect:** Whole edit generated from a prompt; showcases rather than manual tutorials in this profile.
- **When to use:** Promotional demos, VFX concepts, lyric videos.
- **Difficulty:** Beginner
- **Apps:** InVideo Editor AI agent
- **Prerequisites:** Prompt/shot-list writing.
- **Reel evidence:** Reel evidence: reference image + 30s photorealistic shot-order prompt, agent analysis, 1080p result with timing drift noted on screen (2026-09-29); grid/stack/lyric demos show labelled agent-built timelines.
- **Detailed steps:**
  1. Write shot list with order, framing, action, timing.
  2. Attach reference image(s).
  3. Send to agent; review draft.
  4. Ask for revisions on timing/text [standard practice].
  5. Export; fix captions/music manually if needed.
- **Settings:** 30s, 1080p, 16:9 in firestorm evidence; vertical for Reels [standard practice].
- **Common mistakes:** Timing drift, unwanted generated audio/music (noted in evidence), generic look.
- **Tips:** Specify no-music/no-text negatives; keep shots few [standard practice].
- **Practice exercise:** Prompt a 10s 3-shot sequence; log drift.
- **Agent implementability:** Medium — Agent-to-agent: this is the user's own agent pattern — shot-list JSON to generation/edit tools with review loop.
- **Source Reels:**
- 2026-10-14 · InVideo AI car reveal showcase · likes 61 · comments 2 · plays 23,892 · https://www.instagram.com/reel/Dee1c7Zsxg0/
- 2026-10-09 · InVideo car grid showcase · likes 90 · comments 3 · plays 27,003 · https://www.instagram.com/reel/DeR3ZOQI122/
- 2026-09-30 · InVideo grid puzzle reveal showcase · likes 44 · comments 4 · plays 18,899 · https://www.instagram.com/reel/Dd6zHrvszBr/
- 2026-09-29 · InVideo AI agent firestorm prompt demo · likes 48 · comments 2 · plays 16,290 · https://www.instagram.com/reel/Dd4TOmYM9G_/
- 2026-09-28 · InVideo AI kinetic-lyric demo · likes 115 · comments 0 · plays 18,188 · https://www.instagram.com/reel/Dd1og0GsQic/
- 2026-09-27 · InVideo magic construction AI demo · likes 46 · comments 1 · plays 21,188 · https://www.instagram.com/reel/DdzRJvUM7Wy/
- 2026-09-25 · InVideo astral-projection VFX demo · likes 70 · comments 0 · plays 14,675 · https://www.instagram.com/reel/DduDulhMMaa/
- 2026-09-24 · InVideo stack/multiply effect demo · likes 85 · comments 4 · plays 16,849 · https://www.instagram.com/reel/DdrD2qJMdfA/

## 19. Trending template application with smooth slow motion — OVERLAP

**Overlaps:** Kaushal scrolling-strip/calendar templates; Premiere Gal search-by-song

- **What:** Search CapCut templates by trend/song name, insert own clip, apply Smooth slow motion (~50%), export AI Ultra HD.
- **Viewer effect:** Instant trending lyric/aesthetic reel with minimal skill.
- **When to use:** Lyric reels, face-tracking trends, quality-upscale trend.
- **Difficulty:** Beginner
- **Apps:** CapCut Templates
- **Prerequisites:** Trend identification, clip selection.
- **Reel evidence:** Reel evidence: template searched by song name, 3s clip inserted, Smooth slow motion ~50%, AI Ultra HD export (2026-11-11); similar 2026-10-03, 2026-08-05.
- **Detailed steps:**
  1. Find exact template by trend/song search.
  2. Insert clip matching template duration/pose.
  3. Smooth slow motion ~50% if template expects it.
  4. Export AI Ultra HD/1080p.
- **Settings:** ~50% smooth slow-mo (evidence).
- **Common mistakes:** Wrong template clone; clip pose mismatches template text timing.
- **Tips:** Pre-condition clip ratio/duration (see NEW skill 3).
- **Practice exercise:** One template, two different clips.
- **Agent implementability:** Low — Templates are proprietary/in-app; agent can only recreate look manually.
- **Source Reels:**
- 2026-12-13 · 2026/2027 template with 3:4 pre-crop · likes 449 · comments 59 · plays 39,081 · https://www.instagram.com/reel/Dg5LieYTL8-/
- 2026-11-11 · Lyric template + smooth slow motion · likes 652 · comments 267 · plays 70,527 · https://www.instagram.com/reel/Dfm0Y3JTA0Y/
- 2026-10-07 · Face-motion tracking template · likes 61 · comments 4 · plays 13,834 · https://www.instagram.com/reel/DeMtQP1IoOR/
- 2026-10-03 · Trending song template + slow motion · likes 280 · comments 7 · plays 25,842 · https://www.instagram.com/reel/DeCfDEDM7g_/
- 2026-08-05 · 144p-to-4K template upscale · likes 256 · comments 2 · plays 30,778 · https://www.instagram.com/reel/DbqlPBisv2w/

## 20. Auto Reframe horizontal to vertical with subject tracking — OVERLAP

**Overlaps:** Premiere Gal AI reframe/outpainting

- **What:** CapCut Auto Reframe to 9:16 automatically tracks subject in horizontal movie/drama clip; adjust camera movement speed and manual resize.
- **Viewer effect:** Full-screen vertical drama/movie clips for Reels without manual keyframing.
- **When to use:** Movie scenes, drama clips, landscape footage repurposing.
- **Difficulty:** Beginner
- **Apps:** CapCut Auto Reframe
- **Prerequisites:** Aspect ratios.
- **Reel evidence:** Reel evidence: horizontal clip, Auto Reframe 9:16, camera speed adjusted, manual resize to keep subject framed (2026-11-27).
- **Detailed steps:**
  1. Import horizontal clip; set project 9:16.
  2. Auto Reframe; let tracking analyse.
  3. Adjust movement speed (slower = calmer).
  4. Manual resize/reposition where subject exits frame.
  5. Export 1080x1920 [standard practice].
- **Settings:** 9:16 target (evidence).
- **Common mistakes:** Tracking jumps between faces in crowd; over-zoom loses context.
- **Tips:** Split clip at shot changes before reframing [standard practice].
- **Practice exercise:** Reframe a two-person dialogue clip.
- **Agent implementability:** High — Face/person detection + smoothed crop window in FFmpeg; standard agent task.
- **Source Reels:**
- 2026-11-27 · Auto Reframe horizontal to 9:16 · likes 4,984 · comments 417 · plays 335,130 · https://www.instagram.com/reel/DgP_xpSTCVD/

## 21. AI camera/face motion tracking — OVERLAP

**Overlaps:** Justin AI Object Mask tracking

- **What:** CapCut Track > Body/Face: AI keeps dancer/face centred, with Rotate and Blur canvas settings; or face-motion template with smooth slow motion.
- **Viewer effect:** Static dance clip feels like a camera operator following every move.
- **When to use:** Dance, fashion walk, face close-ups.
- **Difficulty:** Beginner
- **Apps:** CapCut AI Camera Tracking / templates
- **Prerequisites:** Clip selection.
- **Reel evidence:** Reel evidence: Track Body, progress to completion, Rotate 100, Blur canvas enabled, frame follows dancer (2026-11-01); face template variant (2026-10-07).
- **Detailed steps:**
  1. Import clip with clear full body/face.
  2. Effects/Track > Body or Face; run tracking.
  3. Rotate ~100 and Blur canvas as in evidence; tune to taste.
  4. Preview edges for blur-canvas artefacts.
  5. Export.
- **Settings:** Rotate 100, Blur canvas on (evidence).
- **Common mistakes:** Tracking loses subject on spins; blur canvas smears background unnaturally.
- **Tips:** Use plain background, keep subject in frame while shooting [standard practice].
- **Practice exercise:** Track a walking clip vs dance clip.
- **Agent implementability:** High — Pose/face tracking (MediaPipe) + smoothed crop/rotation in FFmpeg.
- **Source Reels:**
- 2026-11-01 · AI body camera tracking · likes 11,134 · comments 6,223 · plays 1,175,138 · https://www.instagram.com/reel/DfNRpdHsF7j/
- 2026-10-07 · Face-motion tracking template · likes 61 · comments 4 · plays 13,834 · https://www.instagram.com/reel/DeMtQP1IoOR/

## 22. Privacy face blur via isolated face cutout layer — OVERLAP

**Overlaps:** Kaushal privacy face-blur

- **What:** Duplicate clip, custom-cutout only the face, apply Blur effect to that layer so blur follows face without manual keyframes (emoji alternative shown first).
- **Viewer effect:** Identity hidden smoothly and naturally in public footage.
- **When to use:** Privacy, bystanders, minors, client confidentiality.
- **Difficulty:** Beginner–Intermediate
- **Apps:** CapCut Customized cutout + Blur effect
- **Prerequisites:** Cutout, layer alignment.
- **Reel evidence:** Reel evidence: emoji approach rejected, duplicate, customized cutout isolates face, Blur applied to isolated layer tracking face (2026-11-19).
- **Detailed steps:**
  1. Duplicate clip as overlay.
  2. Customized cutout brush only face region.
  3. Apply Blur effect targeted to face layer; strength to anonymise.
  4. Check profile turns/occlusions frame by frame [standard practice].
  5. Export; verify no unblurred frames.
- **Settings:** Blur strong enough to defeat recognition [standard practice].
- **Common mistakes:** Face turns break cutout; blur too weak; edges reveal skin/hair identifiers.
- **Tips:** Expand mask slightly beyond face [standard practice]; review full clip.
- **Practice exercise:** Blur a walking subject in a test clip.
- **Agent implementability:** High — Face detection/tracking + gaussian blur/pixelate region in FFmpeg/OpenCV; verify every frame.
- **Source Reels:**
- 2026-11-19 · Moving face blur via cutout layer · likes 914 · comments 97 · plays 67,351 · https://www.instagram.com/reel/Df7WuPSoAq9/

## 23. Fake rolling wheel on a static car — OVERLAP

**Overlaps:** Sanjay masked-region wheel animation

- **What:** Duplicate static car clip, circle-mask the tyre, place masked layer under main clip, keyframe slight zoom-out, duplicate/repeat to simulate rolling.
- **Viewer effect:** Parked car appears to roll; showroom clip becomes dynamic.
- **When to use:** Car edits from photos/showroom clips.
- **Difficulty:** Intermediate
- **Apps:** CapCut Mask Circle, Duplicate, keyframes
- **Prerequisites:** Masking, keyframes.
- **Reel evidence:** Reel evidence: duplicate, Mask Circle sized to tyre, overlay under main, start/end keyframes, slight zoom out, duplicate overlay repeatedly (2026-11-17).
- **Detailed steps:**
  1. Static side-profile car clip/photo.
  2. Duplicate; circle mask exactly on tyre.
  3. Masked layer as overlay under main clip.
  4. Keyframe scale slightly out across short segment.
  5. Duplicate segment to extend rolling illusion; add motion blur/background move [standard practice].
- **Settings:** Circle mask = tyre diameter; small zoom change.
- **Common mistakes:** Wheel spokes static look fake on close inspection; mask includes arch/background.
- **Tips:** Keep shot short, add camera shake/road movement [standard practice].
- **Practice exercise:** Animate one wheel, then both.
- **Agent implementability:** Medium — Rotate segmented wheel disc around hub in OpenCV — actually more realistic than zoom trick; needs clean wheel segmentation.
- **Source Reels:**
- 2026-11-17 · Static car wheel rolling fake · likes 1,055 · comments 133 · plays 76,866 · https://www.instagram.com/reel/Df2PbSnzCrV/

## 24. Multi-panel / stack / carousel layouts — OVERLAP

**Overlaps:** Justin split-screen/rounded layouts; Kaushal movie carousel/curved panels; scrolling-strip templates

- **What:** Duplicate one clip/photo into panels: diary-frame vertical strip, 3-layer 16:9 stack at 0.4x slow-mo, panel-pop/quarter-block/slanted slices, grid puzzle, stack-multiply trailing copies, 3D carousel duplicates with circular mask.
- **Viewer effect:** One photo/clip fills frame with designed, moving geometry.
- **When to use:** Client photos, fashion, car grid, devotional images.
- **Difficulty:** Intermediate
- **Apps:** CapCut Duplicate/Crop/Overlay/Animations; InVideo grid/stack
- **Prerequisites:** Layer management, crop ratios.
- **Reel evidence:** Reel evidence: diary strip duplicates stacked vertically (2026-11-21); 3-layer crop 16:9, speed 0.4x, beat-matched lengths (2026-09-20); carousel duplicates aligned at keyframes + black overlay circular mask (2026-08-29).
- **Detailed steps:**
  1. Decide panel geometry (strip/stack/grid/carousel).
  2. Duplicate clip per panel; crop each to panel ratio (e.g. 16:9).
  3. Position panels; offset animation/keyframes per panel.
  4. Slow-mo 0.4x and beat-match lengths if stacked video.
  5. Add cutout foreground/text to break grid [standard practice].
- **Settings:** 0.4x slow-mo, 16:9 panels (evidence).
- **Common mistakes:** Panel seams misaligned; same motion in all panels looks cloned; text unreadable.
- **Tips:** Offset panel start times; vary crop focus per panel [standard practice].
- **Practice exercise:** 3-layer stack from one dance clip.
- **Agent implementability:** High — FFmpeg crop/stack/hstack/vstack with per-panel offsets; carousel via perspective transforms.
- **Source Reels:**
- 2026-11-21 · Diary-frame vertical photo-strip memory film · likes 671 · comments 121 · plays 41,465 · https://www.instagram.com/reel/DgAjnopznSB/
- 2026-11-09 · Multi-panel photo reel + Player 3 + cutout foreground · likes 15,578 · comments 3,165 · plays 630,603 · https://www.instagram.com/reel/DfhrR4ksp5a/
- 2026-10-09 · InVideo car grid showcase · likes 90 · comments 3 · plays 27,003 · https://www.instagram.com/reel/DeR3ZOQI122/
- 2026-10-02 · Puzzle Panel / Irregular Panels cutout · likes 280 · comments 0 · plays 24,011 · https://www.instagram.com/reel/Dd_6zZ4Mtbf/
- 2026-09-30 · InVideo grid puzzle reveal showcase · likes 44 · comments 4 · plays 18,899 · https://www.instagram.com/reel/Dd6zHrvszBr/
- 2026-09-24 · InVideo stack/multiply effect demo · likes 85 · comments 4 · plays 16,849 · https://www.instagram.com/reel/DdrD2qJMdfA/
- 2026-09-20 · 3-layer stacked slow-motion layout · likes 291 · comments 0 · plays 27,270 · https://www.instagram.com/reel/DdgxcqlstOG/
- 2026-09-14 · Panel Pop preset + shutter SFX · likes 212 · comments 3 · plays 21,020 · https://www.instagram.com/reel/DdRqMbosGM5/
- 2026-09-01 · Quarter Block cutout transition · likes 7,486 · comments 49 · plays 407,203 · https://www.instagram.com/reel/DcwF30ro3Zu/
- 2026-08-29 · 3D carousel duplicated panels · likes 400 · comments 3 · plays 23,615 · https://www.instagram.com/reel/Dcoapa8MK3I/
- 2026-08-23 · 3-split frame / Curtains Open cutout · likes 5,480 · comments 11 · plays 202,648 · https://www.instagram.com/reel/DcY8BlGsJV0/
- 2026-08-02 · Slanted Slices cutout transition · likes 542 · comments 7 · plays 40,367 · https://www.instagram.com/reel/Dbi1haaMGSJ/

## 25. Smoke depth-map silhouette transition — OVERLAP

**Overlaps:** Kaushal depth-graph silhouette

- **What:** Use AI depth tool to turn subject into depth silhouette, add smoke styling, transition between poses/players.
- **Viewer effect:** Subject dissolves into smoky depth ghost — sports-edit staple.
- **When to use:** Football/sports, dramatic portrait transitions.
- **Difficulty:** Intermediate
- **Apps:** Mobile AI depth tool in CapCut-style editor
- **Prerequisites:** Depth maps, masking.
- **Reel evidence:** Reel evidence: smoke-style depth-map silhouette of a footballer using AI depth tool (2026-08-28); limited detail in stored understanding.
- **Detailed steps:**
  1. Generate depth map of subject clip [standard practice].
  2. Threshold/grade depth to silhouette.
  3. Add smoke overlay masked by silhouette [standard practice].
  4. Crossfade/wipe to next clip through silhouette.
- **Settings:** High-contrast depth; smoke opacity moderate [standard practice].
- **Common mistakes:** Depth edges noisy around hair/arms; smoke hides subject too long.
- **Tips:** Use clean background footage [standard practice].
- **Practice exercise:** Silhouette transition between two poses.
- **Agent implementability:** Medium — Monocular depth model (MiDaS/Depth Anything) + smoke texture composite; feasible agent pipeline.
- **Source Reels:**
- 2026-08-28 · Smoke depth-map silhouette · likes 122 · comments 4 · plays 15,288 · https://www.instagram.com/reel/Dclwkz-sTkl/

## 26. Speed ramping / smooth slow motion — OVERLAP

**Overlaps:** Kaushal speed ramping; reverse/unlink

- **What:** Curve-based smooth slow motion, 0.4x stack clips, ~50% template slow-mo, flash slow-change with white overlay keyframes.
- **Viewer effect:** Dreamy slow poses, beat-drop emphasis, flash transitions.
- **When to use:** Fashion, dance, car, template reels.
- **Difficulty:** Beginner–Intermediate
- **Apps:** CapCut Speed curves / Smooth slow motion
- **Prerequisites:** Frame rate awareness.
- **Reel evidence:** Reel evidence: smooth slow-mo ~50% (2026-11-11), 0.4x (2026-09-20), curve slow-mo + Shake Fade (2026-10-18), white-overlay flash keyframes (2026-08-15).
- **Detailed steps:**
  1. Shoot/import highest fps available [standard practice].
  2. Speed > Curve or Smooth slow motion; set 0.4–0.5x section.
  3. Keyframe white overlay opacity for flash change.
  4. Sync slow section to lyric/beat.
- **Settings:** 0.4x / ~50% (evidence).
- **Common mistakes:** Low-fps source judders; optical-flow artefacts on hands/hair.
- **Tips:** Keep slow sections short; add motion blur [standard practice].
- **Practice exercise:** Ramp into a pose hold on beat.
- **Agent implementability:** High — FFmpeg setpts/minterpolate; white flash overlay trivial.
- **Source Reels:**
- 2026-11-11 · Lyric template + smooth slow motion · likes 652 · comments 267 · plays 70,527 · https://www.instagram.com/reel/Dfm0Y3JTA0Y/
- 2026-10-18 · Shake Fade + smooth slow motion · likes 311 · comments 0 · plays 24,038 · https://www.instagram.com/reel/Deo-3xBTW0L/
- 2026-10-03 · Trending song template + slow motion · likes 280 · comments 7 · plays 25,842 · https://www.instagram.com/reel/DeCfDEDM7g_/
- 2026-09-23 · Gemini car clip + CapCut speed curve/flash · likes 158 · comments 11 · plays 17,552 · https://www.instagram.com/reel/DdoyDDXsNHM/
- 2026-09-20 · 3-layer stacked slow-motion layout · likes 291 · comments 0 · plays 27,270 · https://www.instagram.com/reel/DdgxcqlstOG/
- 2026-08-15 · Flash slow-change white-overlay transition · likes 1,790 · comments 9 · plays 106,793 · https://www.instagram.com/reel/DcEXsaToOm6/

## 27. Export quality / AI UHD upscale workflow — OVERLAP

**Overlaps:** Kaushal export/AI enhancement

- **What:** Export at AI Ultra HD/1080p; 144p-to-4K template trend applies enhancement template then exports upscaled result.
- **Viewer effect:** Crisp uploads, less Instagram compression damage.
- **When to use:** All reels, especially photo montages and templates.
- **Difficulty:** Beginner
- **Apps:** CapCut AI Ultra HD export, enhancement templates
- **Prerequisites:** Resolution/bitrate basics.
- **Reel evidence:** Reel evidence: AI Ultra HD exports repeatedly; 144p-to-4K template selected, applied to dance clip, exported (2026-08-05).
- **Detailed steps:**
  1. Finish edit at 1080x1920 timeline [standard practice].
  2. Export AI Ultra HD / 1080p, high bitrate.
  3. Check file on phone before upload [standard practice].
  4. Upload on strong connection [standard practice].
- **Settings:** 1080p minimum (evidence).
- **Common mistakes:** Upscaling cannot invent detail; over-sharpening halos; huge files recompressed anyway.
- **Tips:** Source quality first; avoid re-exporting exports [standard practice].
- **Practice exercise:** Export same edit 720p vs AI UHD, compare after upload.
- **Agent implementability:** Medium — FFmpeg lanczos + sharpen/denoise; true AI upscale needs model (Real-ESRGAN) — feasible but heavy.
- **Source Reels:**
- 2026-11-11 · Lyric template + smooth slow motion · likes 652 · comments 267 · plays 70,527 · https://www.instagram.com/reel/Dfm0Y3JTA0Y/
- 2026-11-09 · Multi-panel photo reel + Player 3 + cutout foreground · likes 15,578 · comments 3,165 · plays 630,603 · https://www.instagram.com/reel/DfhrR4ksp5a/
- 2026-08-05 · 144p-to-4K template upscale · likes 256 · comments 2 · plays 30,778 · https://www.instagram.com/reel/DbqlPBisv2w/

## 28. Object/logo pop-out cutout scale animation — OVERLAP

**Overlaps:** Kaushal cutout/background change/stroke; clone/dual video

- **What:** Custom-brush isolate a small object (car logo, shoe) or person, layer over scene, keyframe scale/position with Flow 2/Quad Ease so it floats toward viewer while background zooms.
- **Viewer effect:** Badge/product/person leaps out of frame — premium car/product feel.
- **When to use:** Car logos, sneakers, devotional/fashion pop-ups, character intros.
- **Difficulty:** Intermediate
- **Apps:** CapCut Customized cutout, keyframes, Graphs
- **Prerequisites:** Precise cutout, easing.
- **Reel evidence:** Reel evidence: logo custom-removed, overlay on black, main clip duplicated/scaled, keyframes + Flow 2 (2026-10-24); shoe cutout swipe + Quad Ease (2026-12-21); layered intro photos with Ease Out, durations 2.85/2.15/1.5s (2026-07-30).
- **Detailed steps:**
  1. Custom brush isolate object tightly.
  2. Overlay aligned to original position/size.
  3. Keyframe scale up + slight position drift; Flow 2/Quad Ease.
  4. Simultaneously scale background clip opposite direction for parallax [standard practice].
  5. Add shadow/glow under object [standard practice].
- **Settings:** Flow 2 / Quad Ease (evidence).
- **Common mistakes:** Brush includes background pixels; scale centre off-object; no shadow = floating sticker.
- **Tips:** Zoom in for brush work; feather edge 1–2px [standard practice].
- **Practice exercise:** Logo pop-out on a car rear shot.
- **Agent implementability:** High — Segment object, animate scale/position with easing curves in FFmpeg; add drop shadow.
- **Source Reels:**
- 2026-12-21 · Smooth cutout transition (shoe) · likes 204 · comments 7 · plays 16,864 · https://www.instagram.com/reel/DhNyTn0o1N7/
- 2026-10-24 · Car logo pop-out · likes 4,509 · comments 538 · plays 185,900 · https://www.instagram.com/reel/De4oYXRIUpj/
- 2026-08-31 · Cutout pop-up over B&W background · likes 14,935 · comments 14 · plays 343,650 · https://www.instagram.com/reel/DctRyYbMM5r/
- 2026-08-17 · Car freeze cutout transition · likes 8,109 · comments 23 · plays 273,799 · https://www.instagram.com/reel/DcJfapkMfVP/
- 2026-07-30 · Layered character intro poster · likes 482 · comments 3 · plays 29,836 · https://www.instagram.com/reel/DbbQQpeM_TD/

## 29. Subject-locked background cycling on the beat — OVERLAP

**Overlaps:** Kaushal beat-sync + cutout; masking reveals

- **What:** Cut out rider/subject once, keep them centred, cycle background clips behind them revealed by horizontal mirror mask wipe timed to beats.
- **Viewer effect:** Subject rides through rapidly changing worlds without moving camera.
- **When to use:** Bike/car, travel, fashion background-swap reels.
- **Difficulty:** Intermediate
- **Apps:** CapCut Overlay, Remove BG, Mask Horizontal Mirror
- **Prerequisites:** Cutout, beat cutting, masking.
- **Reel evidence:** Reel evidence: multiple background clips added, rider duplicated and cut out, horizontal mirror mask adjusted, backgrounds cycle mountains/desert/sky on beat while rider stays centred (2026-09-16).
- **Detailed steps:**
  1. Cut out subject from hero clip; top layer.
  2. Stack background clips beneath, trimmed to beats.
  3. Mirror mask wipe at each background change.
  4. Keep subject scale/position locked; add shadow [standard practice].
- **Settings:** Beat-length backgrounds; mask line horizontal (evidence).
- **Common mistakes:** Lighting mismatch subject vs backgrounds; mask line visible; subject edge halo.
- **Tips:** Grade backgrounds to subject lighting [standard practice].
- **Practice exercise:** Rider/person over 4 landscapes on beats.
- **Agent implementability:** High — Segment subject once, composite over beat-cut backgrounds with animated matte wipe.
- **Source Reels:**
- 2026-09-16 · Beat-synced background cycling behind rider cutout · likes 352 · comments 0 · plays 19,261 · https://www.instagram.com/reel/DdWiOJtsKtW/

## 30. Diagonal selective-colour side-slice strip — OVERLAP

**Overlaps:** Kaushal masking + colour; Justin RGB split/CRT (adjacent)

- **What:** Duplicate clip desaturated to B&W, diagonal Mirror mask reveals colour version as a moving strip; second masked black overlay sharpens strip edge; repeat/invert for B&W-to-colour reveals.
- **Viewer effect:** Comic/anime poster energy; colour slashes across monochrome frame.
- **When to use:** Anime, superhero, devotional B&W-to-colour reveals.
- **Difficulty:** Intermediate
- **Apps:** CapCut Duplicate, Adjust Saturation, Mask Mirror, Invert
- **Prerequisites:** Masking, saturation control.
- **Reel evidence:** Reel evidence: colour clip duplicated to overlay, desaturated, diagonal mirror mask, black overlay masked similarly, layers rearranged (2026-10-10); horizontal mirror B&W-to-colour idol reveal with Unfold (2026-09-12).
- **Detailed steps:**
  1. Colour base bottom.
  2. Duplicate overlay, saturation -100.
  3. Diagonal Mirror mask on overlay; keyframe position.
  4. Add black overlay with same mask for hard strip edge.
  5. Invert/reorder to flip strip direction.
- **Settings:** Saturation -100 for B&W layer [standard practice from evidence].
- **Common mistakes:** Strip edge soft/grey; mask angle fights composition; black overlay covers subject face.
- **Tips:** Angle strip along subject diagonal [standard practice].
- **Practice exercise:** Side-slice on an anime still.
- **Agent implementability:** High — Desaturate layer + animated rotated-rectangle alpha matte in FFmpeg.
- **Source Reels:**
- 2026-10-10 · Side Slice B&W/colour diagonal strip · likes 11,650 · comments 19 · plays 209,864 · https://www.instagram.com/reel/DeUdd39IUi8/
- 2026-09-12 · Horizontal mirror cutout B&W-to-colour reveal · likes 18,413 · comments 50 · plays 312,345 · https://www.instagram.com/reel/DdMZPe2MC29/
- 2026-09-05 · B&W cutout transition · likes 282 · comments 3 · plays 24,199 · https://www.instagram.com/reel/Dc6g0SOswYo/
