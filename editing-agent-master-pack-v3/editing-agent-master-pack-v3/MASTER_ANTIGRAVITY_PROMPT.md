# Master implementation prompt for Antigravity — 127 editing skill groups

Read `SKILL_INDEX.md` first, then the report sources in this order:
1. `kaushal/report-source.md` — 25 CapCut foundation skills
2. `justin/report-source.md` — 17 Premiere Pro / After Effects skill groups
3. `expanded/report-source.md` — 71 new skill groups in detail (Skills 43–113), plus profile overviews, upgrades list, roadmap and appendices
4. `viral50/report-source.md` — Top 50 Viral Editing Tutorial Reels supplement: 14 new skills (114–127), viral patterns chapter, viral upgrades table, Top 50 table with metrics; `viral50/top50_index.json` is the structured index
Per-profile extractions and reels indexes are in `stevenwommack/`, `premiere_gal/`, `adamwienckowski/`, `sanjay_editx7/`, `rajxeditx_04/`.

## Your task
Implement these skills in my existing AI agent project (code on GitHub, triggered via Cloudinary, Gemini API for agent intelligence). Build working code, not summaries. Work in small reviewable commits and show me a plan before large refactors. Ask before changing the Cloudinary trigger flow or deployment. Keep API keys in environment variables. Do not copy creators' videos, captions, prompts or branding — implement techniques in original code.

## 1. Skill library (127 entries, no duplicates)
Create `skills/editing/<slug>.md` (or JSON/YAML) — one entry per skill group in SKILL_INDEX.md. Each entry: name, slug, triggers (intents that select it), inputs (assets/parameters), steps, settings, validation checklist (from common-mistakes sections), difficulty, implementability (High/Medium/Low), source profile + source Reel links.
Dedupe rules: overlaps/upgrades in the expanded report must be merged into the existing skill entry as improved settings/methods — never create a second entry for the same technique. The AI frame-anchored continuation + first/last-frame bridge is ONE skill with two methods. Story/hook/scripting skills (Kishotenketsu, Kuleshov, BENS, clarity test, scriptwriting, storyboarding, Topic-Concept-Idea, idea generation, logline, dual-story braid, reference mashup) go in `skills/story/` as pre-production QA gates, not timeline effects.

## 2. Build order (implementability first)
- Phase 1: Kaushal core primitives — trim/split/overlay/mask/keyframe/blend, beat-sync, text animation, captions (FFmpeg/MoviePy).
- Phase 2: High-rated code effects — Justin transitions/strobe/pixel-stretch/RGB-split; Sanjay echo trail, boomerang, scan/outline tracing, particle overlays, masked-region animation, SFX sync; Raj annular text orbit, hand-drawn stroke matte, replace-media slot cloning, template pre-conditioning; Steven stop-motion interval deletion, marker alignment, flicker chunk deletion, photobooth strip, activity-stamp overlay.
- Phase 3: Audio intelligence — silence removal, noise isolation, profanity censoring, PA/monster/low-pass voice chains, music restructuring + Music Remix, word-by-word captions (Whisper + librosa + FFmpeg).
- Phase 4: Story/hook QA gates (Adam) as LLM rubrics/templates run before rendering.
- Phase 5: AI-assisted generation — two-stage prompt compilation, frame-anchored bridges, AI reframe/outpainting, generative time-of-day, avatar/dub, harmonize-then-composite. Automate prep/splice/QC; generation via external model APIs behind a provider interface.
- Phase 6: Segmentation-dependent compositing — Object Mask, clone/dual, face-blur, cutout systems, double exposure. One segmentation model unlocks many Medium skills.
- Phase 7: Workflow/delivery — project sorting, export/AI enhancement, cloud filespace, thumbnail A/B variants. Low/fragile platform tricks (e.g. Instagram 360 metadata unlock) last or skipped with reason — never fake success; mark `not_implemented` with reason where a capability is missing.

## 3. Planner
Gemini planner retrieves relevant skill entries (retrieval, not all 127 in every prompt), outputs a structured JSON edit plan (timeline, clips, trims, overlays, masks, keyframes, text, transitions, effects, audio, export settings), and validates the plan against each selected skill's checklist before execution.

## 4. Executor + validation loop
Execute plans with project tools (FFmpeg/MoviePy/OpenCV/Pillow; external AI APIs where rated Medium). After rendering, validate duration/resolution/aspect/audio/black frames/text visibility and the skill checklist; on failure, one Gemini repair attempt, then report honestly.

## 5. Tests and docs
Tests/examples for at least: beat-sync, masking reveal, word-by-word captions, silence removal, echo trail, boomerang, profanity censoring, annular text orbit. README: skill storage, retrieval, adding a skill, implemented vs pending list (update as phases land).

## 6. Viral50 phase (Skills 114–127 + viral patterns)
After Phases 1–7, implement the viral supplement in this order:
- First the packaging/QC layer that applies to every output: Skill 127 viral tutorial packaging (result-first hook frame, single promise, comment-keyword gated asset, save-worthy caption with steps/settings), Skill 126 final polish/QC pass (loudness, safe zones, spelling, cover frame, muted-viewing test), Skill 125 seamless loop engineering with automated seam QC.
- Then High-rated gesture/rhythm skills: 119 gesture-matched transitions (hand-landmark/optical-flow peak detection), 121 impact shake (beat-driven FFmpeg expressions), 116 pinch-zoom gesture text (landmark-driven scale), 120 template-code workflow (generate template specs, slot assets, instruction captions; platform publishing may need human account actions).
- Then Medium model-dependent skills behind provider interfaces: 115 tracking anchored overlay, 118 freeze composite, 124 projectile VFX (segmentation/pose models), 117 AI motion transfer (external video model + QC + finishing), 114 forced-perspective compositing/planning, 122 recorded-path synthesis, 123 DaVinci node-tree recipe generation with FFmpeg approximation.
- Apply the viral upgrades table in `viral50/report-source.md` to existing skill entries (better hooks/settings/CTAs) — merge, never duplicate. Every tutorial the agent publishes must pass the Skill 127 packaging checklist and Skill 126 QC before delivery.
