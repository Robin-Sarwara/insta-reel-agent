"""Lightweight local Vector Skill & Recipe Index for Smart Vision Auto-Routing.

Uses `gemini-embedding-001` (batched, cached in `data/smart_vision_vectors.npz` + JSON meta)
for true semantic retrieval over all 87 verified editing skills and proven Edit Recipes,
with a fast deterministic hashed word+trigram fallback when offline/mock.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, Sequence

import numpy as np
from google import genai

from insta_agent.config import Settings
from insta_agent.editing_skills.registry import SkillRegistry, SkillSpec

logger = logging.getLogger(__name__)

EMBED_MODEL = "gemini-embedding-001"
OFFLINE_DIM = 384

SlotName = Literal["hero_vfx", "polish_grade", "speech_captions", "qc", "specialized"]


@dataclass(frozen=True)
class SlotRule:
    slot: SlotName
    requires_clean_cutout: bool = False
    energy_tags: tuple[str, ...] = ("hype_aggressive", "cinematic_dramatic", "luxury_smooth")
    subject_tags: tuple[str, ...] = ("car", "bike", "travel", "general")
    summary: str = ""


# Curated conflict-free slot map: ONLY safe, proven finishing/hero skills enter auto-routing.
# Everything omitted defaults to `slot="specialized"` (never randomly stacked onto reels).
SKILL_SLOT_CATALOG: dict[str, SlotRule] = {
    # --- Slot: hero_vfx (pick AT MOST 1!) ---
    "freeze-step-outline-reveal": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=True,
        energy_tags=("hype_aggressive", "cinematic_dramatic"),
        subject_tags=("car", "bike", "general"),
        summary="Freeze-frame neural cutout with glowing step-in outline reveal on bass drop.",
    ),
    "action-sequence-freeze-composite": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=True,
        energy_tags=("hype_aggressive",),
        subject_tags=("bike", "car", "general"),
        summary="Action sequence freeze clone composite with clean subject cutout silhouette.",
    ),
    "puzzle-shatter-glass-transition": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=True,
        energy_tags=("hype_aggressive", "cinematic_dramatic"),
        subject_tags=("car", "bike"),
        summary="Full-resolution Voronoi glass shatter transition with rotating shards and shadows.",
    ),
    "scan-outline-tracing-holoscan": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=True,
        energy_tags=("hype_aggressive", "cinematic_dramatic"),
        subject_tags=("car", "bike"),
        summary="Futuristic neon holo-scan outline trace sweeping across vehicle silhouette.",
    ),
    "camera-tracking-anchored-callout": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=False,
        energy_tags=("cinematic_dramatic", "luxury_smooth", "hype_aggressive"),
        subject_tags=("car", "bike", "travel"),
        summary="Floating spec/detail callout card anchored smoothly near the vehicle.",
    ),
    "camera-3d-target-flythrough": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=False,
        energy_tags=("cinematic_dramatic", "luxury_smooth"),
        subject_tags=("car", "bike", "travel"),
        summary="3D virtual camera push/orbit target flythrough adding cinematic depth.",
    ),
    "impact-shake-trend-rhythm": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=False,
        energy_tags=("hype_aggressive",),
        subject_tags=("bike", "car"),
        summary="Micro-impact beat shake synced sharply to heavy bass punches and kicks.",
    ),
    "light-simulation-halation-leaks": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=False,
        energy_tags=("luxury_smooth", "story_emotional", "cinematic_dramatic"),
        subject_tags=("car", "bike", "travel", "general"),
        summary="Warm anamorphic halation glow and subtle film light-leak atmosphere.",
    ),
    "liquid-glass-ui-title": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=False,
        energy_tags=("luxury_smooth", "cinematic_dramatic"),
        subject_tags=("car", "bike", "travel", "general"),
        summary="Clean frosted liquid-glass UI title pill with soft specular shimmer.",
    ),
    "audio-event-curve-reactive": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=False,
        energy_tags=("hype_aggressive", "cinematic_dramatic"),
        subject_tags=("car", "bike"),
        summary="Audio-reactive pulse curves syncing subtle brightness/zoom to bass energy.",
    ),
    "rgb-split-chromatic-crt": SlotRule(
        slot="hero_vfx",
        requires_clean_cutout=False,
        energy_tags=("hype_aggressive",),
        subject_tags=("car", "bike"),
        summary="Crisp chromatic RGB split glitch accents on aggressive bass hits.",
    ),
    # --- Slot: polish_grade (pick AT MOST 1!) ---
    "colour-grading-glow-curves": SlotRule(
        slot="polish_grade",
        requires_clean_cutout=False,
        energy_tags=("hype_aggressive", "cinematic_dramatic", "luxury_smooth", "story_emotional"),
        subject_tags=("car", "bike", "travel", "general"),
        summary="Film S-curve contrast grading with controlled highlight glow and mood LUT.",
    ),
    "davinci-node-tree-colour-pipeline": SlotRule(
        slot="polish_grade",
        requires_clean_cutout=False,
        energy_tags=("cinematic_dramatic", "luxury_smooth"),
        subject_tags=("car", "bike", "travel"),
        summary="Balanced multi-node DaVinci-style contrast, shadow teal, and crisp skin/paint rolloff.",
    ),
    "export-quality-sharpen-mastering": SlotRule(
        slot="polish_grade",
        requires_clean_cutout=False,
        energy_tags=("hype_aggressive", "luxury_smooth", "cinematic_dramatic"),
        subject_tags=("car", "bike", "travel", "general"),
        summary="Unsharp clarity mastering & bitrate-clean polish for crisp Instagram playback.",
    ),
    "music-remix-natural-ending": SlotRule(
        slot="polish_grade",
        requires_clean_cutout=False,
        energy_tags=("luxury_smooth", "story_emotional", "cinematic_dramatic"),
        subject_tags=("car", "bike", "travel", "general"),
        summary="Smooth musical tail decay and visual fade-out for replay-friendly endings.",
    ),
    "motion-blur-polish": SlotRule(
        slot="polish_grade",
        requires_clean_cutout=False,
        energy_tags=("hype_aggressive", "cinematic_dramatic"),
        subject_tags=("bike", "car"),
        summary="Subtle directional motion blur smoothing fast cuts and speed ramps.",
    ),
    # --- Slot: speech_captions (ONLY when has_speech=True!) ---
    "word-by-word-auto-captions": SlotRule(
        slot="speech_captions",
        requires_clean_cutout=False,
        energy_tags=("story_emotional", "cinematic_dramatic", "luxury_smooth"),
        subject_tags=("talking_head", "travel", "general"),
        summary="Dynamic word-by-word highlighted subtitles inside Instagram safe zones.",
    ),
    "auto-silence-pause-removal": SlotRule(
        slot="speech_captions",
        requires_clean_cutout=False,
        energy_tags=("story_emotional", "hype_aggressive"),
        subject_tags=("talking_head", "general"),
        summary="Tightens dead air and filler pauses between spoken phrases cleanly.",
    ),
    # --- Slot: qc (ALWAYS locked last!) ---
    "final-polish-qc-pass": SlotRule(
        slot="qc",
        requires_clean_cutout=False,
        energy_tags=("hype_aggressive", "luxury_smooth", "cinematic_dramatic", "story_emotional"),
        subject_tags=("car", "bike", "talking_head", "travel", "general"),
        summary="Mandatory final QC pass: -14 LUFS loudness, 1080x1920, no black frames, safe zones.",
    ),
}


@dataclass(frozen=True)
class EditRecipe:
    recipe_id: str
    title: str
    description: str
    media_mode: Literal["photos", "videos", "any"]
    subject_types: tuple[str, ...]
    energy_level: str
    base_engine: Literal["viral_vfx", "video_crazy_edit"]
    base_style: str
    grade_mode: str
    flutter_intensity: str
    preferred_hero_skills: tuple[str, ...]
    preferred_polish_skills: tuple[str, ...]
    performance_score: float = 1.0


DEFAULT_EDIT_RECIPES: tuple[EditRecipe, ...] = (
    EditRecipe(
        recipe_id="dark_supercar_phonk_drop",
        title="Dark Supercar Phonk Drop",
        description="Dark moody neon studio supercar hypercar photo edit with heavy bass drop, aggressive phonk strobe, cutout glow, and crisp black-gold contrast.",
        media_mode="photos",
        subject_types=("car",),
        energy_level="hype_aggressive",
        base_engine="viral_vfx",
        base_style="viral_mashup",
        grade_mode="black_gold",
        flutter_intensity="high",
        preferred_hero_skills=("freeze-step-outline-reveal", "impact-shake-trend-rhythm", "rgb-split-chromatic-crt"),
        preferred_polish_skills=("colour-grading-glow-curves", "export-quality-sharpen-mastering"),
        performance_score=1.3,
    ),
    EditRecipe(
        recipe_id="car_detail_part_flash_glow",
        title="Car Part Flash Glow Reveal",
        description="Close-up supercar headlight taillight wheel exhaust macro photos with bright white part flash glow reveal, punchy beat cuts, and sharp clarity.",
        media_mode="photos",
        subject_types=("car", "bike"),
        energy_level="hype_aggressive",
        base_engine="viral_vfx",
        base_style="part_flash_glow",
        grade_mode="dark_cinema",
        flutter_intensity="medium",
        preferred_hero_skills=("scan-outline-tracing-holoscan", "camera-tracking-anchored-callout"),
        preferred_polish_skills=("export-quality-sharpen-mastering", "colour-grading-glow-curves"),
        performance_score=1.25,
    ),
    EditRecipe(
        recipe_id="luxury_golden_hour_slowmo",
        title="Luxury Golden Hour Smooth Slowmo",
        description="Calm golden hour sunset luxury car grand tourer scenic aesthetic edit with buttery smooth slow motion zooms, warm halation glow, and natural music tail.",
        media_mode="photos",
        subject_types=("car", "travel", "general"),
        energy_level="luxury_smooth",
        base_engine="viral_vfx",
        base_style="soft_cinema_slowmo",
        grade_mode="warm_gold",
        flutter_intensity="low",
        preferred_hero_skills=("light-simulation-halation-leaks", "liquid-glass-ui-title", "camera-3d-target-flythrough"),
        preferred_polish_skills=("music-remix-natural-ending", "davinci-node-tree-colour-pipeline"),
        performance_score=1.2,
    ),
    EditRecipe(
        recipe_id="portal_depth_silhouette_reveal",
        title="3D Portal Depth Silhouette Reveal",
        description="Dramatic centered supercar or superbike silhouette shot with bold 3D portal slide reveal, depth parallax, and cool neon cyber contrast.",
        media_mode="photos",
        subject_types=("car", "bike", "general"),
        energy_level="cinematic_dramatic",
        base_engine="viral_vfx",
        base_style="portal_slide_reveal",
        grade_mode="teal_orange",
        flutter_intensity="medium",
        preferred_hero_skills=("camera-3d-target-flythrough", "puzzle-shatter-glass-transition"),
        preferred_polish_skills=("davinci-node-tree-colour-pipeline", "export-quality-sharpen-mastering"),
        performance_score=1.2,
    ),
    EditRecipe(
        recipe_id="split_velocity_hype_car",
        title="Split Panel Velocity Hype",
        description="High-energy multi-angle daylight supercar or sportbike photo set with split-panel velocity slides, aggressive beat sync, and punchy contrast.",
        media_mode="photos",
        subject_types=("car", "bike"),
        energy_level="hype_aggressive",
        base_engine="viral_vfx",
        base_style="split_panel_velocity",
        grade_mode="cool_ice",
        flutter_intensity="high",
        preferred_hero_skills=("audio-event-curve-reactive", "impact-shake-trend-rhythm"),
        preferred_polish_skills=("motion-blur-polish", "colour-grading-glow-curves"),
        performance_score=1.15,
    ),
    EditRecipe(
        recipe_id="lyrical_aesthetic_car",
        title="Lyrical Aesthetic Ride",
        description="Emotional night drive sunset soulful Hindi or English lyrical car/bike edit blending smooth transitions with warm atmospheric halation.",
        media_mode="photos",
        subject_types=("car", "bike", "travel"),
        energy_level="story_emotional",
        base_engine="viral_vfx",
        base_style="lyrical_car_edit",
        grade_mode="warm_gold",
        flutter_intensity="low",
        preferred_hero_skills=("light-simulation-halation-leaks", "liquid-glass-ui-title"),
        preferred_polish_skills=("music-remix-natural-ending", "colour-grading-glow-curves"),
        performance_score=1.15,
    ),
    EditRecipe(
        recipe_id="aggressive_superbike_real_cuts",
        title="Aggressive Superbike Real Video Cuts",
        description="Raw moving superbike motorcycle or car riding video clips interleaved on bass drops with speed ramps, impact shake, dead-intro trimming, and crisp export polish.",
        media_mode="videos",
        subject_types=("bike", "car"),
        energy_level="hype_aggressive",
        base_engine="video_crazy_edit",
        base_style="viral_mashup",
        grade_mode="dark_cinema",
        flutter_intensity="high",
        preferred_hero_skills=("impact-shake-trend-rhythm", "audio-event-curve-reactive", "camera-tracking-anchored-callout"),
        preferred_polish_skills=("export-quality-sharpen-mastering", "colour-grading-glow-curves"),
        performance_score=1.35,
    ),
    EditRecipe(
        recipe_id="cinematic_rolling_video_edit",
        title="Cinematic Rolling Video Montage",
        description="Smooth moving car or travel roller video clips with cinematic beat-matched cuts, subtle halation glow, and DaVinci-style color balance.",
        media_mode="videos",
        subject_types=("car", "bike", "travel", "general"),
        energy_level="cinematic_dramatic",
        base_engine="video_crazy_edit",
        base_style="part_flash_glow",
        grade_mode="teal_orange",
        flutter_intensity="medium",
        preferred_hero_skills=("light-simulation-halation-leaks", "camera-tracking-anchored-callout"),
        preferred_polish_skills=("davinci-node-tree-colour-pipeline", "export-quality-sharpen-mastering"),
        performance_score=1.2,
    ),
)


def _offline_embed(texts: Sequence[str], dim: int = OFFLINE_DIM) -> np.ndarray:
    """Fast deterministic L2-normalized hashed word + char-trigram embedding (zero API calls)."""
    mat = np.zeros((len(texts), dim), dtype=np.float32)
    for row_i, raw in enumerate(texts):
        clean = re.sub(r"[^a-z0-9\s]", " ", (raw or "").lower())
        tokens = [t for t in clean.split() if len(t) >= 2]
        features: list[tuple[str, float]] = [(f"w:{t}", 2.0) for t in tokens]
        compact = "".join(tokens)
        for j in range(max(0, len(compact) - 2)):
            features.append((f"c:{compact[j:j+3]}", 0.5))
        for feat, weight in features:
            h = int.from_bytes(hashlib.blake2b(feat.encode("utf-8"), digest_size=4).digest(), "little")
            idx = h % dim
            sign = 1.0 if ((h >> 31) & 1) == 0 else -1.0
            mat[row_i, idx] += sign * weight
        norm = float(np.linalg.norm(mat[row_i]))
        if norm > 1e-8:
            mat[row_i] /= norm
    return mat


def _gemini_embed_batched(client: genai.Client, texts: Sequence[str], batch_size: int = 40) -> np.ndarray:
    vecs: list[list[float]] = []
    for i in range(0, len(texts), batch_size):
        chunk = list(texts[i : i + batch_size])
        res = client.models.embed_content(model=EMBED_MODEL, contents=chunk)
        for emb in res.embeddings:
            vecs.append([float(x) for x in emb.values])
    mat = np.asarray(vecs, dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms < 1e-8] = 1.0
    return mat / norms


def get_skill_slot_rule(slug: str) -> SlotRule:
    return SKILL_SLOT_CATALOG.get(
        slug,
        SlotRule(slot="specialized", requires_clean_cutout=False, summary="Specialized non-auto skill."),
    )


def edit_recipes_from_db_rows(rows: Sequence[dict]) -> list[EditRecipe]:
    """Convert SQLite `learned_edit_recipes` rows into `EditRecipe` objects for Vector RAG."""
    out: list[EditRecipe] = []
    for item in rows:
        if not isinstance(item, dict) or not item.get("recipe_id"):
            continue
        out.append(
            EditRecipe(
                recipe_id=str(item["recipe_id"]),
                title=str(item.get("title") or item["recipe_id"]),
                description=str(item.get("description") or ""),
                media_mode=item.get("media_mode") or "photos",  # type: ignore[arg-type]
                subject_types=tuple(item.get("subject_types") or ("car",)),
                energy_level=str(item.get("energy_level") or "hype_aggressive"),
                base_engine=item.get("base_engine") or "viral_vfx",  # type: ignore[arg-type]
                base_style=str(item.get("base_style") or "viral_mashup"),
                grade_mode=str(item.get("grade_mode") or "dark_cinema"),
                flutter_intensity=str(item.get("flutter_intensity") or "medium"),
                preferred_hero_skills=tuple(item.get("preferred_hero_skills") or ()),
                preferred_polish_skills=tuple(item.get("preferred_polish_skills") or ()),
                performance_score=float(item.get("performance_score") or 1.0),
            )
        )
    return out


class LocalVectorIndex:
    """NumPy cosine-similarity index over all 87 skills and proven Edit Recipes."""

    def __init__(
        self,
        settings: Settings,
        *,
        registry: SkillRegistry | None = None,
        mock: bool = False,
        cache_dir: Path | None = None,
        extra_recipes: Sequence[EditRecipe] = (),
    ) -> None:
        self.settings = settings
        self.registry = registry or SkillRegistry()
        self.mock = mock or not settings.has_gemini
        self.cache_dir = Path(cache_dir or settings.data_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.npz_path = self.cache_dir / "smart_vision_vectors.npz"
        self.meta_path = self.cache_dir / "smart_vision_meta.json"
        self.custom_recipes_path = self.cache_dir / "smart_vision_custom_recipes.json"
        self._extra_recipes = list(extra_recipes)

        self.backend: str = "offline_hash" if self.mock else EMBED_MODEL
        self.skills: list[SkillSpec] = self.registry.all_skills()
        self.recipes: list[EditRecipe] = self._load_all_recipes()
        self._skill_vecs: np.ndarray = np.zeros((0, 1), dtype=np.float32)
        self._recipe_vecs: np.ndarray = np.zeros((0, 1), dtype=np.float32)
        self._client: genai.Client | None = None
        self._ensure_index()

    def _load_all_recipes(self) -> list[EditRecipe]:
        by_id: dict[str, EditRecipe] = {r.recipe_id: r for r in DEFAULT_EDIT_RECIPES}
        if self.custom_recipes_path.exists():
            try:
                raw_items = json.loads(self.custom_recipes_path.read_text(encoding="utf-8"))
                for rec in edit_recipes_from_db_rows(raw_items):
                    by_id[rec.recipe_id] = rec
            except Exception as exc:
                logger.warning("Could not load custom recipes (%s); using defaults.", exc)
        for rec in self._extra_recipes:
            by_id[rec.recipe_id] = rec
        return list(by_id.values())

    def _skill_doc_text(self, s: SkillSpec) -> str:
        rule = get_skill_slot_rule(s.slug)
        trigs = " ".join(s.triggers[:10])
        return f"{s.name} ({s.slug}) | slot={rule.slot} | {rule.summary} | triggers: {trigs}".strip()

    def _recipe_doc_text(self, r: EditRecipe) -> str:
        return (
            f"{r.title} | media={r.media_mode} | subjects={' '.join(r.subject_types)} | "
            f"energy={r.energy_level} | style={r.base_style} | grade={r.grade_mode} | {r.description}"
        )

    def _corpus_fingerprint(self) -> str:
        payload = {
            "backend": self.backend,
            "skills": [self._skill_doc_text(s) for s in self.skills],
            "recipes": [self._recipe_doc_text(r) for r in self.recipes],
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:24]

    def _embed(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, OFFLINE_DIM), dtype=np.float32)
        if not self.mock:
            try:
                if self._client is None:
                    self._client = genai.Client(api_key=self.settings.gemini_api_key)
                return _gemini_embed_batched(self._client, texts)
            except Exception as exc:
                logger.warning("Gemini embedding failed (%s); falling back to offline hash vectors.", exc)
                self.backend = "offline_hash"
        return _offline_embed(texts)

    def _ensure_index(self) -> None:
        fp = self._corpus_fingerprint()
        if self.npz_path.exists() and self.meta_path.exists():
            try:
                meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
                if meta.get("fingerprint") == fp and meta.get("backend") == self.backend:
                    data = np.load(self.npz_path)
                    self._skill_vecs = data["skill_vecs"]
                    self._recipe_vecs = data["recipe_vecs"]
                    if len(self._skill_vecs) == len(self.skills) and len(self._recipe_vecs) == len(self.recipes):
                        return
            except Exception as exc:
                logger.debug("Rebuilding vector cache (%s).", exc)

        skill_texts = [self._skill_doc_text(s) for s in self.skills]
        recipe_texts = [self._recipe_doc_text(r) for r in self.recipes]
        all_vecs = self._embed([*skill_texts, *recipe_texts])
        n_s = len(skill_texts)
        self._skill_vecs = all_vecs[:n_s]
        self._recipe_vecs = all_vecs[n_s:]

        if self.backend == EMBED_MODEL:
            try:
                np.savez_compressed(self.npz_path, skill_vecs=self._skill_vecs, recipe_vecs=self._recipe_vecs)
                self.meta_path.write_text(
                    json.dumps(
                        {
                            "fingerprint": self._corpus_fingerprint(),
                            "backend": self.backend,
                            "skills_count": len(self.skills),
                            "recipes_count": len(self.recipes),
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
            except Exception as exc:
                logger.debug("Could not persist vector cache: %s", exc)

    def record_winning_recipe(self, recipe: EditRecipe) -> None:
        """Persist a high-performing Reel recipe locally so future edits retrieve it via RAG."""
        existing: list[dict] = []
        if self.custom_recipes_path.exists():
            try:
                loaded = json.loads(self.custom_recipes_path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    existing = [x for x in loaded if x.get("recipe_id") != recipe.recipe_id]
            except Exception:
                existing = []
        existing.append(asdict(recipe))
        self.custom_recipes_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
        self.recipes = self._load_all_recipes()
        self._ensure_index()

    def search_recipes(
        self,
        query_text: str,
        *,
        media_mode: Literal["photos", "videos", "mixed"] = "photos",
        subject_type: str = "",
        exclude_styles: Sequence[str] = (),
        blocked_styles: Sequence[str] = (),
        style_score_adjustments: dict[str, float] | None = None,
        top_k: int = 3,
    ) -> list[tuple[EditRecipe, float]]:
        if len(self.recipes) == 0 or len(self._recipe_vecs) == 0:
            return []
        q_vec = self._embed([query_text])[0]
        sims = self._recipe_vecs @ q_vec
        target_mode = "videos" if media_mode in {"videos", "mixed"} else "photos"
        excluded = {s.strip() for s in exclude_styles if s.strip()}
        blocked = {s.strip() for s in blocked_styles if s.strip()}
        adj = style_score_adjustments or {}

        scored: list[tuple[EditRecipe, float]] = []
        for idx, rec in enumerate(self.recipes):
            if rec.media_mode != "any" and rec.media_mode != target_mode:
                continue
            if rec.performance_score <= 0.1 or rec.base_style in blocked:
                continue
            score = float(sims[idx]) * max(0.35, rec.performance_score)
            score += float(adj.get(rec.base_style, 0.0)) * 0.45
            if subject_type and subject_type in rec.subject_types:
                score += 0.12
            if rec.base_style in excluded:
                score -= 0.35
            scored.append((rec, round(score, 4)))

        scored.sort(key=lambda x: -x[1])
        return scored[: max(1, int(top_k))]

    def search_skills(
        self,
        query_text: str,
        *,
        allowed_slots: Sequence[SlotName] = ("hero_vfx", "polish_grade"),
        require_clean_cutout_ok: bool = True,
        exclude_slugs: Sequence[str] = (),
        skill_score_adjustments: dict[str, float] | None = None,
        top_k: int = 8,
    ) -> list[tuple[SkillSpec, SlotName, float]]:
        if len(self.skills) == 0 or len(self._skill_vecs) == 0:
            return []
        q_vec = self._embed([query_text])[0]
        sims = self._skill_vecs @ q_vec
        allowed_set = set(allowed_slots)
        excluded = {s.strip() for s in exclude_slugs if s.strip()}
        adj = skill_score_adjustments or {}

        scored: list[tuple[SkillSpec, SlotName, float]] = []
        for idx, spec in enumerate(self.skills):
            if spec.slug in excluded:
                continue
            rule = get_skill_slot_rule(spec.slug)
            if rule.slot not in allowed_set:
                continue
            if rule.requires_clean_cutout and not require_clean_cutout_ok:
                continue
            final_sc = float(sims[idx]) + float(adj.get(spec.slug, 0.0)) * 0.45
            scored.append((spec, rule.slot, round(final_sc, 4)))

        scored.sort(key=lambda x: -x[2])
        return scored[: max(1, int(top_k))]
