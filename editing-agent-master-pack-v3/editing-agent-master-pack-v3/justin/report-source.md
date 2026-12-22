# New Editing Skills from @justinodisho — Premiere Pro & After Effects Report

**Profile analysed:** @justinodisho (Justin Odisho, verified creator)
**Prepared for:** Godss
**Date of analysis:** 22 December 2026
**Scope:** Latest 100 public posts (93 videos/Reels, 6 images, 1 carousel), 23 October 2025 – 19 December 2026, chosen to complement the earlier @editionbykaush CapCut report (25 mobile-editing skills).

---

## Executive summary

Justin Odisho is a verified creator with 125,652 followers and 519 posts, positioning himself as an editing teacher of 15+ years with 1M+ subscribers and 1,500+ free videos. Where @editionbykaush teaches Hindi-narrated CapCut phone tutorials, Justin teaches short English Premiere Pro (and occasional After Effects/Photoshop) effect recipes — typically one named effect per Reel, shown on a desktop timeline.

Of the latest 100 posts analysed:

- **72 are editing tutorials** teaching at least one technique.
- **4 are promos** (sponsored feature demos / app walkthroughs).
- **7 are news/concept demos** (mostly Adobe MAX Sneaks previews of unreleased features).
- **5 are showcases** and **12 are other** (memes, personal posts, image posts).

Merging duplicates, the tutorials teach **17 skill groups that are NEW or substantially deeper than the Kaushal report**, plus 8 overlapping skills where Justin adds a desktop/pro version. The 17 new/deeper groups:

1. Procedural transition library (clock wipe, dissolve variants, VHS, flash impacts, transitions as effects)
2. Strobe and invert-flash editing
3. Pixel-stretch effect
4. Light simulation: film halation, light leaks and glint
5. RGB split, chromatic aberration and CRT/mosaic screenshot animation
6. Focus blur, bokeh and tilt-shift
7. AI Object Mask tracking (out-of-bounds, object wipe, object flash, silhouette replacement)
8. Double-exposure silhouette (Extract + Screen)
9. Halftone pop-art and batch frame processing with Photoshop Actions
10. Procedural motion graphics (Wiggle, Clone and Spacer FX)
11. Audio design: low-pass muffle transitions and voiceover workflow
12. Word-by-word auto captions
13. Premiere workflow system (nest/subsequence, vertical workspace, guides, maths in fields, presets)
14. Split-screen and rounded-border layouts
15. GTA-style sliver track-matte intro (hold keyframes + time remapping)
16. Professional colour system (LOG/LUT/scopes, Hue vs Hue/Sat selective colour, masked vignette grades)
17. AI image workflows (generative upscale, Nano Banana season change, reflection removal, spatial scene)

**Top skills for an AI agent to implement first** (high value, code-friendly): word-by-word captions, low-pass audio transitions, pixel stretch, strobe/invert flash, split-screen/rounded layouts, RGB split, halation/light-leak simulation, and the transition library. Object Mask tracking is high value but needs a segmentation model (Medium). GTA intro, Clone/Spacer and Photoshop batch AI are Medium/Low without Adobe tools.

**Performance note:** unlike the Kaushal profile, public play/like counts were available here (92 of 93 videos have play counts). Median plays per video: about 34,900; median likes: 351. The single biggest post is a non-tutorial viral animal montage (15.2M plays, 16 Feb 2026) and should be excluded from tutorial benchmarks. Among tutorials, colour grading dominates: a curves grade (496K plays, 15 Sep 2026), RGB curves (405K, 13 Oct 2026), screenshot animation (396K, 23 Nov 2025) and the Object Mask tool launch (380K, 22 Jan 2026).

**How to read the skill sections:** "What the Reels showed" summarises evidence from stored transcripts, on-screen text and visual summaries — not human playback. Steps marked **[standard practice]** are practical additions to make the technique usable in code or in an editor; they were not necessarily stated by the creator. Many effects are Film Impact (FI) effects bundled/promoted inside Premiere; the report distinguishes native Premiere features from Film Impact effects where evidence allows.

---

## Profile and content overview

### Format and posting pattern

- **Volume in scope:** 100 posts over about 14 months. Posting is bursty: 27 posts in Nov 2025 (Adobe MAX season), 15 in Oct 2026, 13 in Nov 2026, 11 in Sep 2026, then long quieter stretches (only 1 post in Mar 2026, 1 in May 2026). This is a teacher who posts around product launches and effect trends, not a daily-series creator like Kaushal.
- **Format:** 93% video. Image/carousel posts in the latest 100 are almost all memes or personal posts, not tutorials.
- **Delivery:** English voiceover or silent screen recording of a desktop Premiere timeline, usually opening with the finished effect, then the recipe. 22 of 93 videos had no transcript in stored understanding (silent demos with music), so steps there are reconstructed from UI/on-screen text.
- **Subject matter:** the practice footage is whatever shows the effect best — cars for colour changes, night cities for glow, screenshots for texture animation, talking heads for masks. Techniques are subject-agnostic.

### Hooks, captions and hashtags

- **Captions are titles, not stories:** 39 of 100 captions start with "How to…", and most others name the effect/tool directly ("The power of curves color grading", "This is the RGB Split FX…"). This is search-led packaging for people looking up an effect.
- **Hashtags are minimal:** only a handful of posts use them (#videoediting 6 times, #adobepartner 3). Reach comes from the effect demo itself and shares, not hashtag blocks — the opposite of Kaushal's search-keyword captions.
- **Sponsored framing:** Adobe partner posts and Film Impact effect promotions are frequent; several "new Premiere effect" Reels are really Film Impact effects. An agent learning from this profile should treat effect names as recipes, not as a guarantee the effect exists natively in Premiere or in code.

### Performance patterns

| Rank (tutorials) | Date | Reel | Plays | Likes |
|---|---|---|---|---|
| 1 | 15 Sep 2026 | Colour grading effect | 496,245 | 9,620 |
| 2 | 13 Oct 2026 | Power of Curves (RGB) | 404,788 | 19,246 |
| 3 | 23 Nov 2025 | Animate screenshots with digital texture | 395,568 | 19,455 |
| 4 | 22 Jan 2026 | Object Mask tool launch | 379,695 | 9,673 |
| 5 | 16 Nov 2025 | Isolate saturation of a hue | 360,750 | 10,066 |
| 6 | 22 Nov 2025 | Selective colour + volumetric rays | 297,792 | 7,418 |
| 7 | 27 Sep 2026 | Double exposure effect | 289,751 | 3,114 |
| 8 | 3 Nov 2026 | Power of curves colour grading | 185,231 | 3,895 |

Pattern: **colour and masking** are his proven topics. Concept demos from Adobe MAX also travel well (Deep Brush 324K plays) but teach nothing implementable today. Meme/image posts can out-perform tutorials on likes (47,846 likes on a 20 Oct 2026 image post) without teaching anything — do not let an agent optimise for that.

---

## New skills in detail

### 1. Procedural transition library

**What it is:** A family of parameterised transitions — clock wipe, dissolve variants, VHS damage, flash impacts — plus the trick of stretching a transition across a whole clip so it becomes an effect, not a join.
**Viewer effect:** Polished, intentional scene changes; the transition itself becomes a style signature (retro VHS, Y2K flash, soft blur dissolve).
**When to use:** Between scenes in edits, music videos, and any cut that needs energy or a period feel.
**Difficulty:** Beginner–Intermediate.
**Apps/tools:** Premiere Pro; Film Impact transitions (FI: Clock Wipe, FI: VHS Damage, FI: Flash Impacts); native Dissolve folder.
**Prerequisites:** Two clips (or one clip cut in half), a beat or cut point.

**What the Reels showed:**
- Clock wipe: apply between clips, add Wipe Feather and Repeat Feather, add Incoming/Outgoing Spin, change the visual/timing curve and Ease, stretch/shorten duration (26 Oct 2026).
- Dissolves: Cross, Dip to Black/White/Color, Film, Additive, Blur and Burn Alpha variants; Blur Dissolve recipe — uncheck Uniform Blur, Horizontal Blur 100, Vertical Blur 0, Exposure 62, Chromatic Aberration 100 (2 Mar 2026).
- VHS: FI: VHS Damage with Pattern, Detune, Ramp Height/Length, Grain Thickness, Vertical Jump, Channel Noise, Desaturation (shown values 50/50/65/40/100/50/20/20%), or "Surprise Me!" randomise (5 Jan 2026).
- Flash impacts: FI: Flash Impacts for 90s/Y2K flash, with Intensity, Blur, Glow, Desaturation, Chromatic Aberration and ease curve; duration controls fade speed (29 Dec 2025).
- Transition-as-effect: cut one clip in half (C key), insert VHS Damage between halves, stretch across nearly the whole clip; strongest in the middle (24 Aug 2026).

**Step-by-step [standard practice for code]:**
1. Define transition as a function of progress t (0→1) over N frames at the cut.
2. Clock wipe: angular mask rotating around centre, feathered edge, optional spin/zoom on in/out clips.
3. Blur dissolve: crossfade + horizontal motion blur peaking mid-transition + exposure lift.
4. VHS: RGB channel offset, scanline noise, vertical jump, desaturation, all scaled by a bell curve over t.
5. Flash: exposure/white overlay peaking at the cut, with blur and glow.
6. Ease t with a cubic/bezier curve; never linear for flash/VHS.

**Key settings:** Transition length 6–18 frames for flash, 12–30 for wipe/dissolve [standard practice]; feather always > 0.
**Common mistakes:** Linear timing (feels cheap); transition longer than the shot's energy; applying VHS/flash to every cut.
**Pro tips:** Save 3–4 tuned variants as presets; match transition family to genre (VHS = retro, flash = music video, blur dissolve = dreamy).
**Practice exercise:** Make one 10-second clip with four cuts, each using a different transition family, all on beats.
**Agent implementability: High.** All are per-frame image operations in FFmpeg/OpenCV/Pillow: angular masks, crossfades, channel shifts, noise, exposure curves. No Adobe needed.
**Source Reels:** 26 Oct 2026, 2 Mar 2026, 5 Jan 2026, 29 Dec 2025, 24 Aug 2026 (links in Appendix A).

### 2. Strobe and invert-flash editing

**What it is:** Rapid flashing between normal and inverted/strobe-lit frames, synced to music, for car edits and high-energy montages.
**Viewer effect:** Aggressive, club-like energy; makes a static subject feel fast.
**When to use:** Car edits, beat drops, short hooks. Avoid for viewers sensitive to flashing — keep bursts short.
**Difficulty:** Beginner.
**Apps/tools:** Premiere Pro Strobe Light + Invert.
**Prerequisites:** One clip, a beat grid.

**What the Reels showed:** Duplicate clip above itself (Option-drag), apply Invert + Strobe Light to the top copy, set Operates On to "Makes Layer Transparent", Strobe Duration 0.10, Strobe Period 0.20; smaller ratios = faster. Splice the flashing layer at a beat to turn it into a transition (18 Dec 2025). A second Reel applies Strobe Light directly and adjusts Strobe Color, Blend With Original, Duration, Period, Random Strobe, Operator and Seed (8 Dec 2026, silent).

**Step-by-step:**
1. Duplicate the clip on a track above.
2. Invert the top copy.
3. Flash its opacity on/off at the beat subdivision (e.g. every 2–4 frames at 30 fps [standard practice]).
4. Start/stop the flash exactly on beats; use it as a transition into the next shot.
**Key settings:** Duration:Period ratio about 1:2 (0.10/0.20 shown).
**Common mistakes:** Flashing for too long; flashing off-beat; full-screen white strobe at high frequency (accessibility risk).
**Pro tips:** Invert-flash reads better than white-flash on dark footage; combine with a scale punch-in.
**Practice exercise:** 4-second car clip, invert-flash only on the drop.
**Agent implementability: High.** Frame-wise invert + opacity toggling in FFmpeg/OpenCV; beat times from audio analysis.
**Source Reels:** 18 Dec 2025, 8 Dec 2026.

### 3. Pixel-stretch effect

**What it is:** Stretching a thin sliver of the image across the whole frame to create streaked, abstract backgrounds and transitions.
**Viewer effect:** The subject appears to smear into coloured light streaks; very "trending edit" look.
**When to use:** Backgrounds behind subjects/text, transitions, music edits.
**Difficulty:** Beginner.
**Apps/tools:** Premiere Pro legacy Crop + Zoom.
**Prerequisites:** Any clip with strong colour contrast.

**What the Reels showed:** Use the legacy Crop effect (not the new one), crop left/right down to a thin vertical sliver (values or blue bounding box), enable Crop's Zoom to stretch the sliver back to full frame, overlay over the original subject footage (6 Nov 2026; repeated 8 Jun 2026).

**Step-by-step:**
1. Duplicate clip; crop the copy to a 1–5% wide vertical strip at a colourful column.
2. Scale the strip horizontally to full width (nearest/bilinear — streaks should stay smooth).
3. Place original subject (masked or full frame) above, or use stretched layer alone as background.
4. [Standard practice] Animate strip position across the frame for moving streaks.
**Key settings:** Strip width and column choice decide everything; pick a column crossing the subject's key colours.
**Common mistakes:** Using the new crop (no Zoom behaviour); strip too wide (looks like blur, not stretch).
**Pro tips:** Vertical stretch for portraits, horizontal for landscapes; add slight blur to hide banding.
**Practice exercise:** One photo, three different strip columns, compare backgrounds.
**Agent implementability: High.** One crop + resize in Pillow/OpenCV/FFmpeg.
**Source Reels:** 6 Nov 2026, 8 Jun 2026.

### 4. Light simulation: film halation, light leaks and glint

**What it is:** Simulating how film and lenses handle bright light — red-orange halation halos around highlights, animated light leaks, and sparkle glints on reflective surfaces.
**Viewer effect:** Footage feels shot on film / premium; night and sunset scenes glow.
**When to use:** Night city, concerts, cars, jewellery, any bright-on-dark scene.
**Difficulty:** Intermediate.
**Apps/tools:** Premiere Pro + Film Impact FI: Edge Glow, FI: Wonder Glow, FI: Light Leaks FX, FI: Glint FX; DIY phone-filmed LED leak.
**Prerequisites:** Footage with bright highlights.

**What the Reels showed:**
- Halation stack: Edge Glow orange-red, Colorize ~84%, Intensity ~79%, Highlights Only ~73, Size ~11, Source Opacity 0% (glow only); Wonder Glow red, Colorize 100%, Intensity ~45%, Size ~45; finish Noise ~5%, colour noise off (6 Oct 2026; repeated 1 Dec 2025).
- Light Leaks FX: "Surprise Me!" randomise, or manual Seed, Colour Spectrum, Pattern, Speed, Position, Feather, Rotation, Diffraction, Softness, Blend Mode Screen (15 Nov 2025).
- DIY leak: film a flexible orange LED lamp on a phone, overlay the glow clip, scale/position, blend Linear Dodge (Add) (3 Dec 2025).
- Glint FX: apply to ring/drink highlights, randomise or tune Intensity, Highlights, Specular, Position, Feather, Shimmer, Angle, Scale, Colour; keyframe shimmer (24 Nov 2026).
- Dreamy glow: adjustment layer + Gaussian Blur, blend Overlay, opacity ~55% (5 Dec 2025).

**Step-by-step [standard practice for code]:**
1. Extract highlights: threshold luminance (top ~15–25%).
2. Blur the highlight mask at two radii (tight + wide).
3. Tint orange-red, screen/add over original at low opacity.
4. Add fine monochrome noise (~5%) to sell film.
5. For leaks: generate moving soft colour gradients, screen blend, feathered to edges.
**Key settings:** Highlights Only threshold is the make-or-break control; glow opacity lower than you think.
**Common mistakes:** Glowing the whole frame (no threshold); saturated red everywhere; forgetting grain.
**Pro tips:** Halation colour follows the light source; keep skin highlights below threshold.
**Practice exercise:** Night street clip, halation only, before/after toggle.
**Agent implementability: High.** Threshold + Gaussian blur + screen blend is classic OpenCV/Pillow. Glint sparkles: Medium (need highlight point detection + star sprites).
**Source Reels:** 6 Oct 2026, 1 Dec 2025, 15 Nov 2025, 3 Dec 2025, 24 Nov 2026, 5 Dec 2025.

### 5. RGB split, chromatic aberration and CRT/mosaic screenshot animation

**What it is:** Splitting colour channels and adding scanline/mosaic texture so screenshots and footage look like retro screens or damaged lenses.
**Viewer effect:** Techy, nostalgic, "screen inside the video" feel; screenshots become cinematic instead of flat.
**When to use:** App/screenshot demos, lyrics, tech edits, transitions.
**Difficulty:** Intermediate.
**Apps/tools:** Premiere Pro + FI: RGB Split FX, FI: Mosaic FX, FI: 3D Rotate FX.
**Prerequisites:** Screenshot or clip; a zoom/pan plan.

**What the Reels showed:** RGB Split with horizontal/vertical/depth split, channel shift, feather and edge behaviour Mirrored; vertical split for lens distortion. Mosaic with raised Stroke and ~144 tiles for thin scanlines, four-point polygon mask over the clip, lowered mask opacity to set strength. 3D Rotate tilt of a few degrees for perspective. Keyframe Scale/Position to zoom/pan across screenshot text (29 Sep 2026; 23 Nov 2025).

**Step-by-step:**
1. Place screenshot, scale to fill or frame it.
2. Shift R and B channels in opposite directions (2–12 px [standard practice]), stronger at edges.
3. Overlay scanlines: dark lines every 3–4 px at low opacity, or mosaic tiles.
4. Tilt in 3D a few degrees; animate scale/position slowly.
**Key settings:** Feather/mask opacity controls whether texture is seasoning or soup.
**Common mistakes:** Channel shift so large text is unreadable; scanlines at 100% opacity.
**Pro tips:** Animate split amount on beats for glitch pulses.
**Practice exercise:** Animate one app screenshot into a 5-second CRT zoom.
**Agent implementability: High.** Channel shifts, scanline overlays and perspective warp are standard OpenCV.
**Source Reels:** 29 Sep 2026, 23 Nov 2025, 18 Nov 2025.

### 6. Focus blur, bokeh and tilt-shift

**What it is:** Shaping blur deliberately — circular/triangular bokeh from night lights, focus-pull reveals, and a sharp strip with blurred fringed edges (tilt-shift miniature look).
**Viewer effect:** Cinematic depth; abstract opening that resolves into the scene.
**When to use:** Night footage, intros, product shots, gritty B&W looks.
**Difficulty:** Intermediate.
**Apps/tools:** Premiere Pro + FI: Bokeh Blur FX, FI: Focus Blur FX.
**Prerequisites:** Footage with point lights or a clear subject band.

**What the Reels showed:**
- Bokeh Blur: raise Blur Amount, Aperture Edges 3 = triangular bokeh (4–5 squarer/hexagonal), Aperture Roundness max for circles, adjust Rotation, Diffraction Fringe, Lens Distortion, Gain, Chromatic Aberration; keyframe blur high→0 for focus reveal (1 Nov 2025).
- Tilt-shift gritty B&W: Saturation 0, RGB curve contrast, Focus Blur Tilt Shift, Angle 90°, Height 6%, Feather 88, Blur Amount 65, Chromatic Aberration 100 (30 Sep 2026; 3 Nov 2025).

**Step-by-step [standard practice]:**
1. Create blur layer (Gaussian/box) of the whole frame.
2. Composite through a gradient mask: sharp band in the middle, feathered to blur at edges.
3. Add channel shift only in blurred zones.
4. For bokeh: threshold highlights, blur with a disc/polygon kernel, screen over.
**Key settings:** Feather high (88 shown) avoids a visible mask line.
**Common mistakes:** Uniform blur (no focus band); bokeh kernel too small to read as shapes.
**Pro tips:** Focus-pull from bokeh to sharp is a strong first-2-seconds hook.
**Practice exercise:** Night clip, 2-second bokeh-to-sharp reveal.
**Agent implementability: Medium.** Gradient-masked blur is easy (High); true shaped bokeh needs custom kernels (Medium).
**Source Reels:** 1 Nov 2025, 30 Sep 2026, 3 Nov 2025.

### 7. AI Object Mask tracking

**What it is:** Click a subject, Premiere's Object Mask segments and tracks it automatically; the mask can then drive opacity, effects, text layering and transitions. This is the desktop/pro evolution of Kaushal's manual CapCut masking and cutout skills.
**Viewer effect:** Subjects pop out of the frame, text passes behind people, wipes follow bodies — effects that used to need rotoscoping.
**When to use:** Talking heads, sports, dance, product reveals, text-behind-subject.
**Difficulty:** Intermediate (tool does the hard part; layer logic is the skill).
**Apps/tools:** Premiere Pro Object Mask (v26.0, formerly beta), Shape/Pen Mask tools.
**Prerequisites:** Footage with a distinguishable subject; ideally subject crosses frame for wipes.

**What the Reels showed:**
- Core workflow: select Object Mask, click subject, track forward/backward in Effect Controls, drag unassigned mask onto Opacity or an effect; sandwich original clip bottom, text middle, masked subject top (22 Jan 2026).
- Out-of-bounds: mask subjects, track, assign to Opacity, stack clip over itself, top copy blend Add + crop top/bottom, background layer slides in with keyframed Crop Left/Right, Rounded Crop edges, Color Matte behind (8 Nov 2025).
- Object wipe: subject crosses frame, mask to Opacity, Linear Wipe (Legacy) angle 90°, keyframe Transition Completion 0→100% frame-by-frame keeping wipe edge mid-subject, feather (27 Jan 2026).
- Object flash: mask to Opacity, duplicate clip below without mask, staggered Dip to White so subject flashes before background returns (15 Jan 2026).
- Silhouette replacement: mask, Opacity Mask inverted = silhouette hole, ink/particle stock underneath scaled to fill (15 Jun 2026).
- Glitch fill: mask/track dancer, glitch stock underneath, Track Matte Key fill, Invert for contrast (29 Aug 2026).
- Flash mask sequence: nest clips, Rate Stretch (R) compress to flash in seconds, Object Mask inverted opacity over the flashing nest, Directional Blur Amount 35 (27 Aug 2026).
- Manual fallback: long-press Object Mask for Ellipse/Rectangle/Pen; Frame Adjustment Mode to keyframe path; drag mask onto Mosaic to pixelate only the subject (1 Feb 2026; Shape Mask promo 29 May 2026).

**Step-by-step:**
1. Segment subject per frame (Object Mask in Premiere; segmentation model in code).
2. Clean mask: expansion/feather small values; check edges at 200% zoom [standard practice].
3. Build layer stack for the chosen variant (text sandwich / wipe / flash / silhouette).
4. Track through occlusions; fix frames where mask leaks.
**Key settings:** Feather 5–30, Expansion −2 to +5 depending on edge [from evidenced mask values in colour Reels].
**Common mistakes:** Mask assigned to nothing (unassigned masks do nothing until dragged onto a parameter); text layer above masked subject instead of between copies; wipe keyframes not matched to subject position.
**Pro tips:** One good mask unlocks five effects — save masked subject as its own sequence/asset.
**Practice exercise:** Text-behind-subject on a walking clip.
**Agent implementability: Medium.** Needs a video segmentation model (e.g. SAM-style / background-removal model) plus tracking; compositing after that is easy. Without a model: Low. This is the single highest-value Medium skill for the agent.
**Source Reels:** 22 Jan 2026, 8 Nov 2025, 27 Jan 2026, 15 Jan 2026, 15 Jun 2026, 29 Aug 2026, 27 Aug 2026, 1 Feb 2026, 29 May 2026.

### 8. Double-exposure silhouette

**What it is:** A subject becomes a silhouette filled with a second video (city, nature, light streaks).
**Viewer effect:** Artistic, poster-like; instantly readable thumbnail.
**When to use:** Intros, music edits, profile/brand videos.
**Difficulty:** Intermediate.
**Apps/tools:** Premiere Pro Extract + blend modes.
**Prerequisites:** High-contrast subject shot; fill footage.

**What the Reels showed:** Apply Extract to subject, adjust Black Input Level, White Input Level and Softness until only silhouette remains; fill footage on track above, blend Screen or Lighten; keyframe Extract input levels rising at the end until image disappears (27 Sep 2026).

**Step-by-step:**
1. Shoot/choose backlit subject against bright background [standard practice].
2. Threshold subject to a clean silhouette mask.
3. Composite fill footage inside silhouette; keep background dark or original.
4. Animate threshold/opacity for reveal/disappear.
**Key settings:** Softness controls edge harshness; Screen vs Lighten changes fill brightness.
**Common mistakes:** Low-contrast source (muddy silhouette); fill footage busier than silhouette shape.
**Pro tips:** Slow fill footage inside a still silhouette is mesmerising; add title in negative space.
**Practice exercise:** Portrait silhouette filled with city timelapse.
**Agent implementability: Medium.** Thresholding is easy when footage is backlit (High); general subjects need segmentation (Medium, same model as Skill 7).
**Source Reels:** 27 Sep 2026.

### 9. Halftone pop-art and batch frame processing

**What it is:** Turning video into comic-book halftone dots, and more generally processing every frame of a clip through an image effect (Photoshop Action / AI prompt) then reassembling it.
**Viewer effect:** Print/comic texture that stands out in a feed of clean video.
**When to use:** Music edits, posters-in-motion, AI frame effects (torn paper, painting styles).
**Difficulty:** Intermediate–Advanced (workflow, not single effect).
**Apps/tools:** Premiere Pro + Photoshop Actions/Image Processor; Gemini Nano Banana Generative Fill variant.
**Prerequisites:** Short clip; patience for frame counts.

**What the Reels showed:**
- Halftone in Premiere: Object Mask subjects, mask to Opacity with Expansion for stroke edge, Lumetri saturation 0 + curve contrast, Mosaic Stroke raised until dots form, Color Matte background, text between matte and subjects, optional original at low opacity/Overlay (8 Feb 2026).
- Batch halftone: export PNG sequence at 1 fps from Premiere; Photoshop Action: Filter Gallery > Sketch > Halftone Pattern, Dot, Size 2, Contrast 32; File > Automate > Image Processor over frame folder, save JPEGs; re-import, nest, speed 150%, Tint 100% mapping black→red, white→cream (20 Nov 2025).
- Batch AI torn-paper: export frames, Photoshop Action with Generative Fill (Gemini 2.5 Nano Banana) prompt to rip photo into taped pieces, Image Processor "Use Open Images", re-import as sequence/overlay (10 Nov 2025).

**Step-by-step [standard practice for code]:**
1. Extract frames at chosen fps (lower fps = choppier, more print-like).
2. Apply per-frame effect (halftone dot screen, posterise, AI image edit).
3. Reassemble at timeline fps; add tint/duotone; composite over background/text.
**Key settings:** Dot size vs resolution; 1 fps sampling + 150% speed shown.
**Common mistakes:** Processing at full 30 fps unnecessarily (slow, flickery); inconsistent AI results frame-to-frame.
**Pro tips:** Duotone tint after halftone is what sells pop-art; keep original at low opacity for detail.
**Practice exercise:** 3-second clip, halftone at 8 fps, red/cream duotone.
**Agent implementability: High for halftone** (dot-screen is simple image maths); **Medium for AI frame effects** (needs image model API + consistency control). Batch frame pipeline itself is core agent infrastructure.
**Source Reels:** 8 Feb 2026, 20 Nov 2025, 10 Nov 2025.

### 10. Procedural motion graphics (Wiggle, Clone, Spacer)

**What it is:** Algorithmic animation of graphics — random wiggle/float, cloned pattern arrays, and letter-spacing pulses — without hand-keyframing every move.
**Viewer effect:** Playful, designed motion; logos and titles feel alive.
**When to use:** Titles, stickers, logos, lyric text, pop-up graphics.
**Difficulty:** Beginner–Intermediate.
**Apps/tools:** Premiere Pro + Film Impact FI: Wiggle FX, FI: Clone FX, FI: Spacer FX.
**Prerequisites:** Text/graphic layer with transparency.

**What the Reels showed:**
- Wiggle: Motion Complexity, Horizontal/Vertical Range, Wiggle Speed, Spin Range/Speed, Min/Max Scale, Scale Speed; Start Fresh reset, Surprise Me random seed; save preset (8 Oct 2026).
- Clone: symmetrical or per-side clone counts, spacing (up to 190% shown), rotation (206° shown), anchor/shift, depth sorting, scale falloff 44.5%, alpha falloff; keyframe one parameter to animate the array (17 Nov 2025).
- Spacer: Visual Curve Editor (Bezier/Bounce/Pulse), Continuous vs Destination, Direction Horizontal/Vertical/Radial, Initial/Target Spacing, Speed, Variation, anchor; radial mode expands logo segments from centre (14 Nov 2025).

**Step-by-step [standard practice for code]:**
1. Wiggle: position/rotation/scale = base + smoothed noise × range, seeded for reproducibility.
2. Clone: tile the graphic in a grid/radial array with spacing, rotation, scale/alpha falloff.
3. Spacer: animate letter spacing along an easing curve (bounce/pulse).
**Key settings:** Seed matters — lock it once a random result looks good.
**Common mistakes:** Wiggle range too large (seasick); clone count exploding render time.
**Pro tips:** Subtle wiggle (2–5 px) on stickers; spacer pulse synced to beat for titles.
**Practice exercise:** Logo clone array that expands on a beat.
**Agent implementability: High.** Noise functions, tiling and text layout are native code territory (Pillow/MoviePy).
**Source Reels:** 8 Oct 2026, 17 Nov 2025, 14 Nov 2025.

### 11. Audio design: low-pass muffle transitions and voiceover workflow

**What it is:** Making music sound muffled/underwater then opening up (low-pass filter sweep), and recording/polishing voiceover inside the edit. Kaushal's report had no audio skills — this is entirely new territory.
**Viewer effect:** Instant scene-change cue; muffled→clear feels like entering the moment.
**When to use:** Transitions, POV shots, phone/underwater scenes, narration-led Reels.
**Difficulty:** Beginner.
**Apps/tools:** Premiere Pro Parametric Equalizer (Generic Low-Pass preset); Voice-over Record + Essential Sound.
**Prerequisites:** Music/voice track; headphones [standard practice].

**What the Reels showed:**
- Muffle: Audio Effects > Filter and EQ > Parametric Equalizer on clip, Generic Low-Pass preset, cutoff pulled to roughly 5–6 kHz (frames also showed ~3.2 kHz and 11.355 kHz while adjusting), heavy attenuation −40 to −48 dB above cutoff, cosine fades at effect edges (12 Oct 2026; 24 Nov 2025).
- Voiceover: Voice-over Record mic icon on audio track, 3-2-1 countdown, speak to timeline, stop to leave clip; if button missing, track header Customize; if dimmed, Settings > Audio Hardware input; polish in Essential Sound as Dialogue with Enhance Speech, volume in Effect Controls (24 Oct 2025).

**Step-by-step:**
1. Apply low-pass filter to music segment.
2. Keyframe cutoff from ~800 Hz–1 kHz (very muffled) up to full range over 0.5–2 s [standard practice values; Reel showed 5–6 kHz as the muffled zone for its clip].
3. Pair with a visual transition at the moment the filter opens.
4. For voice: record dry, enhance speech, duck music under voice [standard practice].
**Key settings:** Cutoff frequency and sweep time; fade shape.
**Common mistakes:** Muffling the voice instead of the music; sweep not synced to picture cut.
**Pro tips:** Muffle + reverb = memory/flashback; muffle alone = next room/phone.
**Practice exercise:** Song intro muffled for 2 s, opens on the drop with a flash transition.
**Agent implementability: High.** FFmpeg lowpass filter with animated frequency; loudness/ducking are standard audio processing.
**Source Reels:** 12 Oct 2026, 24 Nov 2025, 24 Oct 2025.

### 12. Word-by-word auto captions

**What it is:** Auto-transcribed captions styled as one or two words at a time, large and centred — the dominant talking-head Reel format.
**Viewer effect:** Retention: viewers read along; silent autoplay still works.
**When to use:** Any talking-head, tutorial or story Reel with speech.
**Difficulty:** Beginner.
**Apps/tools:** Premiere Pro Text panel auto-transcription.
**Prerequisites:** Clear speech audio.

**What the Reels showed:** Text > Create captions from transcript; Captioning Preferences first: Single line, lower minimum duration (~1.2 s shown) and maximum characters (~42 shown); Transcribe & create; manually split/correct two-word segments; select all caption clips, style position/font/size/colour in Properties (font size shown rising 197→275) (2 Nov 2025).

**Step-by-step [standard practice for code]:**
1. Transcribe with word-level timestamps (Whisper-style model).
2. Chunk words into 1–3 word groups by timing/pauses.
3. Render large bold text, centred lower-third or middle, with stroke/shadow; highlight current word optionally.
4. Burn in or export as caption track.
**Key settings:** Words per chunk, font size relative to 1080×1920, safe margins.
**Common mistakes:** Captions covering the mouth; chunks too long to read; uncorrected transcription errors.
**Pro tips:** Colour-highlight keywords/numbers; keep captions inside safe margins (Skill 13).
**Practice exercise:** Caption a 30-second talking clip word-by-word.
**Agent implementability: High.** Speech-to-text + text rendering is a solved pipeline and probably the highest-ROI skill in this report for the agent.
**Source Reels:** 2 Nov 2025.

### 13. Premiere workflow system

**What it is:** The professional plumbing Kaushal's phone workflow never needed: nesting vs subsequences, vertical workspaces and safe margins, arithmetic in numeric fields, direct manipulation in the Program Monitor, effect dashboards and presets.
**Viewer effect:** Indirect — faster, cleaner edits; captions/text never hidden behind Reel UI.
**When to use:** Every project; especially vertical delivery.
**Difficulty:** Beginner.
**Apps/tools:** Premiere Pro.
**Prerequisites:** None.

**What the Reels showed:**
- Nest vs Make Subsequence: Nest replaces selected clips with one layer you can speed/effect/cut as a group (open to see originals); Make Subsequence leaves timeline untouched, creates separate project copy (28 Aug 2026).
- Vertical setup: File > New > Sequence, Social 9:16 preset or 1080×1920; Window > Workspaces > Vertical; save/reset workspace; View > Guide Templates > Safe Margins (17 Oct 2026).
- Maths in fields: type *2 after 1920 → 3840; multiply rotation, Scale 200%→400%, Photoshop brush 65→130 px (10 Sep 2026).
- Direct manipulation: highlight Crop/Motion in Effect Controls, drag handles/anchor in Program Monitor; pinch for Scale/Rotation; reset-parameter button (29 Jun 2026; split-screen Reel 18 Jun 2026).
- Film Impact Dashboard: Window > Extensions > Film Impact Dashboard, browse visual previews by category, Apply, then tune in Effect Controls (25 Oct 2025). Presets: right-click effect > Save Preset recurs across Reels.
- Easter eggs (fun, not workflow): Photoshop Banana Tool (Shift-click Done in Edit Toolbar) and Toast/Coffee themes; After Effects Secret.aep credits (30 Nov / 29 Nov 2026). Not implementable skills — listed for completeness.

**Step-by-step [agent translation]:**
1. Treat a nest as a reusable sub-composition node in the edit plan JSON.
2. Always render vertical at 1080×1920 with safe-margin guides for text/captions.
3. Store every tuned effect as a named preset with parameters.
**Common mistakes:** Editing inside a nest unintentionally; text under Reel UI; re-tuning effects from scratch.
**Agent implementability: High** as system design (composition graph, presets, safe margins); the GUI tricks themselves are human-only.
**Source Reels:** 28 Aug 2026, 17 Oct 2026, 10 Sep 2026, 29 Jun 2026, 25 Oct 2025.

### 14. Split-screen and rounded-border layouts

**What it is:** Multi-video layouts — 50/50 and quadrant splits, and rounded-corner film-frame borders with two/three videos.
**Viewer effect:** Comparison, reaction and "film strip" aesthetics; more information per frame.
**When to use:** Before/after, duets, tutorials, aesthetic montages.
**Difficulty:** Beginner.
**Apps/tools:** Premiere Pro Crop + guides; Film Impact Rounded Crop FX.
**Prerequisites:** 2–4 clips; alignment guides.

**What the Reels showed:**
- Split screen: stack clips, Crop Left 50% for 50/50, guides at 50% vertical/horizontal to protect faces, reposition/scale lower clip, stack more cropped clips for quadrants, Crop Bottom 50% shown (18 Jun 2026).
- Rounded borders: Rounded Crop with Left/Right/Top/Bottom + Roundness; single clip over black = film border; squeeze Right crop, second clip underneath with its own Rounded Crop from Left; extendable to three videos (2 Nov 2026; 25 Sep 2026, Roundness ~10–47%).

**Step-by-step:**
1. Define layout rectangles (halves/quadrants/rounded panels) with gaps.
2. Crop/scale each clip to fill its rectangle (cover, not stretch).
3. Round corners via alpha mask; background colour/matte behind.
4. Check faces are not cut by panel edges.
**Key settings:** Crop percentages, roundness, gap width, background colour.
**Common mistakes:** Stretching instead of cover-cropping; faces split by the seam.
**Pro tips:** Animate panel widths on beats; rounded panels + grain = film look.
**Practice exercise:** Before/after grade in a rounded two-panel layout.
**Agent implementability: High.** Rectangle compositing with rounded masks is trivial in code.
**Source Reels:** 18 Jun 2026, 2 Nov 2026, 25 Sep 2026.

### 15. GTA-style sliver track-matte intro

**What it is:** Video revealed through angled vertical slivers that pop in one by one — the GTA: San Andreas intro look — built with shape layers, track mattes, hold keyframes and time remapping in After Effects.
**Viewer effect:** Instant retro-game recognition; strong intro hook.
**When to use:** Intros, gaming edits, character reveals.
**Difficulty:** Advanced.
**Apps/tools:** Adobe After Effects (Shape Layer, Track Matte, Time Remapping).
**Prerequisites:** Video clip, title text, patience with staggering.

**What the Reels showed:** Black solid background; Shape Layer with Pen-drawn angled rectangles, no stroke; video under shape layer, Track Matte: Alpha Matte; each shape Fill Opacity 0% keyframed, staggered ~0.5 s, raised to 100%, keyframes set to Toggle Hold; video Enable Time Remapping, shift keyframes; title text on top (22 Nov 2026).

**Step-by-step [standard practice for code]:**
1. Define 5–9 angled polygon slivers across the frame.
2. Reveal each sliver's alpha at staggered times with hold (step) interpolation.
3. Composite video through the combined sliver mask over black.
4. Add title; optionally time-remap video speed per sliver.
**Key settings:** Stagger ~0.5 s shown; hold keyframes (no easing) create the pop.
**Common mistakes:** Eased opacity (soft fade kills the effect); slivers not covering frame edges.
**Pro tips:** Sync sliver pops to drum hits; final sliver reveals the face.
**Practice exercise:** 3-second sliver intro with your name as title.
**Agent implementability: Medium.** Polygon masks + stepped alpha are easy in OpenCV/Pillow; matching AE time-remap feel needs care but is doable.
**Source Reels:** 22 Nov 2026.

### 16. Professional colour system

**What it is:** Colour as a system, not a filter: LOG conversion with LUTs, scopes, RGB/Hue curves, selective colour isolation, hue shifting with protected areas, and masked vignette grades. Kaushal covered basic colour/filters/glow/curves; this is the professional depth layer.
**Viewer effect:** Footage looks intentional and expensive; one colour can carry the whole frame.
**When to use:** Every serious edit; especially mixed lighting and brand colours.
**Difficulty:** Intermediate–Advanced.
**Apps/tools:** Premiere Pro Lumetri Color, Lumetri Scopes, FI: Vignette FX, FI: Volumetric Rays FX.
**Prerequisites:** Ideally LOG/flat footage; a reference look.

**What the Reels showed:**
- LOG basics: LOG preserves range; Basic Correction Input LUT (ALEXA_Default_LogC2Rec709 shown) converts to Rec.709; Contrast +36, Saturation +104 examples; check Scopes; Creative look at reduced intensity (~74%); RGB Curves lift shadows/lower highlights (20 Nov 2025). A second Reel argues simple level changes alone transform a grade (4 Dec 2025, weak evidence).
- Curves power: master/R/G/B S-curves for contrast, warm highlights/cool shadows, silent demos (3 Nov 2026, 13 Oct 2026, 15 Sep 2026).
- Selective colour: Hue vs Sat eyedropper a hue (blue dress, red/blue parrot feathers), pull other hues to monochrome, vignette −3.0/−1.5, Scopes Rec.709 (5 Oct 2026, 16 Nov 2025, 15 Sep 2026).
- Hue shift with protection: Hue vs Hue shifts red car through magenta/green/blue; second Lumetri with inverted tracked mask over taillight (Feather 10→30, Expansion −2) keeps taillight natural (12 Oct 2026; 17 Nov 2025).
- Metallic/tonal B&W: Saturation 0, RGB curve contrast, red out of shadows + blue into highlights, Vignette −2.9/Midpoint 50/Roundness 0/Feather 94, save preset (14 Oct 2026; 13 Nov 2025).
- Masked vignette grade: FI Vignette heavy feather for sky gradient (100%/Width 90%/Height 43%/Scale 93% shown), Lumetri contrast/saturation (122.4 shown), Fuji ETERNA 250D look at low intensity, curve shadow lift, duplicate Lumetri reset + pen mask (Feather 100) to darken sky only, rebalance vignette opacity, save preset (23 Oct 2026; 6 Nov 2025).
- Colour isolation + rays: Hue vs Sat blue isolation + Volumetric Rays Intensity ~43%, Ray Length 100, light behind subject (22 Nov 2025).
- Change-colour and blended-text variants: Difference/Exclusion blend text inverts footage; white text inverts, black does nothing; Heavitas ~298 shown (4 Nov 2025; 31 Aug 2026).

**Step-by-step [standard practice for code]:**
1. Convert LOG→Rec.709 with a LUT or tone curve; check histogram/scopes equivalent.
2. Primary grade: exposure, contrast S-curve, saturation, white balance.
3. Selective: HSV hue masks for isolation/shift; protect skin/taillights with spatial masks.
4. Finishing: vignette (radial gradient multiply), grain, save as preset JSON.
**Key settings:** Curve control points, hue ranges, vignette amount/feather.
**Common mistakes:** Grading without scopes/histogram; saturation clipping; hue shift bleeding into skin.
**Pro tips:** Save every good grade as a preset; grade a still first, then apply to video.
**Practice exercise:** One clip, three grades: metallic B&W, selective colour, warm film.
**Agent implementability: High** for curves/LUTs/HSV selective colour/vignette (OpenCV/FFmpeg lut3d, curves, hsv ranges); **Medium** for tracked protected-area masks (needs segmentation).
**Source Reels:** 20 Nov 2025, 13 Oct 2026, 5 Oct 2026, 12 Oct 2026, 14 Oct 2026, 23 Oct 2026, 22 Nov 2025, 4 Nov 2025.

### 17. AI image workflows (Photoshop / Lightroom / iPhone)

**What it is:** AI still-image tools used inside an editing workflow: generative upscale, Nano Banana season/day-night transformation, reflection removal, spatial-scene 3D photos, and mood-board generation. Overlaps Kaushal's AI replacement/upscale skills, but with named pro tools and batch discipline.
**Viewer effect:** Rescued low-quality assets; impossible transformations (season change) in seconds.
**When to use:** Thumbnails, posters, B-roll stills, before/after content.
**Difficulty:** Beginner–Intermediate.
**Apps/tools:** Photoshop Generative Upscale (Topaz Gigapixel), Generative Fill (Gemini 2.5 Nano Banana), Lightroom Distraction Removal, iPhone Photos Spatial Scene, Adobe Firefly Boards.
**Prerequisites:** Still images; Adobe/iPhone access for the exact tools.

**What the Reels showed:**
- Upscale: Image > Generative Upscale, Topaz Gigapixel model, 2x shown, compare face/eye/beard detail; sponsored (3 Dec 2026).
- Season change: select whole photo, Generative Fill, Gemini 2.5 Nano Banana, prompt winter, then night-winter, then autumn; blend versions with gradient layer masks (5 Nov 2025).
- Reflection removal: Lightroom Distraction Removal > Reflections, Quality Best, Amount slider +100 to −100 (5 Nov 2025).
- Spatial Scene: open old photo in iPhone Photos, tap Spatial Scene, tilt phone for parallax (11 Nov 2025).
- Firefly Boards: infinite mood board for references/palettes/comments; promo (21 Sep 2026).
- MAX Sneaks concepts (not available): Project Live Set real-time AI directing, Sight Span camera-inside-photo, Deep Brush smart-mask painting, Rinse Repeat copy/paste edit intent, Frame Forward/Trace Erase object removal through video (Nov 2026 / Nov 2025). Treat as future direction, not skills.

**Step-by-step [agent translation]:**
1. Upscale/enhance stills before using them in video.
2. Generate variants (season/time/style) with an image model; blend with gradient masks.
3. Clean distractions (reflections/objects) with inpainting.
**Common mistakes:** Upscaling already-compressed screenshots and expecting detail; AI variants with inconsistent geometry.
**Agent implementability: Medium.** Needs image-model APIs (upscale/inpaint/generate); blending/masking after that is High. Exact Adobe tools are GUI-only (Low) but equivalents exist.
**Source Reels:** 3 Dec 2026, 5 Nov 2025 (×2), 11 Nov 2025, 21 Sep 2026.

---

## Overlapping skills — what Justin adds beyond Kaushal

| Skill (Kaushal #) | Justin's addition |
|---|---|
| Video-inside-text (#7) | Track Matte Key method: text on Video 2, matte Alpha; bold display font; silent demo repeated twice (15 Oct 2026, 25 Nov 2025). Same effect, pro mechanism. |
| Text animation presets (#6) / lyrics (#23) | After Effects has 100s of built-in presets (Blurs, Expressions, Animate Out families shown 19 Nov 2025); rotating-font lyric edit with font changes + glitch styling (26 Nov 2025). |
| Speed ramping (#18) | Curve-feel comparison: Linear vs Boomerang (slow–fast–slow) vs Stairway (stepped) on identical footage (29 Nov 2026, showcase). Useful naming for agent easing presets. |
| Beat-sync (#3) | Hold-keyframe crop reveals on beats: crop 100% hidden → 75% → 50% Hold keyframes stepped to music (3 Jan 2026). |
| Masking (#4) / cutout (#11) | Pen/Shape Mask tools with Frame Adjustment Mode; mask onto effects (Mosaic pixelate subject only) (1 Feb 2026). Object Mask is the leap — see Skill 7. |
| Blend modes (#5) | Animated silhouette overlays: Invert + Lumetri contrast + Lighten blend drops dark areas, Tint for coloured silhouettes (7 Oct 2026); Difference/Exclusion inverted text (4 Nov 2025). |
| Glow (#19) | Adjustment-layer Gaussian Blur + Overlay at ~55% dreamy glow (5 Dec 2025) — simpler than Kaushal's glow; halation stack is the advanced version (Skill 4). |
| Clone (#12) | Clone FX is procedural pattern cloning of graphics, not person cloning — different skill, see Skill 10. |
| Export/upscale (#20) | Topaz Generative Upscale inside Photoshop at 2x (3 Dec 2026). |
| AI generation (#21/#22) | Nano Banana inside Photoshop Generative Fill + batch Actions; Firefly Boards. See Skills 9 and 17. |

---

## Skills index

| # | Skill | New / Overlap | Difficulty | Agent implementability | Source Reels |
|---|---|---|---|---|---|
| 1 | Procedural transition library | New | Beginner–Interm. | High | 5 |
| 2 | Strobe & invert flash | New | Beginner | High | 2 |
| 3 | Pixel stretch | New | Beginner | High | 2 |
| 4 | Halation / light leaks / glint | New (deepens glow) | Intermediate | High (glint Medium) | 6 |
| 5 | RGB split / CRT screenshot | New | Intermediate | High | 3 |
| 6 | Focus blur / bokeh / tilt-shift | New | Intermediate | Medium | 3 |
| 7 | AI Object Mask tracking | New (deepens masking) | Intermediate | Medium | 9 |
| 8 | Double-exposure silhouette | New | Intermediate | Medium | 1 |
| 9 | Halftone & batch frame processing | New | Interm.–Advanced | High / Medium (AI) | 3 |
| 10 | Wiggle / Clone / Spacer motion | New | Beginner–Interm. | High | 3 |
| 11 | Audio: low-pass + voiceover | New | Beginner | High | 3 |
| 12 | Word-by-word auto captions | New | Beginner | High | 1 |
| 13 | Premiere workflow system | New | Beginner | High (as design) | 5 |
| 14 | Split-screen & rounded layouts | New | Beginner | High | 3 |
| 15 | GTA sliver track-matte intro | New | Advanced | Medium | 1 |
| 16 | Professional colour system | New depth | Interm.–Advanced | High / Medium | 8+ |
| 17 | AI image workflows | Overlap, new tools | Beginner–Interm. | Medium | 5 |
| — | Video-in-text, text presets, speed curves, beat holds, blend overlays | Overlap | — | High | 7 |

---

## Recommended implementation order for the agent

**Phase 1 — immediate wins (all High, no new models):**
1. Word-by-word captions (Skill 12) — retention on every talking Reel.
2. Low-pass audio transitions + music ducking (Skill 11).
3. Transition library (Skill 1) + strobe/invert flash (Skill 2).
4. Pixel stretch (Skill 3), split/rounded layouts (Skill 14), RGB split/CRT (Skill 5).
5. Colour system core: LUTs, curves, selective colour, vignette presets (Skill 16).
6. Halation/light-leak simulation (Skill 4) and procedural motion (Skill 10).

**Phase 2 — needs one segmentation model:**
7. Object Mask family (Skill 7): text-behind-subject, out-of-bounds, object wipe/flash, silhouette replacement; double exposure (Skill 8) comes free with the same model.
8. Focus/bokeh shaping (Skill 6) and GTA sliver intro (Skill 15).

**Phase 3 — needs image-model APIs:**
9. Batch frame AI effects and halftone pipeline (Skill 9).
10. AI still workflows: upscale, season/style variants, inpainting (Skill 17).

Roadmap rule: extend the existing Kaushal skill library; do not duplicate its 25 skills. Where Justin overlaps, upgrade the existing skill entry with the pro method/settings instead of creating a second entry.

---

## Appendix A: All 100 posts analysed

| # | Date | Topic (caption summary) | Type | Plays | Likes | Comments | Link |
|---|---|---|---|---|---|---|---|
| 1 | 2026-12-19 | I’ll handle the Krillion for today y’all (only deep cut?! 😭) | other | — | 114 | 5 | https://www.instagram.com/p/DhKNPpIB93C/ |
| 2 | 2026-12-08 | How to create trending strobe cut video effects (I’m using Adobe Premiere) | tutorial | 10204 | 20 | 0 | https://www.instagram.com/reel/DgtZULohJUF/ |
| 3 | 2026-12-03 | This tool in Adobe Photoshop can help you save and upscale your low quality images. Try… | promo | 103635 | 124 | 18 | https://www.instagram.com/reel/DgfqPJKBokB/ |
| 4 | 2026-11-30 | Did you know there’s a banana tool in Photoshop? | tutorial | 34633 | 109 | 3 | https://www.instagram.com/reel/DgXx-AkBNX3/ |
| 5 | 2026-11-29 | Did you know there’s Easter eggs inside After Effects? | tutorial | 14941 | 142 | 2 | https://www.instagram.com/reel/DgVyx2zBIQB/ |
| 6 | 2026-11-29 | Which speed ramp edit curve would you choose? | showcase | 22405 | 44 | 0 | https://www.instagram.com/reel/DgVs0NtSc_4/ |
| 7 | 2026-11-24 | You’ve heard of glow in Lightroom, how about Glint in Adobe Premiere | tutorial | 28255 | 140 | 0 | https://www.instagram.com/reel/DgIemDAhFqs/ |
| 8 | 2026-11-22 | How to create a gta style intro in Adobe after effects | tutorial | 2995 | 72 | 0 | https://www.instagram.com/reel/DgDVzJ0uSXF/ |
| 9 | 2026-11-11 | Project Live Set, concept feature from Adobe Max Sneaks in Miami real time Ai video gen… | news | 5688 | 76 | 3 | https://www.instagram.com/reel/DfnuwABIPJR/ |
| 10 | 2026-11-11 | Project Sight Span in Adobe Photoshop (sneak preview concept) lets you step inside of a… | news | 239317 | 2389 | 306 | https://www.instagram.com/reel/DfnuhT3IGHd/ |
| 11 | 2026-11-11 | Project Sight Span lets you step inside of a photo or painting, move the camera around … | news | 64007 | 58 | 0 | https://www.instagram.com/reel/DfnuH4zIJXy/ |
| 12 | 2026-11-11 | PROJECT DEEP BRUSH concept from Adobe max sneaks | news | 324345 | 8389 | 58 | https://www.instagram.com/reel/DfnqXd1oSq8/ |
| 13 | 2026-11-11 | New Adobe Photoshop concept feature previewed at MAX Sneaks in Miami | news | 12925 | 38 | 5 | https://www.instagram.com/reel/DfnoZgnI1Xz/ |
| 14 | 2026-11-06 | How to create pixel stretch effects for video in adobe premiere | tutorial | 19701 | 71 | 0 | https://www.instagram.com/reel/DfaAN2voo_8/ |
| 15 | 2026-11-03 | The power of curves color grading | showcase | 185231 | 3895 | 6 | https://www.instagram.com/reel/DfSQS1TIkMQ/ |
| 16 | 2026-11-02 | How to create rounded border reel layouts and effects | tutorial | 27443 | 32 | 0 | https://www.instagram.com/reel/DfPpCRMoxh5/ |
| 17 | 2026-10-26 | This is not your fathers clock wipe transition | tutorial | 61040 | 132 | 2 | https://www.instagram.com/reel/De9jFceoJQb/ |
| 18 | 2026-10-23 | Color grading with masking and stacked effects | tutorial | 27986 | 27 | 0 | https://www.instagram.com/reel/De145vJIdYo/ |
| 19 | 2026-10-20 | And you’re goin like it ☝️ | other | — | 47846 | 109 | https://www.instagram.com/p/DeufH3BoqGT/ |
| 20 | 2026-10-17 | How to create and edit vertical videos in Adobe Premiere : Workspace tips and how to tu… | tutorial | 42407 | 339 | 9 | https://www.instagram.com/reel/Dem0ANNI62t/ |
| 21 | 2026-10-17 | Fyp getting too local | other | 24832 | 28 | 1 | https://www.instagram.com/reel/DemqUq-oPwY/ |
| 22 | 2026-10-15 | How to create a video in text effect In Adobe Premiere | tutorial | 98242 | 289 | 0 | https://www.instagram.com/reel/DehUgdFoDal/ |
| 23 | 2026-10-14 | Lowkey… ✌️ | other | 59051 | 4326 | 65 | https://www.instagram.com/reel/DefWg8XoXye/ |
| 24 | 2026-10-14 | How to create a metallic black and white color grade in Adobe premiere (video editing) | tutorial | 88450 | 41 | 0 | https://www.instagram.com/reel/Deez0x1IH66/ |
| 25 | 2026-10-13 | The Power of Curves (RGB) (color grading) #vídeoediting | showcase | 404788 | 19246 | 70 | https://www.instagram.com/reel/DectRtnI-0I/ |
| 26 | 2026-10-12 | How to Change color effect in Adobe Premiere | tutorial | 23836 | 131 | 0 | https://www.instagram.com/reel/DeaQG1qoxz9/ |
| 27 | 2026-10-12 | How to create muffled audio effects in Adobe Premiere Pro | tutorial | 184539 | 1931 | 12 | https://www.instagram.com/reel/DeZf-5boC3Y/ |
| 28 | 2026-10-08 | How to make objects wiggle and float in Adobe Premiere effects | tutorial | 52201 | 1 | 0 | https://www.instagram.com/reel/DePLgdDoVU2/ |
| 29 | 2026-10-07 | How to use blending modes for cool animated overlay effects in Adobe Premiere | tutorial | 24796 | 69 | 0 | https://www.instagram.com/reel/DeMnK03IM7M/ |
| 30 | 2026-10-06 | How to create a Film Halation simulated color Effect in Adobe Premiere | tutorial | 86756 | 211 | 0 | https://www.instagram.com/reel/DeJ-1tEIYR0/ |
| 31 | 2026-10-05 | How to do a Black White and Color isolation effect in Adobe Premiere | tutorial | 85113 | 561 | 3 | https://www.instagram.com/reel/DeHphEhIGn8/ |
| 32 | 2026-09-30 | How to create this stylized black and white effect in Adobe Premiere Pro | tutorial | 46491 | 639 | 1 | https://www.instagram.com/reel/Dd68m2lIeaR/ |
| 33 | 2026-09-29 | How to animate screenshots with crt tv inspired effect in Adobe Premiere | tutorial | 91646 | 2539 | 13 | https://www.instagram.com/reel/Dd4E3-yIgNp/ |
| 34 | 2026-09-27 | How to create a cool double exposure video effect in Adobe Premiere | tutorial | 289751 | 3114 | 17 | https://www.instagram.com/reel/DdzLZaEom4H/ |
| 35 | 2026-09-26 | Chile has its own definition of vertical videos | other | — | 29273 | 47 | https://www.instagram.com/p/DdwWqzPz5kp/ |
| 36 | 2026-09-25 | How to create rounded borders and frames for your videos with the rounded crop effect i… | tutorial | 21348 | 146 | 0 | https://www.instagram.com/reel/Ddt1XCgo9TH/ |
| 37 | 2026-09-21 | This is Adobe Firefly Boards, an all-in-one place for you to gather inspiration, genera… | promo | 9723 | 85 | 9 | https://www.instagram.com/reel/DdjeEdPIsfq/ |
| 38 | 2026-09-15 | Video editing color grading effect | tutorial | 496245 | 9620 | 25 | https://www.instagram.com/reel/DdTvgItoSbD/ |
| 39 | 2026-09-10 | Fun Tip: Did you know you use simple math operations inside setting boxes? This works a… | tutorial | 68786 | 1429 | 45 | https://www.instagram.com/reel/DdHLuktIdUY/ |
| 40 | 2026-09-09 | The new IPhone Duo lets you edit video and answer client messages at the same time! | other | — | 877 | 31 | https://www.instagram.com/p/DdFWL_goB1-/ |
| 41 | 2026-09-03 | What do horses and video editing actually have in common? More than you might think! #a… | other | 18447 | 159 | 5 | https://www.instagram.com/reel/Dc1hr0MoZqu/ |
| 42 | 2026-09-01 | Me in 30 years #premierepro #vídeoediting | other | — | 13108 | 170 | https://www.instagram.com/p/DcwkSLUlSQA/ |
| 43 | 2026-08-31 | Here’s how to create this cool blended text title effect in Adobe Premiere #videoediting | tutorial | 13133 | 98 | 1 | https://www.instagram.com/reel/DctfnmvobKr/ |
| 44 | 2026-08-29 | POV: you’re up late video editing. Playing around with some cool mask and glitch fill e… | tutorial | 18512 | 337 | 4 | https://www.instagram.com/reel/DcoVAwaoNi-/ |
| 45 | 2026-08-28 | Nest vs subsequence explained in Adobe Premiere #vídeoediting | tutorial | 15597 | 262 | 11 | https://www.instagram.com/reel/Dclu-T-IQ9e/ |
| 46 | 2026-08-27 | Here’s how to create this flash mask sequence effect in Adobe Premiere Pro #vídeoediting | tutorial | 35085 | 252 | 11 | https://www.instagram.com/reel/DcjNYdao6K3/ |
| 47 | 2026-08-24 | Who said transition effects only have to be applied in between two clips? Try using the… | tutorial | 25882 | 222 | 5 | https://www.instagram.com/reel/DcbXT9xoCxZ/ |
| 48 | 2026-06-29 | Here’s a tip if you edit videos in Adobe Premiere, highlight your effect controls and i… | tutorial | 20999 | 439 | 9 | https://www.instagram.com/reel/DaLdf-FIqY-/ |
| 49 | 2026-06-18 | Here’s how to create split screen video effects. I’m using Adobe Premiere Pro but this … | tutorial | 71662 | 363 | 15 | https://www.instagram.com/reel/DZvB3AcoKTT/ |
| 50 | 2026-06-15 | Here’s how to create this Mask Silhouette replacement effect in Adobe Premiere Pro. | tutorial | 68729 | 459 | 13 | https://www.instagram.com/reel/DZnOJ9do19G/ |
| 51 | 2026-06-08 | So pixel stretch effects are trending again? Here’s how to make them for video in Adobe… | tutorial | 89287 | 2185 | 16 | https://www.instagram.com/reel/DZVLNPQoNGx/ |
| 52 | 2026-05-29 | You asked, Adobe Answered. Here’s how to use the newly redesigned Shape Mask tools in A… | promo | 41752 | 249 | 11 | https://www.instagram.com/reel/DY7aBV7oK68/ |
| 53 | 2026-03-02 | Here’s how to create and use dissolve transitions in Adobe Premiere | tutorial | 37819 | 263 | 12 | https://www.instagram.com/reel/DVZP70OEo0L/ |
| 54 | 2026-02-16 | “Punch” a baby monkey in Japan, was abandoned by its mother shortly after birth. It cli… | showcase | 15178734 | 1710079 | 9752 | https://www.instagram.com/reel/DU1AeINCcC8/ |
| 55 | 2026-02-08 | How to create a Halftone Style Pop Art Video Cutout Effect in Adobe Premiere | tutorial | 47475 | 1513 | 10 | https://www.instagram.com/reel/DUgvI2cCJUq/ |
| 56 | 2026-02-02 | Some Monday motivation from Uncle Rob. | other | 34491 | 157 | 8 | https://www.instagram.com/reel/DUQ0dcTiLTl/ |
| 57 | 2026-02-01 | Heres how you can still access the manual mask and pen tools and animate them with keyf… | tutorial | 32583 | 299 | 5 | https://www.instagram.com/reel/DUOZSN4CYIH/ |
| 58 | 2026-01-27 | This is the Object Wipe Mask Transition Effect and Heres how to do it in Adobe Premiere | tutorial | 124282 | 3818 | 25 | https://www.instagram.com/reel/DUBalh7iPWW/ |
| 59 | 2026-01-22 | The Object mask tool is now officially available in the latest update of Adobe Premiere… | news | 379695 | 9673 | 162 | https://www.instagram.com/reel/DT1BnOFiNBl/ |
| 60 | 2026-01-15 | How to create object flash in transition effects in Adobe Premiere Pro (beta) | tutorial | 292195 | 10709 | 47 | https://www.instagram.com/reel/DTir4nsCcyQ/ |
| 61 | 2026-01-05 | How to create VHS transition video editing effects in Adobe Premiere Pro | tutorial | 24084 | 448 | 5 | https://www.instagram.com/reel/DTI71MAiUsK/ |
| 62 | 2026-01-03 | How to cut to the beat using hold keyframes in Adobe Premiere Pro | tutorial | 52492 | 1353 | 10 | https://www.instagram.com/reel/DTEGmQTkrWc/ |
| 63 | 2025-12-29 | How to get that 90s/2000s flash transition music video effect | tutorial | 19200 | 255 | 2 | https://www.instagram.com/reel/DS3IMuLkkee/ |
| 64 | 2025-12-18 | This is how to create an invert + strobe flash video editing effect | tutorial | 121986 | 5007 | 28 | https://www.instagram.com/reel/DSalaLzid0L/ |
| 65 | 2025-12-08 | When you majored in Accounting but you minored in Film | other | — | 376 | 5 | https://www.instagram.com/p/DSA4seOkogg/ |
| 66 | 2025-12-07 | I was doing fine without you | other | 25216 | 389 | 19 | https://www.instagram.com/reel/DR-Jx4tiTW-/ |
| 67 | 2025-12-05 | How to create a simple dreamy glow look in Adobe Premiere | tutorial | 45133 | 1017 | 8 | https://www.instagram.com/reel/DR47_MWiSwi/ |
| 68 | 2025-12-04 | even when it comes down to just changing up the levels on your color grade, something s… | tutorial | 27093 | 441 | 5 | https://www.instagram.com/reel/DR2nvbLkpqV/ |
| 69 | 2025-12-03 | How to create custom light leak transitions with every day objects | tutorial | 30360 | 436 | 6 | https://www.instagram.com/reel/DRz908ViW7u/ |
| 70 | 2025-12-01 | How to add a film halation effect in Adobe Premiere Pro | tutorial | 119543 | 3964 | 12 | https://www.instagram.com/reel/DRulAgQDpgl/ |
| 71 | 2025-11-26 | Learn how to create this trendy rotating font text effect edit in Adobe Premiere Pro | tutorial | 33260 | 947 | 13 | https://www.instagram.com/reel/DRhvMpYCQK1/ |
| 72 | 2025-11-25 | How to create a Video inside text effect in Adobe Premiere Pro | tutorial | 201869 | 5935 | 15 | https://www.instagram.com/reel/DRfm92HkqqQ/ |
| 73 | 2025-11-24 | How to create this low pass muddy audio effect transition in Adobe premiere pro. | tutorial | 196983 | 7855 | 23 | https://www.instagram.com/reel/DRcf873kWX0/ |
| 74 | 2025-11-23 | How to animate screenshots with digital texture in adobe premiere pro | tutorial | 395568 | 19455 | 64 | https://www.instagram.com/reel/DRaC_w_iZRZ/ |
| 75 | 2025-11-22 | How to Isolate color saturation an add volumetric rays effect (Adobe premiere pro) | tutorial | 297792 | 7418 | 36 | https://www.instagram.com/reel/DRXgp7Uia5X/ |
| 76 | 2025-11-20 | This automated workflow combines the power of Photoshop actions and Premiere Pro for en… | tutorial | 148628 | 6163 | 32 | https://www.instagram.com/reel/DRSxouREpUo/ |
| 77 | 2025-11-20 | Color grading doesn’t have to be hard. Here’s a basic explanation of how it works in Ad… | tutorial | 25441 | 675 | 11 | https://www.instagram.com/reel/DRSLW4ijjHp/ |
| 78 | 2025-11-19 | Did you know After effects has 100s of built in text animation presets? Here’s a demons… | showcase | 12466 | 204 | 19 | https://www.instagram.com/reel/DRPqaOhDidM/ |
| 79 | 2025-11-18 | This is the RGB Split FX and how to use it for chromatic aberration style video editing… | tutorial | 37188 | 982 | 10 | https://www.instagram.com/reel/DRNJZ0JCUp3/ |
| 80 | 2025-11-17 | This is the new Clone Fx tool in Adobe Premiere Pro | tutorial | 40618 | 1285 | 9 | https://www.instagram.com/reel/DRKniWlCc2e/ |
| 81 | 2025-11-17 | This is the Hue vs Hue curve tool in Adobe Premiere Pro, it allows you to take one hue … | tutorial | 59904 | 1040 | 9 | https://www.instagram.com/reel/DRKah08jq_W/ |
| 82 | 2025-11-16 | How to isolate the saturation of a hue in Adobe Premiere Pro | tutorial | 360750 | 10066 | 32 | https://www.instagram.com/reel/DRH_GoficMu/ |
| 83 | 2025-11-15 | This is the new Light Leaks Video Effect in Adobe Premiere Pro | tutorial | 17680 | 414 | 3 | https://www.instagram.com/reel/DRFXtBdDiJw/ |
| 84 | 2025-11-14 | This is the new Spacer FX in the Adobe Premiere Pro Film Impact Motion Effects Update. … | tutorial | 12601 | 285 | 4 | https://www.instagram.com/reel/DRC1rnHjr-w/ |
| 85 | 2025-11-13 | How to get a tonal black and white color grade for your videos in Adobe Premiere Pro | tutorial | 15094 | 309 | 1 | https://www.instagram.com/reel/DRAMymtDn8x/ |
| 86 | 2025-11-11 | How to use the spatial scene feature on iPhone Photos App, this works on old photos too… | tutorial | — | — | 2 | https://www.instagram.com/reel/DQ66DmvEiHg/ |
| 87 | 2025-11-10 | This editing workflow is going to blow your mind, learn how to process multiple frames … | tutorial | 21393 | 502 | 8 | https://www.instagram.com/reel/DQ4c-oCDvRK/ |
| 88 | 2025-11-08 | How to get an out of bounds video effect using object masks in Adobe premiere pro (beta) | tutorial | 19855 | 494 | 17 | https://www.instagram.com/reel/DQzmBRXiWFu/ |
| 89 | 2025-11-07 | This new update is crazy 💔😢 | other | — | 17203 | 312 | https://www.instagram.com/p/DQxB7RwiQo1/ |
| 90 | 2025-11-07 | This is #projectframeforward , a powerful new video editing tool that was previewed at … | news | 11616 | 126 | 0 | https://www.instagram.com/reel/DQw1Sxcidem/ |
| 91 | 2025-11-06 | How to color grade with Vignettes and masks in Adobe Premiere Pro | tutorial | 49787 | 1215 | 8 | https://www.instagram.com/reel/DQueQtXEtYX/ |
| 92 | 2025-11-05 | Change seasons or go day to night with Google Gemeni nano banana ai model in Adobe Phot… | tutorial | 12391 | 234 | 3 | https://www.instagram.com/reel/DQsCudEkt72/ |
| 93 | 2025-11-05 | How to remove reflections in Adobe Lightroom with the new Distraction removal tools | tutorial | 11391 | 126 | 1 | https://www.instagram.com/reel/DQroAYfDkzU/ |
| 94 | 2025-11-04 | How to get this trendy inverted text blend effect! (Works in Photoshop, premiere etc!) | tutorial | 16189 | 485 | 6 | https://www.instagram.com/reel/DQo_1_wDqLt/ |
| 95 | 2025-11-03 | Check out this gritty black and white video effect with blurry chromatic aberration! #v… | tutorial | 204860 | 8986 | 19 | https://www.instagram.com/reel/DQmapq3DjRR/ |
| 96 | 2025-11-02 | How to easily create word by word text captions in Adobe Premiere Pro #videoediting | tutorial | 13643 | 245 | 9 | https://www.instagram.com/reel/DQj7YTHCfuQ/ |
| 97 | 2025-11-01 | How to add beautiful bokeh blur effects and focus blur animations in Adobe Premiere Pro | tutorial | 17001 | 337 | 17 | https://www.instagram.com/reel/DQhXfnMCXdO/ |
| 98 | 2025-10-25 | Here’s how to access the new film impact effects dashboard in the latest version of Ado… | tutorial | 13982 | 253 | 30 | https://www.instagram.com/reel/DQPOaOcjqPb/ |
| 99 | 2025-10-24 | How to record voice overs in Adobe Premiere Pro | tutorial | 15336 | 236 | 2 | https://www.instagram.com/reel/DQMv8o_CR9x/ |
| 100 | 2025-10-23 | Did you know Premiere on mobile is free and available for download in the App Store now | promo | 10074 | 151 | 13 | https://www.instagram.com/reel/DQKJv69jqFB/ |

---

## Appendix B: Methodology and limitations

- **Scope:** Latest 100 public posts by @justinodisho as of 22 Dec 2026, assembled by merging the latest Reels pages and latest image/carousel posts, de-duplicating, sorting by date and taking the top 100 (23 Oct 2025 – 19 Dec 2026): 93 videos, 6 images, 1 carousel. Collab posts authored by other accounts were excluded.
- **How Reels were analysed:** Stored media understanding (narrative summary, semantic understanding, transcript, on-screen text) for all 93 videos, in batches. This is not human playback: timing, exact UI values and audio nuance can be missed or misread.
- **Missing data:** 22 of 93 videos had empty transcripts (silent demos); steps there are reconstructed from visual/UI description and on-screen text. One video lacks a play count and one lacks likes. Private insights (reach, saves, shares, watch time) are unavailable for another creator's account.
- **Classification:** 72 tutorials, 4 promos, 7 news/concept demos, 5 showcases, 12 other (including all 7 image/carousel posts). Adobe MAX Sneaks concepts are unreleased features, reported as direction only.
- **Film Impact caveat:** Many "new Premiere effects" are Film Impact effects bundled/promoted in Premiere. Settings quoted are starting points from the Reels, not universal values.
- **Evidence discipline:** Creator-attributed steps/settings come from transcript/on-screen evidence; additions are labelled [standard practice]. Summaries are in original words; no long verbatim transcript or caption reproduction.
- **Comparison baseline:** "New" means not covered, or covered only at phone/CapCut level, in the earlier @editionbykaush report (25 skills). Overlaps are listed separately with what Justin adds.
- Nothing was uploaded, posted or messaged anywhere during this analysis.
