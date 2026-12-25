# Editing Skills Progress Ledger (127 Skills)

Source of truth: [SKILL_INDEX.md](../editing-agent-master-pack-v3/editing-agent-master-pack-v3/SKILL_INDEX.md)

- **done**: verified end-to-end render + passed validator
- **in-progress**: currently being implemented / tested in this phase
- **pending**: not yet started
- **not_implemented**: explicitly deferred with reason

Phase 8 Summary: `67` done · `10` in-progress · `50` pending · `0` not_implemented (total: `127`)

| # | Skill | Slug | Difficulty | Implementability | Status | Notes |
|---:|---|---|---|---|---|---|
| 1 | CapCut timeline basics and project workflow | [capcut-timeline-basics-workflow](editing/capcut-timeline-basics-workflow.md) | Beginner | High | done | Verified 2026-12-25 on McLaren P1: `01_capcut_timeline_basics_workflow.mp4` (9:16, 3 splits, split entrance + PIP) |
| 2 | Keyframe animation and easing graphs | [keyframe-easing-graphs](editing/keyframe-easing-graphs.md) | Beginner | High | done | Verified 2026-12-23 on Jesko: `01_keyframe_easing_graphs.mp4` (4 keyframes, scale_delta=0.14, pan=48.9px) |
| 3 | Beat-sync editing and rapid montage | [beat-sync-montage](editing/beat-sync-montage.md) | Beginner | High | done | Verified 2026-12-22: `01_beat_sync_montage.mp4` (26 cuts, 7.93s) + `09_combined_gemini_plan.mp4` (30 cuts) |
| 4 | Masking and feathered reveals | [masking-feathered-reveals](editing/masking-feathered-reveals.md) | Intermediate | High | done | Verified 2026-12-22: `02_masking_feathered_reveals.mp4` (feather=70px, 152 reveal frames) |
| 5 | Splice/blend modes and opacity transitions | [splice-blend-opacity-transitions](editing/splice-blend-opacity-transitions.md) | Beginner | High | done | Verified 2026-12-23 on Jesko: `02_splice_blend_opacity_transitions.mp4` (screen blend, 3 transitions, 0.9s) |
| 6 | Text animation presets | [text-animation-presets](editing/text-animation-presets.md) | Beginner | High | done | Verified 2026-12-22: `03_text_animation_presets.mp4` (jumping_note, safe-zone bbox verified) |
| 7 | Video-inside-text (text as a mask) | [video-inside-text](editing/video-inside-text.md) | Intermediate | High | done | Verified 2026-12-23 on Jesko: `03_video_inside_text.mp4` (96 mask frames, safe bbox) + combined |
| 8 | Text-bar strip reveal | [text-bar-strip-reveal](editing/text-bar-strip-reveal.md) | Beginner | High | done | Verified 2026-12-23 on Jesko: `04_text_bar_strip_reveal.mp4` (10 strips, 66 reveal frames) |
| 9 | Slide, zoom and photo-movement animation | [slide-zoom-photo-movement](editing/slide-zoom-photo-movement.md) | Beginner | High | done | Verified 2026-12-23 on Jesko: `05_slide_zoom_photo_movement.mp4` (4 zoom segments, 16px diary border) |
| 10 | Movie carousel and curved panel compositions | [movie-carousel-curved-panels](editing/movie-carousel-curved-panels.md) | Intermediate | High | done | Verified 2026-12-23 on Pagani Utopia: `01_movie_carousel_curved_panels.mp4` (3 curved panels, reflections, 6.65 MB) |
| 11 | Cutout, background removal/replacement and stroke outlines | [cutout-background-stroke-outline](editing/cutout-background-stroke-outline.md) | Intermediate | Medium | in-progress | Phase 8 |
| 12 | Privacy face-blur that follows the subject | [privacy-face-blur-tracking](editing/privacy-face-blur-tracking.md) | Intermediate | Medium | in-progress | Phase 8 |
| 13 | Clone / dual-video effect | [clone-dual-video-effect](editing/clone-dual-video-effect.md) | Intermediate | Medium | in-progress | Phase 8 |
| 14 | Eye-masking composite | [eye-masking-composite](editing/eye-masking-composite.md) | Advanced | Medium | in-progress | Phase 8 |
| 15 | Chroma key (green-screen removal) | [chroma-key-green-screen](editing/chroma-key-green-screen.md) | Intermediate | High | done | Verified 2026-12-23 on Pagani Utopia: `02_chroma_key_green_screen.mp4` (99.28% keyed, spill-cleaned amber sparks) |
| 16 | Motion blur | [motion-blur-polish](editing/motion-blur-polish.md) | Beginner | High | done | Verified 2026-12-23 on Jesko: `06_motion_blur_polish.mp4` (300 frames, delta=1.68, blur=50/blend=20) |
| 17 | Reverse and unlink utilities | [reverse-boomerang-utility](editing/reverse-boomerang-utility.md) | Beginner | High | done | Verified 2026-12-23 on Pagani Utopia: `03_reverse_boomerang_utility.mp4` (boomerang, 149 reversed frames) |
| 18 | Speed ramping and smooth slow motion | [speed-ramping-slow-motion](editing/speed-ramping-slow-motion.md) | Intermediate | High | done | Verified 2026-12-22: `04_speed_ramping_slow_motion.mp4` (0.35x-1.75x smoothstep curve) |
| 19 | Colour grading, filters, glow and curves | [colour-grading-glow-curves](editing/colour-grading-glow-curves.md) | Intermediate | High | done | Verified 2026-12-22: `05_colour_grading_glow_curves.mp4` (black_gold, RGB delta=12.19) |
| 20 | Export quality and AI enhancement/upscaling | `export-quality-and-ai-enhancement-upscaling` | Beginner | Medium | pending |  |
| 21 | AI object/person replacement and generation | `ai-object-person-replacement-and-generation` | Intermediate | Medium | pending |  |
| 22 | AI auto-editing tool workflow | `ai-auto-editing-tool-workflow` | Beginner | Medium | pending |  |
| 23 | Lyrics and kinetic-typography edits | [lyrics-kinetic-typography](editing/lyrics-kinetic-typography.md) | Intermediate | High | done | Verified 2026-12-23 on Jesko: `07_lyrics_kinetic_typography.mp4` (3 phrases, safe bbox; optional y polish note) |
| 24 | Depth-graph silhouette effect | [depth-graph-silhouette](editing/depth-graph-silhouette.md) | Advanced | Medium | in-progress | Phase 8 |
| 25 | Scrolling-strip, blind and calendar-intro templates | [scrolling-strip-calendar-template](editing/scrolling-strip-calendar-template.md) | Intermediate | High | done | Verified 2026-12-23 on Pagani Utopia: `04_scrolling_strip_calendar_template.mp4` (4 scrolling filmstrip panels) |
| 26 | Procedural transition library | [procedural-transitions](editing/procedural-transitions.md) | Intermediate | High | done | Verified 2026-12-22: `06_procedural_transitions.mp4` (3 transitions: whip_pan, glitch_cut, flash_white) |
| 27 | Strobe and invert-flash editing | [strobe-invert-flash](editing/strobe-invert-flash.md) | Beginner | High | done | Verified 2026-12-23 on Jesko: `08_strobe_invert_flash.mp4` (26 frames, ratio=0.087) + combined |
| 28 | Pixel-stretch effect | [pixel-stretch-effect](editing/pixel-stretch-effect.md) | Intermediate | High | done | Verified 2026-12-23 on Pagani Utopia: `05_pixel_stretch_effect.mp4` (2.0% strip, rgb_delta=44.43) |
| 29 | Light simulation: halation, light leaks and glint | [light-simulation-halation-leaks](editing/light-simulation-halation-leaks.md) | Intermediate | High | done | Verified 2026-12-23 on Pagani Utopia: `06_light_simulation_halation_leaks.mp4` (grain=4.5%, rgb_delta=14.15; 50.3 MB grain bitrate note) + combined |
| 30 | RGB split, chromatic aberration and CRT/mosaic animation | [rgb-split-chromatic-crt](editing/rgb-split-chromatic-crt.md) | Intermediate | High | done | Verified 2026-12-23 on Jesko: `09_rgb_split_chromatic_crt.mp4` (12px beat shift, 0.16 scanlines, delta=23.39) + combined |
| 31 | Focus blur, bokeh and tilt-shift | [focus-blur-bokeh-tilt-shift](editing/focus-blur-bokeh-tilt-shift.md) | Intermediate | High | done | Verified 2026-12-23 on Pagani Utopia: `07_focus_blur_bokeh_tilt_shift.mp4` (54-frame focus pull, feather=88) + combined |
| 32 | AI Object Mask tracking | `ai-object-mask-tracking` | Intermediate | Medium | pending |  |
| 33 | Double-exposure silhouette | [double-exposure-silhouette](editing/double-exposure-silhouette.md) | Intermediate | Medium | in-progress | Phase 8 |
| 34 | Halftone pop-art and batch frame processing | [halftone-pop-art-batch](editing/halftone-pop-art-batch.md) | Intermediate | High | done | Verified 2026-12-23 on Pagani Utopia: `08_halftone_pop_art_batch.mp4` (8px dots, 10fps, rgb_delta=40.8; 30.51 MB halftone entropy note) |
| 35 | Procedural motion graphics (Wiggle, Clone, Spacer) | [procedural-motion-graphics](editing/procedural-motion-graphics.md) | Intermediate | High | done | Verified 2026-12-25 on Revuelto: `01_procedural_motion_graphics.mp4` (4 clones, wiggle seed=42, safe bbox) |
| 36 | Audio design: low-pass muffle and voiceover workflow | [audio-lowpass-muffle-transition](editing/audio-lowpass-muffle-transition.md) | Intermediate | High | done | Verified 2026-12-25 on Revuelto: `02_audio_lowpass_muffle_transition.mp4` (650Hz, 2.20s sweep) + combined |
| 37 | Word-by-word auto captions | [word-by-word-auto-captions](editing/word-by-word-auto-captions.md) | Beginner | High | done | Verified 2026-12-22: `07_word_by_word_auto_captions.mp4` (8 words in safe zone; note: plan_text fallback on instrumental clip) |
| 38 | Premiere workflow system | [premiere-workflow-system](editing/premiere-workflow-system.md) | Beginner | High | done | Verified 2026-12-25 on McLaren P1: `02_premiere_workflow_system.mp4` (2 nests, safe margins + preset JSON) |
| 39 | Split-screen and rounded-border layouts | [split-screen-rounded-borders](editing/split-screen-rounded-borders.md) | Beginner | High | done | Verified 2026-12-23 on Pagani Utopia: `09_split_screen_rounded_borders.mp4` (3 rounded panels, r=34px, gutter=18px) |
| 40 | GTA-style sliver track-matte intro | [gta-sliver-track-matte-intro](editing/gta-sliver-track-matte-intro.md) | Advanced | Medium | in-progress | Phase 8 |
| 41 | Professional colour system (LOG/LUT/scopes) | [professional-colour-log-lut-scopes](editing/professional-colour-log-lut-scopes.md) | Advanced | High | done | Verified 2026-12-25 on Revuelto: `03_professional_colour_log_lut_scopes.mp4` (selective_pop hue=17, rgb_delta=15.71, p05=10.1/p95=191.7) |
| 42 | AI image workflows | `ai-image-workflows` | Intermediate | Medium | pending |  |
| 43 | Two-stage LLM prompt compilation for AI video | `two-stage-llm-prompt-compilation-for-ai-video` | Medium | — | pending |  |
| 44 | AI frame-anchored continuation & first/last-frame bridge transition | `ai-frame-anchored-continuation-first-last-frame` | Medium | Medium | pending |  |
| 45 | Stop-motion by interval deletion (continuous take, cut the hands) | `stop-motion-by-interval-deletion-continuous-take` | Easy | — | pending |  |
| 46 | Freeze-step reveal with hand-drawn outline | `freeze-step-reveal-with-hand-drawn-outline` | Medium | — | pending |  |
| 47 | Marker-based alignment montage (head-X / eye-dot registration) | `marker-based-alignment-montage-head-x-eye-dot-re` | Medium | — | pending |  |
| 48 | iPhone Spatial Scene wiggle capture with sticker-depth layering | `iphone-spatial-scene-wiggle-capture-with-sticker` | Medium | — | pending |  |
| 49 | Lyric-pose photobooth strip (manual CapCut method + auto editor) | `lyric-pose-photobooth-strip-manual-capcut-method` | Easy | — | pending |  |
| 50 | Activity-stamp choreographed overlay (Strava-style data graphic) | `activity-stamp-choreographed-overlay-strava-styl` | Easy | — | pending |  |
| 51 | In-camera exposure-pull sky reveal | `in-camera-exposure-pull-sky-reveal` | Easy | — | pending |  |
| 52 | Lens-switch zoom-out location reveal (4x to wide, in-camera) | `lens-switch-zoom-out-location-reveal-4x-to-wide` | Easy | — | pending |  |
| 53 | Composition system: gap / diagonal / grid / H-cut / V-shape / focus point / centre | `composition-system-gap-diagonal-grid-h-cut-v-sha` | Easy | — | pending |  |
| 54 | Alternating-scene flicker by chunk deletion | `alternating-scene-flicker-by-chunk-deletion` | Medium | — | pending |  |
| 55 | Audio event-curve reactive generation | [audio-event-curve-reactive](editing/audio-event-curve-reactive.md) | Intermediate | High | done | Verified 2026-12-25 on Revuelto: `04_audio_event_curve_reactive.mp4` (25 peaks, max_gain=1.0, rgb_delta=14.48) |
| 56 | Geometry-aware (context-aware) brush painting | `geometry-aware-context-aware-brush-painting` | Beginner | Low | pending |  |
| 57 | AI reframe / aspect-ratio outpainting | `ai-reframe-aspect-ratio-outpainting` | Beginner | Medium | pending |  |
| 58 | Generative time-of-day / reference-frame shot transformation | `generative-time-of-day-reference-frame-shot-tran` | Intermediate | Medium | pending |  |
| 59 | Voice-guided generative sound effects (prompt + record guide) | `voice-guided-generative-sound-effects-prompt-rec` | Beginner | Medium | pending |  |
| 60 | Transcript-based profanity censoring | [transcript-profanity-censor](editing/transcript-profanity-censor.md) | Beginner | High | done | Verified 2026-12-25 on McLaren P1: `03_transcript_profanity_censor.mp4` (2 bleep windows @ 1000Hz, safe bbox) |
| 61 | Automatic project-panel sorting by asset type | [auto-project-panel-sorter](editing/auto-project-panel-sorter.md) | Beginner | High | done | Verified 2026-12-25 on McLaren P1: `04_auto_project_panel_sorter.mp4` (manifest JSON + frosted HUD in safe zone) |
| 62 | Video-to-sound automatic ambience and transition SFX | `video-to-sound-automatic-ambience-and-transition` | Beginner | Medium | pending |  |
| 63 | Music Remix to exact duration with natural ending | `music-remix-to-exact-duration-with-natural-endin` | Beginner | Medium | pending |  |
| 64 | Clipboard image paste straight to timeline | [clipboard-image-paste-timeline](editing/clipboard-image-paste-timeline.md) | Beginner | High | done | Verified 2026-12-25 on Ferrari LaFerrari: `01_clipboard_image_paste_timeline.mp4` (tilted Polaroid card, safe bbox, manifest JSON) |
| 65 | Pose match-cut across changing locations | `pose-match-cut-across-changing-locations` | Intermediate | Medium | pending |  |
| 66 | AI avatar pickup lines and multilingual dub | `ai-avatar-pickup-lines-and-multilingual-dub` | Intermediate | Low | pending |  |
| 67 | Generative-fill selection strategy and preserve prompts | `generative-fill-selection-strategy-and-preserve` | Beginner | Medium | pending |  |
| 68 | Harmonize-then-composite a person into a scene | `harmonize-then-composite-a-person-into-a-scene` | Intermediate | Medium | pending |  |
| 69 | Camera-angle variants of a finished design for A/B testing | `camera-angle-variants-of-a-finished-design-for-a` | Beginner | Medium | pending |  |
| 70 | Alpha effect removal of fake-PNG / solid backgrounds | [alpha-fake-png-knockout](editing/alpha-fake-png-knockout.md) | Beginner | High | done | Verified 2026-12-25 on Chiron: `01_alpha_fake_png_knockout.mp4` (68.57% checkerboard knocked out, feathered) |
| 71 | Search-by-song music matching | `search-by-song-music-matching` | Beginner | Medium | pending |  |
| 72 | Remote cloud filespace and camera-to-cloud team workflow | `remote-cloud-filespace-and-camera-to-cloud-team` | Intermediate | Medium | pending |  |
| 73 | After Effects 3D camera target-layer fly-through | `after-effects-3d-camera-target-layer-fly-through` | Intermediate | Medium | pending |  |
| 74 | Distant PA / airport speaker voice chain | [distant-pa-speaker-voice-chain](editing/distant-pa-speaker-voice-chain.md) | Intermediate | High | done | Verified 2026-12-25 on McLaren P1: `05_distant_pa_speaker_voice_chain.mp4` (380-3200Hz, 3-tap aecho) + combined |
| 75 | Monster / demon voice chain | [monster-demon-voice-chain](editing/monster-demon-voice-chain.md) | Intermediate | High | done | Verified 2026-12-25 on McLaren P1: `06_monster_demon_voice_chain.mp4` (-6.0st, flanger, lim=0.85, rgb_delta=20.13) |
| 76 | Voice-to-voice conversion and TTS voice design | `voice-to-voice-conversion-and-tts-voice-design` | Beginner | Medium | pending |  |
| 77 | Liquid-glass UI/title look | [liquid-glass-ui-title](editing/liquid-glass-ui-title.md) | Intermediate | High | done | Verified 2026-12-25 on Revuelto: `05_liquid_glass_ui_title.mp4` (blur=18.0, refract=10px, safe bbox) + combined |
| 78 | AI thumbnail sketch-to-designer handoff | `ai-thumbnail-sketch-to-designer-handoff` | Beginner | Medium | pending |  |
| 79 | Kishotenketsu four-part story structure | [kishotenketsu-four-part-story](editing/kishotenketsu-four-part-story.md) | Beginner | High | done | Verified 2026-12-25 on Ferrari LaFerrari: `02_kishotenketsu_four_part_story.mp4` (4 acts, twist @5.2s, contrast=32.03; bare-label expand fix after QC) + combined |
| 80 | Kuleshov-effect juxtaposition editing | `kuleshov-effect-juxtaposition-editing` | Intermediate | Medium | pending |  |
| 81 | Emotion-led hook + five-person clarity test | [emotion-led-hook-clarity-test](editing/emotion-led-hook-clarity-test.md) | Beginner | High | done | Verified 2026-12-25 on Ferrari LaFerrari: `03_emotion_led_hook_clarity_test.mp4` (curiosity, 5/5 clarity, divergent hook, safe bbox) |
| 82 | BENS hook formula (Big, Easy, New, Safe) | [bens-hook-formula](editing/bens-hook-formula.md) | Beginner | High | done | Verified 2026-12-25 on Ferrari LaFerrari: `04_bens_hook_formula.mp4` (4/4 pillars, sequential gold sweep, safe bbox) + combined |
| 83 | Scriptwriting system: structure, one-line spacing, readability, rest | [scriptwriting-readability-system](editing/scriptwriting-readability-system.md) | Beginner | High | done | Verified 2026-12-25 on Ferrari LaFerrari: `05_scriptwriting_readability_system.mp4` (4 beats, Flesch=72.6, grade=4.4, safe bbox) |
| 84 | Storyboarding and shot-list previsualisation | [storyboarding-shot-list-previz](editing/storyboarding-shot-list-previz.md) | Beginner | High | done | Verified 2026-12-25 on Ferrari LaFerrari: `06_storyboarding_shot_list_previz.mp4` (6 shots, crisp 2x3 `storyboard_sheet.png`, shot list JSON) |
| 85 | Topic-Concept-Idea diagnostic | [topic-concept-idea-diagnostic](editing/topic-concept-idea-diagnostic.md) | Beginner | High | done | Verified 2026-12-25 on Ferrari LaFerrari: `07_topic_concept_idea_diagnostic.mp4` (T=5, C=3, I=4, weak=concept, frosted HUD) |
| 86 | Idea-generation research system | `idea-generation-research-system` | Beginner | Medium | pending |  |
| 87 | Logline: Problem-Intention-Obstacle-Solution | [logline-problem-intention-obstacle-solution](editing/logline-problem-intention-obstacle-solution.md) | Intermediate | High | done | Verified 2026-12-25 on Ferrari LaFerrari: `08_logline_pios_roadmap.mp4` (4 quarter pills, compiled logline JSON, safe bbox) |
| 88 | Dual-story braid (personal + process) | `dual-story-braid-personal-process` | Intermediate | Medium | pending |  |
| 89 | Music restructuring: duplicate section + riser to hit the hook | [music-restructure-riser-hook](editing/music-restructure-riser-hook.md) | Intermediate | High | done | Verified 2026-12-25 on Revuelto: `06_music_restructure_riser_hook.mp4` (hook=2.50s, riser=1.40s, dup=1.00s) |
| 90 | Automatic silence/pause removal (DaVinci, CapCut, Premiere) | [auto-silence-pause-removal](editing/auto-silence-pause-removal.md) | Beginner | High | done | Verified 2026-12-25 on McLaren P1: `07_auto_silence_pause_removal.mp4` (3 kept, 0.57s removed, 100ms handles) |
| 91 | Background-noise removal and voice isolation (Premiere, DaVinci, CapCut) | `background-noise-removal-and-voice-isolation-pre` | Beginner | Medium | pending |  |
| 92 | Phrase-search movie/TV clip sourcing (PlayPhrase.me) | `phrase-search-movie-tv-clip-sourcing-playphrase` | Beginner | Medium | pending |  |
| 93 | Trending-audio and SFX resource workflow | `trending-audio-and-sfx-resource-workflow` | Beginner | Medium | pending |  |
| 94 | Phone as monitor, QC screen, and teleprompter | `phone-as-monitor-qc-screen-and-teleprompter` | Beginner | Low | pending |  |
| 95 | Reference mashup: steal one element from many, add twist | `reference-mashup-steal-one-element-from-many-add` | Intermediate | Medium | pending |  |
| 96 | Top-down lighting build for small studio | `top-down-lighting-build-for-small-studio` | Intermediate | Low | pending |  |
| 97 | Infinite-echo motion trail | [infinite-echo-motion-trail](editing/infinite-echo-motion-trail.md) | Easy | High | done | Verified 2026-12-25 on Revuelto: `07_infinite_echo_motion_trail.mp4` (5 echoes, spacing=3, rgb_delta=22.67) |
| 98 | Localized detail isolation & enhancement (logo / wheel) | [localized-detail-isolation-enhance](editing/localized-detail-isolation-enhance.md) | Medium | High | done | Verified 2026-12-25 on Revuelto: `08_localized_detail_isolation_enhance.mp4` (center=[736,1452], 220 sweep frames, rgb_delta=22.58; ROI prior fixed after QC) |
| 99 | Puzzle / shatter / broken-glass transition | [puzzle-shatter-glass-transition](editing/puzzle-shatter-glass-transition.md) | Easy | Medium | in-progress | Phase 8 |
| 100 | Boomerang seamless loop | [boomerang-seamless-loop](editing/boomerang-seamless-loop.md) | Easy | High | done | Verified 2026-12-25 on Chiron: `02_boomerang_seamless_loop.mp4` (5 cycles, 2 reversed, seam=5.34) |
| 101 | Scan / outline tracing (body lining, flood scan, holoscan) | [scan-outline-tracing-holoscan](editing/scan-outline-tracing-holoscan.md) | Easy | High | done | Verified 2026-12-25 on Revuelto: `09_scan_outline_tracing_holoscan.mp4` (2 sweeps, edge=13.79%, rgb_delta=10.81) + combined |
| 102 | Particle / environment VFX overlays | [particle-environment-vfx](editing/particle-environment-vfx.md) | Easy | High | done | Verified 2026-12-25 on Revuelto: `10_particle_environment_vfx.mp4` (85 fire embers, rgb_delta=10.67) + combined |
| 103 | Masked-region animation: wheel spin & colour-wheel hue cycle | [masked-region-wheel-spin-hue](editing/masked-region-wheel-spin-hue.md) | Medium | High | done | Verified 2026-12-25 on Chiron: `03_masked_region_wheel_spin_hue.mp4` (r=47px, 360 deg/s, rgb_delta=47.4; per-cut dark-tire Hough fix after QC) |
| 104 | Invisible / liquid-refraction subject | [invisible-liquid-refraction-subject](editing/invisible-liquid-refraction-subject.md) | Easy | Medium | in-progress | Phase 8 |
| 105 | Bake-and-reimport effected layer + mask/chroma composite | [bake-reimport-mask-composite](editing/bake-reimport-mask-composite.md) | Medium | High | done | Verified 2026-12-25 on Chiron: `04_bake_reimport_mask_composite.mp4` (negative_cyber, 2 sweeps, rgb_delta=21.12) + combined |
| 106 | SFX spotting & sync for transitions/VFX | [sfx-spotting-sync-transitions](editing/sfx-spotting-sync-transitions.md) | Easy | High | done | Verified 2026-12-25 on Chiron: `05_sfx_spotting_sync_transitions.mp4` (7 events, 3 SFX types, duck=-4.5dB) + combined |
| 107 | Annular rolling text orbit around a foreground object | [annular-rolling-text-orbit](editing/annular-rolling-text-orbit.md) | Beginner–Intermediate | High | done | Verified 2026-12-25 on Chiron: `06_annular_rolling_text_orbit.mp4` (18 glyphs, occluded, safe bbox; L->R orbit fix after QC) + combined |
| 108 | Player 3 pseudo-3D tilt for flat overlays | [player3-pseudo-3d-tilt-overlay](editing/player3-pseudo-3d-tilt-overlay.md) | Beginner | Medium | in-progress | Phase 8 |
| 109 | Template pre-conditioning: pre-crop and pre-trim before applying a trending template | [template-pre-conditioning-crop-trim](editing/template-pre-conditioning-crop-trim.md) | Beginner | High | done | Verified 2026-12-25 on McLaren P1: `08_template_pre_conditioning_crop_trim.mp4` (3:4 840x1120 centered card) + combined |
| 110 | Metadata unlock for Instagram 360-degree Story spin | `metadata-unlock-for-instagram-360-degree-story-s` | Beginner | Low | pending |  |
| 111 | Hand-drawn Order-In stroke as a video matte | [hand-drawn-order-in-stroke-matte](editing/hand-drawn-order-in-stroke-matte.md) | Intermediate | High | done | Verified 2026-12-25 on Chiron: `07_hand_drawn_order_in_stroke_matte.mp4` (4 strokes, 72 reveal f, 84px; stroke anchor shift after QC) |
| 112 | Circular-mask tunnel zoom through a wheel/object aperture loop | [circular-mask-tunnel-zoom-loop](editing/circular-mask-tunnel-zoom-loop.md) | Intermediate | High | done | Verified 2026-12-25 on Chiron: `08_circular_mask_tunnel_zoom_loop.mp4` (3 transitions, cubic_out, seam=4.25) + combined |
| 113 | Replace-media slot cloning for photo montages | [replace-media-slot-cloning-montage](editing/replace-media-slot-cloning-montage.md) | Beginner–Intermediate | High | done | Verified 2026-12-25 on McLaren P1: `09_replace_media_slot_cloning_montage.mp4` (6 slots, 0.50 overlap, identical curve) + combined |
| 114 | Forced-perspective illusion staging and breakdown | `forced-perspective-illusion-staging-and-breakdow` | Intermediate | Medium | pending |  |
| 115 | Camera/body tracking anchored overlay | `camera-body-tracking-anchored-overlay` | Intermediate | Medium | pending |  |
| 116 | Pinch-zoom gesture text reveal | [pinch-zoom-gesture-text-reveal](editing/pinch-zoom-gesture-text-reveal.md) | Beginner–Intermediate | High | done | Verified 2026-12-25 on Chiron: `09_pinch_zoom_gesture_text_reveal.mp4` (0.28->1.02, 39f, safe bbox) |
| 117 | AI motion / performance transfer | `ai-motion-performance-transfer` | Intermediate | Medium | pending |  |
| 118 | Action-sequence freeze composite | `action-sequence-freeze-composite` | Intermediate | Medium | pending |  |
| 119 | Gesture-matched transition system | [gesture-matched-transition-system](editing/gesture-matched-transition-system.md) | Intermediate | High | done | Verified 2026-12-25 on Chiron: `10_gesture_matched_transition_system.mp4` (2 transitions, rgb_delta=21.58) |
| 120 | Template-code distribution workflow | [template-code-distribution-workflow](editing/template-code-distribution-workflow.md) | Beginner | High | done | Verified 2026-12-25 on Ferrari LaFerrari: `09_template_code_distribution_workflow.mp4` (`APX-LAFERRARI-9X16`, 4 slots, V12 CTA; token len fix after QC) + combined |
| 121 | Impact shake and trend-rhythm editing | [impact-shake-trend-rhythm](editing/impact-shake-trend-rhythm.md) | Beginner | High | done | Verified 2026-12-23 on Pagani Utopia: `10_impact_shake_trend_rhythm.mp4` (14 beat shake hits, pre_scale=1.07) + combined |
| 122 | Motion Sketch recorded-path animation | `motion-sketch-recorded-path-animation` | Intermediate | Medium | pending |  |
| 123 | DaVinci Resolve node-tree colour pipeline | `davinci-resolve-node-tree-colour-pipeline` | Intermediate–Advanced | Medium | pending |  |
| 124 | Hand-tracked projectile / web VFX composite | `hand-tracked-projectile-web-vfx-composite` | Advanced | Medium | pending |  |
| 125 | Seamless loop engineering | [seamless-loop-engineering](editing/seamless-loop-engineering.md) | Intermediate | High | done | Verified 2026-12-23 on Jesko: `10_seamless_loop_engineering.mp4` (seam=2.49) + combined (seam=0.60) |
| 126 | Final polish and QC pass | [final-polish-qc-pass](editing/final-polish-qc-pass.md) | Beginner | High | done | Verified 2026-12-22: `08_final_polish_qc_pass.mp4` (-13.47 LUFS, cover extracted, 1080x1920) |
| 127 | Viral tutorial packaging system | [viral-tutorial-packaging-system](editing/viral-tutorial-packaging-system.md) | Beginner–Intermediate | High | done | Verified 2026-12-25 on McLaren P1: `10_viral_tutorial_packaging_system.mp4` (hook+settings+CTA bundle, safe bbox) + combined |
