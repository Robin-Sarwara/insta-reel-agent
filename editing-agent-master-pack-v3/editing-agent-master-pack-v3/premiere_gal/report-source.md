# @premiere_gal — distinct editing skills (latest 100 posts/Reels)

Evidence is from captions, transcripts, on-screen text and stored media summaries of the 100 posts in `reels_index.json`, summarised in own words. Steps marked [standard practice] are general craft additions, not claimed as shown. Many Reels are sponsored/product demos and teasers for longer YouTube tutorials, so several skills are feature workflows rather than deep manual technique. NEW = genuinely distinct from the existing 42-group library; OVERLAP notes what this profile adds.

## 1. Mirror-reflection roto performance
- **Tag:** OVERLAP — clone/dual video; AI Object Mask tracking
- **What it is:** Perform to a real mirror, then composite so the reflection appears to act independently / remain after you exit frame.
- **Viewer effect:** A practical magic trick: the viewer reads one continuous room, so the impossible reflection lands harder.
- **When to use:** Short skits, music performance, product reveal with a 'double'.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro / After Effects (app not stated in Reel); roto/masking tool
- **Prerequisites:** Locked-off tripod, clean plate, marked floor positions, even lighting.
- **What the Reels showed:** Reel is a showcase only: costumed performance to a mirror, ending with her leaving frame while the reflection stays; the how-to was offered by DM, so no method/settings are evidenced.
- **Detailed steps:** [standard practice] 1) Lock camera, shoot clean plate. 2) Perform take A facing mirror, take B for reflection behaviour, keep eyelines matched. 3) Stack takes, mask along mirror frame, feather 2-6px. 4) Roto any body part crossing the mirror edge. 5) Match colour/grain, add slight mirror tint/blur on reflection layer.
- **Key settings/values:** No values shown in Reel. [standard practice] feather small; reflection opacity 92-98%, slight desaturation.
- **Common mistakes/fixes:** Camera drift breaks the mirror edge; mismatched eyeline; reflection brighter than room.
- **Pro tips:** Put tape marks for start/end positions; keep hands off the mirror plane unless roto is planned.
- **Practice exercise:** Film a 5-second wave, exit frame, leave reflection waving for 1 second.
- **Agent implementability:** Medium — OpenCV/MediaPipe person segmentation + FFmpeg overlay can automate a rough version; clean edge roto is GUI/human work.
- **Source Reel(s):** 2026-12-09 (70 likes, 13 comments, 4,302 plays) https://www.instagram.com/reel/DgvOdXDp69V/

## 2. Audio event-curve reactive generation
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

## 3. Geometry-aware (context-aware) brush painting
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

## 4. Live-preview Effects panel auditioning
- **Tag:** OVERLAP — Premiere workflow system; procedural transition library
- **What it is:** Browse Premiere v27 Effects panel with live previews on sample footage instead of a text-only list, then drag the chosen effect/transition on.
- **Viewer effect:** Faster, less guesswork when choosing glitch/kaleidoscope/distortion looks.
- **When to use:** Any Premiere edit, especially exploring unfamiliar effects.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere Pro v27 (as shown)
- **Prerequisites:** Clips on timeline with handles for transitions.
- **What the Reels showed:** Hovered Blur & Sharpen / Light and Glow for preview, then dragged a Glitch transition between clips.
- **Detailed steps:** 1) Open Effects panel. 2) Hover categories to preview. 3) Shortlist 2-3. 4) Drag onto clip/cut. 5) Tune in Effect Controls; compare bypass on/off [standard practice].
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Choosing by preview thumbnail alone; transitions with insufficient clip handles.
- **Pro tips:** Audition on your actual footage — previews use sample media.
- **Practice exercise:** Apply three different transitions to the same cut and pick by playback, not name.
- **Agent implementability:** Low — GUI feature; agent equivalent is rendering FFmpeg filter previews/contact sheets (Medium for that workaround).
- **Source Reel(s):** 2026-11-11 (594 likes, 35 comments, 14,169 plays) https://www.instagram.com/reel/DfnI902J4fL/; 2025-09-12 (1300 likes, 705 comments, 70,040 plays) https://www.instagram.com/reel/DOglh96CRL6/

## 5. AI reframe / aspect-ratio outpainting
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

## 6. Generative time-of-day / reference-frame shot transformation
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

## 7. Voice-guided generative sound effects (prompt + record guide)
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

## 8. Transcript-based profanity censoring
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

## 9. AI first/last-frame bridge transition and title morph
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

## 10. Prompt-driven AI rough cut with review-before-commit
- **Tag:** OVERLAP — AI auto-editing workflow
- **What it is:** Describe the desired rough cut in text; AI finds best takes, removes filler/silence/repeated lines, optionally places B-roll; editor approves cuts before committing.
- **Viewer effect:** Talking-head/podcast rough cut in minutes instead of manual selects.
- **When to use:** Explainers, podcasts, interviews, mockumentary A-roll.
- **Difficulty:** Intermediate
- **Apps/tools:** AutoEdit Claude Creator Mode in Premiere; Eddie AI; OpusClip (as shown)
- **Prerequisites:** Raw talking-head footage; clear brief (target length, tone, must-keep lines).
- **What the Reels showed:** AutoEdit claimed rough cut under two minutes, good at repeated lines/filler/off-topic, weaker with intense movement, per-line keep/cut review. Eddie built 2-3 minute cut by chat prompts and placed B-roll over A-roll, then sent to Premiere. OpusClip shown as automated short-form editor (limited detail).
- **Detailed steps:** 1) Load raw footage. 2) Prompt structure/length/style. 3) Generate rough cut. 4) Review each suggested cut, restore misses. 5) Polish in Premiere (B-roll, captions, audio) [standard practice].
- **Key settings/values:** Shown: 1-3 minute processing claim; target 2-3 minutes in Eddie example.
- **Common mistakes/fixes:** Trusting it with action/movement footage; AI removes a joke's setup.
- **Pro tips:** Treat output as selects, not final; keep original timeline duplicated [standard practice].
- **Practice exercise:** Rough-cut a 5-minute talking clip to 90 seconds, note every wrong cut.
- **Agent implementability:** High (core) — Whisper transcript + LLM edit decision list + FFmpeg concat; B-roll placement Medium (needs visual search).
- **Source Reel(s):** 2026-08-11 (262 likes, 193 comments, 21,805 plays) https://www.instagram.com/reel/Db6cYhkS1o1/; 2026-02-20 (45 likes, 25 comments, 3,245 plays) https://www.instagram.com/reel/DU_TOLFAVnU/; 2025-10-14 (57 likes, 21 comments, 2,819 plays) https://www.instagram.com/reel/DPzfiaTkks5/

## 11. Premiere Color Mode hierarchy and colour-shift controls
- **Tag:** OVERLAP — professional colour system (LOG/LUT/scopes)
- **What it is:** Grade at clip, group or sequence level in the rebuilt Color Mode, using preselected-colour shift controls (sat/hue/lum) and non-destructive style modules/presets.
- **Viewer effect:** Faster selective colour fixes and reusable looks without stacking Lumetri instances.
- **When to use:** Series content needing consistent look; fixing one colour family.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro beta Color Mode (as shown)
- **Prerequisites:** White-balanced, correctly exposed base grade [standard practice].
- **What the Reels showed:** Explained clip/group/sequence operational adjustments, style presets and LUTs; colour-shift controls isolate specific colours; hundreds of style presets adjustable via non-destructive modules for reuse.
- **Detailed steps:** 1) Correct exposure/WB at clip level. 2) Move shared look to group/sequence level. 3) Use colour-shift to refine one hue family. 4) Save style module for reuse. 5) Check skin tones after selective shifts [standard practice].
- **Key settings/values:** Shown controls: Sat/Hue/Lum Shift. No numeric values shown.
- **Common mistakes/fixes:** Selective shift also hits skin tones (Reel flags this; solution is object mask, next skill).
- **Pro tips:** Build look once at sequence level, fix outliers per clip.
- **Practice exercise:** Grade three clips with one sequence-level look, then fix only the outlier clip.
- **Agent implementability:** Medium — FFmpeg eq/huesaturation/curves + LUT (lut3d) approximates; hierarchy bookkeeping is scriptable, GUI modules are not.
- **Source Reel(s):** 2026-05-05 (236 likes, 245 comments, 6,308 plays) https://www.instagram.com/reel/DX9rgWkJHQr/; 2026-08-06 (198 likes, 31 comments, 66,553 plays) https://www.instagram.com/reel/DbtP-dJJwbN/

## 12. Object-mask tracked local colour/exposure correction
- **Tag:** OVERLAP — AI Object Mask tracking; professional colour system
- **What it is:** Select a subject with Object Mask, track forward/backward, then adjust only that region's exposure/colour with feathered edges.
- **Viewer effect:** Underexposed subject pops while background stays moody; directs viewer attention.
- **When to use:** Interviews, staircase/stage shots, product hero moments.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro beta Color Mode Object Mask (as shown)
- **Prerequisites:** Subject clearly separable from background.
- **What the Reels showed:** Masked woman on dim staircase, tracked both directions, raised exposure only on her; backslash toggles before/after; right-click Edit Properties / Effect Controls adds feathering.
- **Detailed steps:** 1) Object Mask -> click subject. 2) Track forward and backward. 3) Raise exposure/colour on adjustment. 4) Feather mask edge. 5) Toggle before/after (backslash) and check edge crawl in motion [standard practice].
- **Key settings/values:** Shown: backslash before/after; feather control exists, no value given.
- **Common mistakes/fixes:** Hard mask edge halos; tracking drifts on occlusion.
- **Pro tips:** Feather more for soft light, less for hard sunlight [standard practice]; re-track problem sections.
- **Practice exercise:** Brighten only the speaker in a dim room clip by about one stop.
- **Agent implementability:** Medium — SAM/MediaPipe segmentation + OpenCV feathered composite + FFmpeg; tracking quality varies.
- **Source Reel(s):** 2026-07-28 (1096 likes, 192 comments, 2,128,975 plays) https://www.instagram.com/reel/DbWWkuqhR22/; 2026-08-06 (198 likes, 31 comments, 66,553 plays) https://www.instagram.com/reel/DbtP-dJJwbN/

## 13. Automatic project-panel sorting by asset type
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

## 14. Video-to-sound automatic ambience and transition SFX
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

## 15. Music Remix to exact duration with natural ending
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

## 16. One-click promptless AI effect apps
- **Tag:** OVERLAP — AI replacement/generation; text animation presets
- **What it is:** Pick a prebuilt AI 'app' (glam title, super zoom, car crash) and supply only text or a photo — no prompt engineering.
- **Viewer effect:** Viral-style effects in seconds for social content.
- **When to use:** Hooks, title cards, comedy stunts.
- **Difficulty:** Beginner
- **Apps/tools:** Artlist AI Toolkit Apps (as shown)
- **Prerequisites:** One good photo or short text string.
- **What the Reels showed:** Typed name into Glam Title for chrome text animation; yoga photo into Super Zoom; full-body photo into Car Crash effect; categories include Viral/Editing Tools/Camera Movement/Typography.
- **Detailed steps:** 1) Choose app by desired effect. 2) Upload photo/type text. 3) Generate. 4) Trim best 1-2 seconds for hook [standard practice].
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Effect reads as template everyone else used; face distortion.
- **Pro tips:** Use as hook, then cut to real footage quickly [standard practice].
- **Practice exercise:** Make three hook variants of one photo with different apps; pick by first-frame clarity.
- **Agent implementability:** Low/Medium — needs the specific model/app API; zoom/title approximations via FFmpeg/Pillow are High.
- **Source Reel(s):** 2026-07-09 (254 likes, 49 comments, 7,522 plays) https://www.instagram.com/reel/Dak_nTXpGNR/

## 17. In-editor stock and layered asset-library workflow
- **Tag:** OVERLAP — procedural transition library; Premiere workflow system
- **What it is:** Search stock/effects/transitions/titles inside the editor, import at chosen resolution, and customise the layered timeline assets that arrive.
- **Viewer effect:** No download-import round trip; transitions/titles stay editable layer by layer.
- **When to use:** Fast social edits, seasonal (Halloween) looks, social assets.
- **Difficulty:** Beginner
- **Apps/tools:** Gal Toolkit MAX for Premiere/After Effects (as shown)
- **Prerequisites:** Toolkit installed; project resolution decided.
- **What the Reels showed:** Stock tab claimed 1M+ free images/videos (Unsplash/Pexels), searched 'flamingo', chose 1920x1080, imported to project. Halloween transitions arrived pre-layered for customising; library claimed 2,500+ FX/presets, object transitions, complex titles, social assets, free plan 110 assets.
- **Detailed steps:** 1) Open toolkit panel. 2) Search keyword/category. 3) Choose resolution (avoid biggest file if unneeded). 4) Import/apply. 5) Open layers and recolour/retime to fit [standard practice].
- **Key settings/values:** Shown: 1920x1080 choice; library counts as claimed in Reels.
- **Common mistakes/fixes:** Importing max resolution slows timeline; uncustomised template look.
- **Pro tips:** Match stock resolution to sequence; change one colour/font so it feels bespoke [standard practice].
- **Practice exercise:** Build a 10-second intro using only in-panel stock + one layered transition, customised.
- **Agent implementability:** High (stock part) — stock APIs + FFmpeg; layered template customisation Medium via Pillow/MoviePy recreation.
- **Source Reel(s):** 2026-07-06 (71 likes, 12 comments, 2,848 plays) https://www.instagram.com/reel/DadoaHePQ9V/; 2026-10-28 (53 likes, 16 comments, 2,228 plays) https://www.instagram.com/reel/DfC7ergpAKN/; 2026-10-14 (41 likes, 21 comments, 2,166 plays) https://www.instagram.com/reel/DefEdzfpKH7/; 2026-05-18 (134 likes, 62 comments, 4,663 plays) https://www.instagram.com/reel/DYfjGFGh-1O/; 2026-08-13 (213 likes, 411 comments, 7,300 plays) https://www.instagram.com/reel/Db_ZTSgpxX4/

## 18. Clipboard image paste straight to timeline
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

## 19. Pose match-cut across changing locations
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

## 20. AI avatar pickup lines and multilingual dub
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

## 21. Recreate missing B-roll from an archival photo (edit, then animate)
- **Tag:** OVERLAP — AI image workflows; AI replacement/generation
- **What it is:** Edit a still photo with preservation constraints, then image-to-video animate it into B-roll that never existed; same consistency prompting relocates subjects/characters.
- **Viewer effect:** Personal-history stories get visuals; character identity stays recognisable across scenes.
- **When to use:** Documentary backstory, product/character consistency, social skits.
- **Difficulty:** Intermediate
- **Apps/tools:** Artlist AI Toolkit; Nano Banana 2 / Nano Banana Pro; Kling 3.0; Veo 3.1 (as shown)
- **Prerequisites:** Rights-cleared photo; specific prompt listing what must NOT change.
- **What the Reels showed:** Childhood Polaroid: prompt added a 1999 camcorder, kept border/handwriting/expression, 1:1 ratio; then animated girl lifting camcorder to viewfinder, 4 seconds. Dog relocated to tropical island keeping features, harness removed, vertical expansion specified, then animated with bark audio. City photo + giant creature, then waved as first frame.
- **Detailed steps:** 1) Upload photo, choose image model + ratio matching source. 2) Prompt: change X, keep A/B/C unchanged. 3) Generate variants, pick. 4) Image-to-video with one simple action. 5) Specify counts ('bark once') and duration [standard practice from Reel tip].
- **Key settings/values:** Shown: 1:1 for Polaroid; 4s animation; vertical 1080x1920 expansion prompt; upscale before animate.
- **Common mistakes/fixes:** Model changes face/expression; too many actions in one prompt.
- **Pro tips:** Write preservation list explicitly; one action per generation.
- **Practice exercise:** Animate a family photo with one small action, keeping faces unchanged.
- **Agent implementability:** Medium — image/video model APIs; agent does prompt structure, FFmpeg finishing.
- **Source Reel(s):** 2026-03-19 (135 likes, 17 comments, 4,696 plays) https://www.instagram.com/reel/DWEvcg_ifkc/; 2026-01-26 (152 likes, 54 comments, 12,891 plays) https://www.instagram.com/reel/DT-3fJ5CYH7/; 2025-11-24 (100 likes, 19 comments, 3,002 plays) https://www.instagram.com/reel/DRckuM_DwXQ/; 2025-08-29 (109 likes, 67 comments, 4,485 plays) https://www.instagram.com/reel/DN8h4qEEYYT/

## 22. Generative-fill selection strategy and preserve prompts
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

## 23. Harmonize-then-composite a person into a scene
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

## 24. Camera-angle variants of a finished design for A/B testing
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

## 25. Rounded-crop offset animation
- **Tag:** OVERLAP — split-screen & rounded-border layouts
- **What it is:** Apply Premiere's Rounded Crop effect instead of mask+expand, and keyframe its offset parameter for a sliding rounded window.
- **Viewer effect:** Modern rounded-corner inset that moves, no manual mask work.
- **When to use:** Picture-in-picture, social layouts, screen-recording insets.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere Pro Rounded Crop effect (as shown)
- **Prerequisites:** Clip scaled to inset size [standard practice].
- **What the Reels showed:** Rapid tip: rounded corner normally needs mask and expand; now apply Rounded Crop, adjust, keyframe offset to animate.
- **Detailed steps:** 1) Apply Rounded Crop. 2) Set corner radius. 3) Keyframe offset start/end. 4) Ease keyframes [standard practice].
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Radius too large eats content; offset reveals edge artefacts.
- **Pro tips:** Pair with subtle drop shadow for separation [standard practice].
- **Practice exercise:** Animate a rounded inset sliding in from screen edge.
- **Agent implementability:** High — Pillow rounded-rectangle mask + FFmpeg overlay with animated position.
- **Source Reel(s):** 2025-11-13 (190 likes, 54 comments, 4,556 plays) https://www.instagram.com/reel/DRASh21ift9/

## 26. Alpha effect removal of fake-PNG / solid backgrounds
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

## 27. Text Animator curves and spooky title stack (Wiggle + Grow + Echo Glow)
- **Tag:** OVERLAP — text animation presets; procedural motion (Wiggle/Clone/Spacer)
- **What it is:** Animate static text with Premiere Text Animator and tune animation curves; stack Wiggle (range/speed), Grow (destination scale) and Echo Glow for a horror title.
- **Viewer effect:** Boring text gains motion; spooky title shakes, grows and glows readably.
- **When to use:** Titles, Halloween/horror, social hooks.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere Pro title effects (as shown)
- **Prerequisites:** Title in a fitting font; readable at final size.
- **What the Reels showed:** Text Animator tip with adjustable animation curves for speed. Spooky stack: type text, Wiggle customised in Effect Controls, Grow in destination mode initial 50% to target 100%, Echo Glow customised for readability.
- **Detailed steps:** 1) Type title. 2) Add Text Animator/Wiggle, set range+speed. 3) Add Grow destination 50->100. 4) Add Echo Glow, tune until readable. 5) Check at phone size [standard practice].
- **Key settings/values:** Shown: Grow initial scale 50%, target 100%, destination mode.
- **Common mistakes/fixes:** Glow/wiggle so strong text unreadable; every title wiggling = noise.
- **Pro tips:** Animate one hero word, keep supporting text still [standard practice].
- **Practice exercise:** Build a horror title that grows and shakes but stays readable on a phone.
- **Agent implementability:** High — Pillow text rendering + MoviePy/FFmpeg scale, jitter, glow (blur composite) keyframes.
- **Source Reel(s):** 2025-11-13 (190 likes, 54 comments, 4,556 plays) https://www.instagram.com/reel/DRASh21ift9/; 2025-10-21 (125 likes, 47 comments, 7,336 plays) https://www.instagram.com/reel/DQFSmHAkg6a/

## 28. Search-by-song music matching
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

## 29. Remote cloud filespace and camera-to-cloud team workflow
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

## 30. Premiere mobile edit with desktop handoff
- **Tag:** OVERLAP — Premiere workflow system; word-by-word auto captions
- **What it is:** Full phone workflow: order clips, pinch-zoom timeline, split/delete, layer/reposition, transitions, Enhance Speech, soundtracks, animated captions, export or send project to desktop.
- **Viewer effect:** Rough social edit anywhere, polished later on desktop without rebuilding.
- **When to use:** Travel, events, quick Reels, client previews.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere mobile (free, as shown) + Creative Cloud
- **Prerequisites:** Adobe account signed in for desktop handoff.
- **What the Reels showed:** Created project from photo library in order, split/delete, dragged clip to layer above, pinch zoom, transition via translucent rectangle, Enhance Speech sliders, Soundtracks music, CC animated caption presets/fonts/colours, export or send project to Premiere desktop.
- **Detailed steps:** 1) Select media in story order. 2) Split/delete dead parts. 3) Layer B-roll, pinch-scale. 4) Add transitions. 5) Enhance Speech, add soundtrack. 6) Generate captions, style. 7) Export or send to desktop.
- **Key settings/values:** Shown controls: speech enhancement + background-noise amounts (no values).
- **Common mistakes/fixes:** Caption style unreadable; music overpowering speech [standard practice].
- **Pro tips:** Do captions last, after picture lock [standard practice].
- **Practice exercise:** Cut a 30-second phone edit, then finish it on desktop.
- **Agent implementability:** High (agent equivalent) — FFmpeg trim/concat/overlay, Whisper captions, loudness; phone GUI itself Low.
- **Source Reel(s):** 2025-10-06 (253 likes, 70 comments, 7,742 plays) https://www.instagram.com/reel/DPed9wXifX-/

## 31. SFX-only sound design (no music)
- **Tag:** OVERLAP — audio design (low-pass muffle + voiceover)
- **What it is:** Rebuild a scene's soundtrack from sound effects alone to prove how much story/emotion SFX carry; know iconic meme SFX and their origins for comedy timing.
- **Viewer effect:** Viewer feels every action; silence/music gaps become intentional.
- **When to use:** Comedy, trailers, sound-design showcases, meme edits.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro + SFX library (library promoted in Reel)
- **Prerequisites:** Picture lock; dialogue separated from effects [standard practice].
- **What the Reels showed:** Reel asks what a clip sounds like without music and only sound effects, then promotes her SFX library. Companion Reels trace famous scream/goat SFX origins and suggest unexpected sounds surprise audiences.
- **Detailed steps:** 1) Mute music. 2) List every visible action. 3) Layer literal SFX, then emotional sweeteners. 4) Leave one deliberate silence before a hit [standard practice]. 5) Mix dialogue first, SFX around it.
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Every action sonified = cartoon overload; library SFX at uniform volume.
- **Pro tips:** Vary distance: close actions loud/dry, far actions quiet/reverberant [standard practice].
- **Practice exercise:** Re-sound a 15-second clip with zero music.
- **Agent implementability:** Medium — SFX library/API + FFmpeg mixing/ducking; creative selection is human/LLM judgement.
- **Source Reel(s):** 2025-09-22 (116 likes, 130 comments, 5,726 plays) https://www.instagram.com/reel/DO6cxEYCYO9/; 2025-05-12 (147 likes, 5 comments, 5,204 plays) https://www.instagram.com/reel/DJjwrj8Mzua/; 2025-05-03 (108 likes, 8 comments, 11,433 plays) https://www.instagram.com/reel/DJMrCiKN9zi/

## 32. Native Film Impact effects and 'Surprise Me' randomisation
- **Tag:** OVERLAP — procedural transition library; halation/light leaks/glint
- **What it is:** Use the 90+ Film Impact effects/transitions now built into Premiere (Camera Wiggle, VHS transition etc.), including Surprise Me to randomise a look.
- **Viewer effect:** Plugin-grade transitions without separate subscription; randomisation breaks creative ruts.
- **When to use:** Music videos, retro edits, fast social cuts.
- **Difficulty:** Beginner
- **Apps/tools:** Premiere Pro native Film Impact integration (as shown)
- **Prerequisites:** Clip handles for transitions [standard practice].
- **What the Reels showed:** Announced Film Impact baked into Premiere with 90+ customizable effects/transitions, demonstrated Camera Wiggle and Surprise Me button; VHS-style retro cuts in summary.
- **Detailed steps:** 1) Browse effects (live preview). 2) Drag onto clip/cut. 3) Hit Surprise Me for variants. 4) Tame parameters to taste [standard practice].
- **Key settings/values:** Shown: 90+ effects/transitions claim.
- **Common mistakes/fixes:** Random look clashes with brand/story; effect on every cut.
- **Pro tips:** Randomise to discover, then apply deliberately to 2-3 moments.
- **Practice exercise:** Generate five Surprise Me variants of one cut, keep one.
- **Agent implementability:** Medium — FFmpeg glitch/VHS/wiggle approximations scriptable; exact presets GUI-only.
- **Source Reel(s):** 2025-09-12 (1300 likes, 705 comments, 70,040 plays) https://www.instagram.com/reel/DOglh96CRL6/; 2026-11-11 (594 likes, 35 comments, 14,169 plays) https://www.instagram.com/reel/DfnI902J4fL/

## 33. Giant-person composite pipeline (expand, animate, key, unify)
- **Tag:** OVERLAP — chroma key; AI replacement/generation; colour/filters/glow/curves
- **What it is:** Storyboard, expand a tight stock frame via still + generative expand, animate it, composite greenscreen performance with Ultra Key, unify with retro grade/grain, finish with scale-selling SFX.
- **Viewer effect:** A person towers over a carnival/location convincingly enough for a skit.
- **When to use:** Comedy skits, forced-perspective gags, ads.
- **Difficulty:** Advanced
- **Apps/tools:** Photoshop generative expand, Artlist image-to-video (Pro Veo 3), Premiere Ultra Key (as shown)
- **Prerequisites:** Storyboard; greenscreen footage lit to match plate [standard practice].
- **What the Reels showed:** Stock Ferris-wheel frame too tight, exported still, expanded in Photoshop, animated 5s, added greenscreen shots, Ultra Key removed green, retro grades + film grain for cohesion, giant steps + carnival ambience SFX.
- **Detailed steps:** 1) Storyboard scale/eyeline. 2) Export still, generative-expand frame. 3) Animate plate. 4) Key greenscreen, scale/position. 5) Match grade, add grain. 6) Add giant footsteps/ambience.
- **Key settings/values:** Shown: 5-second generated plate.
- **Common mistakes/fixes:** Plate animation moves but subject lighting static; key fringe on hair.
- **Pro tips:** Grain + shared grade hide composite seams; SFX sell size more than pixels.
- **Practice exercise:** Composite yourself giant over a street plate with footsteps.
- **Agent implementability:** Medium — rembg/chroma key + FFmpeg composite/grain; plate expansion/animation needs model APIs.
- **Source Reel(s):** 2025-09-04 (308 likes, 32 comments, 9,916 plays) https://www.instagram.com/reel/DOMLFdVAeRq/

## 34. After Effects 3D camera target-layer fly-through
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

## 35. Distant PA / airport speaker voice chain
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

## 36. Monster / demon voice chain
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

## 37. Zoning-out keyframed lowpass + reverb
- **Tag:** OVERLAP — audio design (low-pass muffle + voiceover)
- **What it is:** Keyframe lowpass cutoff and reverb dry/wet together: normal = cutoff high, mostly dry; zoned out = cutoff about 1kHz, wet up/dry down.
- **Viewer effect:** Subjective POV: world goes muffled and distant as character dissociates.
- **When to use:** Party scenes, anxiety/dissociation beats, comedy daydream.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro lowpass + reverb (as shown)
- **Prerequisites:** Music/ambience stem separate from dialogue [standard practice].
- **What the Reels showed:** Expanded effects in Effect Controls, keyframed cutoff and dry/wet; normal state cutoff all the way up, reverb more dry; zoned state cutoff down to about 1k, wet up, dry down.
- **Detailed steps:** 1) Add lowpass + reverb to music/ambience. 2) Keyframe cutoff, dry, wet at normal state. 3) Later keyframes: cutoff ~1kHz, wet up, dry down. 4) Ease transitions over 1-2s [standard practice].
- **Key settings/values:** Shown value: cutoff about 1kHz when zoned out.
- **Common mistakes/fixes:** Applying to dialogue too, losing plot lines; transition too abrupt.
- **Pro tips:** Pair with slight slow zoom/focus pull for full POV [standard practice].
- **Practice exercise:** Zone out a party track over 3 seconds, then snap back.
- **Agent implementability:** High — FFmpeg lowpass with animated frequency + aecho wet/dry automation via segment crossfades.
- **Source Reel(s):** 2025-07-14 (1107 likes, 60 comments, 23,044 plays) https://www.instagram.com/reel/DMGaxe3N42j/

## 38. Voice-to-voice conversion and TTS voice design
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

## 39. Liquid-glass UI/title look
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

## 40. Retro filmstrip vertical split-screen stack
- **Tag:** OVERLAP — split-screen & rounded-border layouts; halation/light leaks/glint
- **What it is:** Stack three clips, overlay duplicated Old Film Frame per clip, add Dust & Scratches per clip, nest each, copy one retro grade across, nest all, film-burn transition, projector SFX with fade.
- **Viewer effect:** Cohesive vintage filmstrip montage from unrelated clips.
- **When to use:** Car/travel montages, nostalgia edits, vertical social.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro + Gal Toolkit overlays/grades/transitions/SFX (as shown)
- **Prerequisites:** Three clips cropped to strip positions [standard practice].
- **What the Reels showed:** Applied Old Film Frame 04 over all clips, scaled/repositioned to first, duplicated (Alt/Option-drag) to others with extra tracks, Dust & Scratches 09/10 per clip, nested each clip, Retro 05 grade copied/pasted, nested all as Retro Strip, film-burn/scratch transitions, projector SFX lowered with fade.
- **Detailed steps:** 1) Stack clips. 2) Frame overlay per clip (duplicate, reposition). 3) Dust/scratches per clip. 4) Nest each, apply+copy grade. 5) Nest all, add burn transition. 6) Projector SFX, lower volume, fade.
- **Key settings/values:** Shown assets: Old Film Frame 04, Dust & Scratches 09/10, Retro 05.
- **Common mistakes/fixes:** Grade applied before nesting inconsistently; SFX too loud.
- **Pro tips:** Copy-paste attributes for identical grade across strips.
- **Practice exercise:** Build a three-strip retro montage from phone clips.
- **Agent implementability:** High — FFmpeg hstack/vstack, grain/scratch overlays, curves/LUT, film-burn via blend; Pillow frames.
- **Source Reel(s):** 2025-05-27 (47 likes, 41 comments, 2,831 plays) https://www.instagram.com/reel/DKKO_EqspOw/

## 41. Hide jump cuts with Transform motion blur
- **Tag:** OVERLAP — motion blur; keyframes & easing graphs
- **What it is:** Adjustment layer over cut point with Transform scale/position keyframes, eased, shutter angle maxed, subject pushed laterally on second keyframe, short cross-dissolve, optional graphic slide-in.
- **Viewer effect:** Jump cut disappears inside a motivated zoom/push; viewer notices graphic, not edit.
- **When to use:** Talking-head retention editing, tutorials, vlogs.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro adjustment layer + Transform effect (as shown)
- **Prerequisites:** Cut point with a few frames either side; graphic asset optional.
- **What the Reels showed:** Placed adjustment layer with cut in middle, keyframed scale/position zooming to face at cut, ease out/in, bumped shutter angle for maximum motion blur, extended layer, added short cross-dissolve; centre face was unaffected, so moved position right/left on second keyframe to push subject sideways under blur; graphic slide-in fills space and distracts.
- **Detailed steps:** 1) Adjustment layer centred on cut. 2) Transform keyframes: scale up + position shift at cut. 3) Ease out/in. 4) Shutter angle high/max. 5) Short cross-dissolve on cut. 6) Optional graphic slide-in opposite push.
- **Key settings/values:** Shown: maximum shutter angle advice; no numeric scale/duration.
- **Common mistakes/fixes:** Zooming into centre leaves face sharp and cut visible (Reel's key lesson).
- **Pro tips:** Lateral push is the trick — blur must move across the subject.
- **Practice exercise:** Hide three jump cuts in a talking clip; check frame-by-frame.
- **Agent implementability:** High — FFmpeg zoompan/crop animation + tmix/boxblur motion smear + xfade; MoviePy easier keyframes.
- **Source Reel(s):** 2025-05-21 (533 likes, 75 comments, 11,982 plays) https://www.instagram.com/reel/DJ6tDq8s-Go/

## 42. Product mockup image-to-video animation
- **Tag:** OVERLAP — AI replacement/generation; AI image workflows
- **What it is:** Upload a designed still/mockup, prompt one motion, generate 5-10s at 1080p in chosen aspect ratio; text-to-image first if no still exists.
- **Viewer effect:** Static product/design becomes a moving ad shot with realistic light/shadow.
- **When to use:** Product ads, book/coffee packaging, cinematic B-roll.
- **Difficulty:** Beginner
- **Apps/tools:** Artlist image-to-video; Adobe Firefly Generate Video (as shown)
- **Prerequisites:** High-res mockup with clean edges; brand text checked after [standard practice].
- **What the Reels showed:** Uploaded VHS-tape and cup mockups, prompted hand pickup, 5/10s, 1080p, ratio follows image, parallel generations while waiting. Firefly: coffee-bag mockup start frame, vertical 1080p, beans falling; three aspect ratios landscape/vertical/square; commercial-safe model note.
- **Detailed steps:** 1) Upload still (skip text-to-image). 2) Prompt single motion + camera. 3) Choose duration/resolution/ratio. 4) Generate variants in parallel. 5) Trim, add real logo/text overlay if warped [standard practice].
- **Key settings/values:** Shown: 5 or 10 seconds, 1080p, three aspect ratios.
- **Common mistakes/fixes:** Text on packaging warps; too much motion melts product shape.
- **Pro tips:** Small motion, locked camera for product integrity [standard practice].
- **Practice exercise:** Animate a product photo with one falling-ingredient motion.
- **Agent implementability:** Medium — image-to-video API; Ken Burns fallback High via FFmpeg zoompan.
- **Source Reel(s):** 2025-05-29 (71 likes, 13 comments, 3,169 plays) https://www.instagram.com/reel/DKPXaNaM68S/; 2025-04-29 (56 likes, 13 comments, 3,185 plays) https://www.instagram.com/reel/DJCL2-Ot_5a/; 2025-04-24 (358 likes, 31 comments, 1,878,674 plays) https://www.instagram.com/reel/DI1oNZUNvy7/

## 43. AI thumbnail sketch-to-designer handoff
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

## 44. MOGRT template customisation beyond exposed controls
- **Tag:** OVERLAP — scrolling-strip/calendar templates; text animation presets
- **What it is:** Customise motion-graphics templates in Premiere and After Effects so they feel original, not stock.
- **Viewer effect:** Template speed with bespoke brand feel.
- **When to use:** Slideshows, lower-thirds, channel packages.
- **Difficulty:** Intermediate
- **Apps/tools:** Premiere Pro + After Effects MOGRTs; Storyblocks templates (as shown)
- **Prerequisites:** Template with editable layers; brand fonts/colours [standard practice].
- **What the Reels showed:** Webinar promotion only: promised pro template-editing tips in both apps and making templates feel self-made; no steps/settings in Reel, so evidence is thin.
- **Detailed steps:** [standard practice] 1) Change fonts/colours to brand. 2) Retime in/out to voiceover. 3) Replace shapes/texture. 4) Open in AE to edit unexposed layers. 5) Save as own preset.
- **Key settings/values:** No values shown.
- **Common mistakes/fixes:** Only changing text = recognisable stock template.
- **Pro tips:** Change timing curve + one shape; viewers notice rhythm first [standard practice].
- **Practice exercise:** Customise one slideshow template three ways for three brands.
- **Agent implementability:** Low — MOGRT/AE GUI; agent recreation in MoviePy/Pillow Medium.
- **Source Reel(s):** 2025-06-11 (81 likes, 81 comments, 5,002 plays) https://www.instagram.com/reel/DKwpl1ONGu0/
