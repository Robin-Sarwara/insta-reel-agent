"""Versioned Editing Knowledge Base: registries, validation, compatibility, retrieval, and research integration.

Supports three skill sources cleanly in one unified registry:
1. `sample_seed`: baseline JSON skills in `knowledge_base/skills/`
2. `local_skill_bridge`: all 87 taught Markdown skills from `skills/editing/*.md` (backed by `SKILL_RUNNERS`)
3. `gemini_deep_research`: validated research specs from `knowledge_base/research/` or `import_research_package()`

Important provenance rule:
- The 6 machine-readable research recipes are registered with `executable=True`.
- The 36 descriptive catalogue recipes are preserved with `executable=False` for retrieval/ranking ONLY.
- Unresolved skill IDs from decision/compatibility matrices are explicitly reported and BLOCKED from execution.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

logger = logging.getLogger(__name__)

_DEFAULT_KB_ROOT = Path(__file__).resolve().parents[3] / "knowledge_base"
_DEFAULT_LEGACY_SKILLS_ROOT = Path(__file__).resolve().parents[3] / "skills" / "editing"

# Reviewed aliases mapping ONLY genuinely implemented equivalents in this repo.
# Any ID NOT in self.skills and NOT in this map is explicitly reported & blocked.
REVIEWED_SKILL_ALIASES: dict[str, str] = {
    "photo_ken_burns_exp": "ken_burns_motion",
    "trans_cross_dissolve": "cinematic_dissolve",
    "typo_social_kinetic_captions": "word_by_word_captions",
    "vfx_film_grain_post": "film_grain_vignette",
    "vfx_halation_highlights": "light-simulation-halation-leaks",
    "vfx_synthetic_motion_blur": "motion-blur-polish",
    "cut_hard_standard": "editorial_restraint_hold",
    "editorial_restraint_hold": "editorial_restraint_hold",
}

_SLOT_TO_CATEGORY = {
    "hero_vfx": "vfx",
    "polish_grade": "color",
    "speech_captions": "typography",
    "qc": "cleanup",
}

_RESEARCH_CAT_MAP = {
    "cutting and editing techniques": "pacing",
    "transition techniques": "transition",
    "speed manipulation and time effects": "pacing",
    "camera movement simulation and motion effects": "motion",
    "cinematic and visual effects": "vfx",
    "color grading and color correction": "color",
    "typography, captions, and motion graphics": "typography",
    "sound design and audio engineering": "audio",
    "image and photograph editing for videos": "motion",
    "advanced storytelling and cinematic editing": "pacing",
}

_STYLE_ENERGY_MAP = {
    "fast_social_reel": "hype_aggressive",
    "recipe_fast_social_retention_reel": "hype_aggressive",
    "recipe_automotive_sports_velocity": "hype_aggressive",
    "luxury_showcase": "luxury_smooth",
    "recipe_luxury_brand_craftsmanship": "luxury_smooth",
    "cinematic_travel": "cinematic_dramatic",
    "recipe_cinematic_travel_visual_poem": "cinematic_dramatic",
    "photo_story_montage": "story_emotional",
    "recipe_emotional_wedding_memory": "story_emotional",
    "talking_head_dialogue": "story_emotional",
    "recipe_documentary_verite_interview": "story_emotional",
    "minimalist_narrative": "luxury_smooth",
}


def _validate_against_schema(data: dict[str, Any], schema: dict[str, Any], label: str) -> list[str]:
    """Lightweight JSON-Schema validator covering required fields, types, enums, pattern, and array items."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return [f"{label}: expected object, got {type(data).__name__}"]

    type_map = {
        "string": str,
        "number": (int, float),
        "integer": int,
        "boolean": bool,
        "array": list,
        "object": dict,
    }
    for req in schema.get("required", []):
        if req not in data:
            errors.append(f"{label}: missing required field '{req}'")

    props = schema.get("properties", {})
    for key, rules in props.items():
        if key not in data:
            continue
        val = data[key]
        expected_type = rules.get("type")
        if expected_type and expected_type in type_map:
            py_t = type_map[expected_type]
            if expected_type in {"number", "integer"} and isinstance(val, bool):
                errors.append(f"{label}.{key}: expected {expected_type}, got bool")
            elif not isinstance(val, py_t):
                errors.append(f"{label}.{key}: expected {expected_type}, got {type(val).__name__}")
                continue
        if expected_type == "string" and "pattern" in rules and isinstance(val, str):
            if not re.match(rules["pattern"], val):
                errors.append(f"{label}.{key}: value {val!r} does not match pattern {rules['pattern']!r}")
        if "enum" in rules and val not in rules["enum"]:
            errors.append(f"{label}.{key}: value {val!r} not in allowed enum {rules['enum']}")
        if expected_type == "array" and isinstance(val, list) and "items" in rules:
            item_rule = rules["items"]
            if "enum" in item_rule:
                for item in val:
                    if item not in item_rule["enum"]:
                        errors.append(f"{label}.{key}: item {item!r} not in allowed enum {item_rule['enum']}")
    return errors


def _tokenize(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(tok) >= 2}


def _extract_skill_id_tokens(text: str) -> list[str]:
    """Extract snake_case skill-like tokens from matrix prose fields."""
    hits = re.findall(r"\b(?:cut|trans|speed|motion|vfx|color|typo|audio|photo|story|editorial|interp)_[a-z0-9_]+\b", text or "")
    # Normalize parenthetical suffix artifacts and strip trailing underscores
    out: list[str] = []
    seen: set[str] = set()
    for h in hits:
        tok = h.strip("_")
        if tok and tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


def _infer_category(slug: str, triggers: list[str], slot: str) -> str:
    if slot in _SLOT_TO_CATEGORY:
        return _SLOT_TO_CATEGORY[slot]
    blob = f"{slug} {' '.join(triggers)}".lower()
    if any(k in blob for k in ("colour", "color", "grade", "lut", "glow", "halation", "exposure")):
        return "color"
    if any(k in blob for k in ("audio", "music", "silence", "bass", "lowpass", "remix", "sound")):
        return "audio"
    if any(k in blob for k in ("text", "caption", "title", "typography", "subtitle", "callout", "kinetic")):
        return "typography"
    if any(k in blob for k in ("transition", "shatter", "wipe", "morph", "zoom", "portal", "dissolve", "flicker")):
        return "transition"
    if any(k in blob for k in ("beat", "speed", "ramp", "cut", "montage", "sync")):
        return "pacing"
    if any(k in blob for k in ("camera", "orbit", "parallax", "shake", "stabil", "motion")):
        return "motion"
    if any(k in blob for k in ("qc", "polish", "sharpen", "denoise", "clean", "alpha")):
        return "cleanup"
    return "vfx"


def _first_description_line(markdown_body: str, fallback: str) -> str:
    for raw in (markdown_body or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-") or line.startswith("|") or line.startswith("```"):
            continue
        return line[:220]
    return fallback


class KnowledgeBase:
    """Modular registry for seed skills, 87 taught Markdown skills, research knowledge packs, and recipes."""

    def __init__(self, kb_root: Path | None = None, legacy_skills_root: Path | None = None) -> None:
        self.kb_root = Path(kb_root or _DEFAULT_KB_ROOT)
        self.legacy_skills_root = Path(legacy_skills_root or _DEFAULT_LEGACY_SKILLS_ROOT)
        self.version = "1.1.0"
        self.schemas: dict[str, dict[str, Any]] = {}
        self.skills: dict[str, dict[str, Any]] = {}
        self.recipes: dict[str, dict[str, Any]] = {}
        self.research_skills: dict[str, dict[str, Any]] = {}
        self.executable_research_recipes: dict[str, dict[str, Any]] = {}
        self.descriptive_catalogue_recipes: dict[str, dict[str, Any]] = {}
        self.decision_rules: list[dict[str, Any]] = []
        self.decision_matrix: list[dict[str, Any]] = []
        self.compatible_pairs: list[dict[str, Any]] = []
        self.incompatible_pairs: list[dict[str, Any]] = []
        self.dependencies: dict[str, list[str]] = {}
        self.anti_patterns: list[dict[str, Any]] = []
        self.research_anti_patterns: list[dict[str, Any]] = []
        self.research_compatibility_rows: list[dict[str, Any]] = []
        self.postproduction_workflow: list[dict[str, Any]] = []
        self.postproduction_stages_index: list[dict[str, Any]] = []
        self.analysis_modules: list[dict[str, Any]] = []
        self.culling_funnel_text: str = ""
        self.research_provenance: dict[str, Any] = {}
        self.examples: list[dict[str, Any]] = []
        self.legacy_skill_slugs: list[str] = []
        self.validation_errors: list[str] = []
        self.reload()

    def _register_virtual_restraint_skill(self) -> None:
        """Ensure explicit null-action editorial restraint exists as a first-class valid skill."""
        if "editorial_restraint_hold" not in self.skills:
            self.skills["editorial_restraint_hold"] = {
                "id": "editorial_restraint_hold",
                "name": "Editorial Restraint (Hold / Clean Cut)",
                "category": "pacing",
                "version": "1.0.0",
                "source": "gemini_deep_research",
                "description": "Intentional null-action editorial restraint: hard cuts, zero gratuitous VFX or zooms.",
                "supported_asset_types": ["video", "image"],
                "required_inputs": [],
                "min_visual_quality": 0,
                "parameters": {"hard_cut_baseline": True},
                "dependencies": [],
                "conflicts_with": ["whip_pan_transition"],
                "tags": ["restraint", "clean", "hard", "cut", "luxury", "documentary", "minimal"],
                "anti_patterns": [],
                "provenance": "gemini_research_v1:context_decision_matrix",
            }

    def _load_taught_skills(self) -> None:
        """Auto-import all taught Markdown skills from `skills/editing/*.md` into self.skills."""
        if not self.legacy_skills_root.exists():
            return

        slot_catalog: dict[str, Any] = {}
        try:
            from insta_agent.editing_skills.vector_index import SKILL_SLOT_CATALOG

            slot_catalog = dict(SKILL_SLOT_CATALOG)
        except Exception as exc:
            logger.debug("SKILL_SLOT_CATALOG unavailable (%s); importing without slot metadata.", exc)

        try:
            from insta_agent.editing_skills.registry import SkillRegistry

            specs = SkillRegistry(self.legacy_skills_root).all_skills()
        except Exception as exc:
            logger.warning("Failed to load taught SkillRegistry from %s: %s", self.legacy_skills_root, exc)
            self.legacy_skill_slugs = sorted(p.stem for p in self.legacy_skills_root.glob("*.md"))
            return

        self.legacy_skill_slugs = sorted(s.slug for s in specs)
        skill_schema = self.schemas.get("skill", {})

        for spec in specs:
            if spec.slug in self.skills:
                continue
            slot_rule = slot_catalog.get(spec.slug)
            slot = str(getattr(slot_rule, "slot", "specialized"))
            req_cutout = bool(getattr(slot_rule, "requires_clean_cutout", False))
            energy_tags = list(getattr(slot_rule, "energy_tags", ()))
            subject_tags = list(getattr(slot_rule, "subject_tags", ()))
            summary = str(getattr(slot_rule, "summary", "")).strip() or _first_description_line(
                spec.markdown_body, spec.name
            )

            raw_tags = (
                list(spec.triggers)
                + [t for t in spec.slug.split("-") if len(t) >= 2]
                + [t.lower() for t in re.findall(r"[a-zA-Z0-9]+", spec.name) if len(t) >= 2]
                + energy_tags
                + subject_tags
            )
            dedup_tags: list[str] = []
            seen_tags: set[str] = set()
            for tg in raw_tags:
                low = str(tg).strip().lower()
                if low and low not in seen_tags:
                    seen_tags.add(low)
                    dedup_tags.append(low)

            entry: dict[str, Any] = {
                "id": spec.slug,
                "runner_slug": spec.slug,
                "name": spec.name,
                "category": _infer_category(spec.slug, spec.triggers, slot),
                "slot": slot,
                "requires_clean_cutout": req_cutout,
                "difficulty": spec.difficulty,
                "implementability": spec.implementability,
                "version": "1.0.0",
                "source": "local_skill_bridge",
                "description": summary,
                "supported_asset_types": ["video", "image"],
                "required_inputs": [],
                "min_visual_quality": 45 if req_cutout else 20,
                "parameters": {},
                "dependencies": [],
                "conflicts_with": [],
                "tags": dedup_tags,
                "anti_patterns": [],
                "energy_tags": energy_tags,
                "subject_tags": subject_tags,
            }
            errs = _validate_against_schema(entry, skill_schema, f"taught_skill:{spec.slug}")
            if errs:
                self.validation_errors.extend(errs)
                continue
            self.skills[spec.slug] = entry

    def _load_research_package(self) -> None:
        """Load validated research artifacts from `knowledge_base/research/`."""
        rdir = self.kb_root / "research"
        if not rdir.exists():
            return

        prov_path = rdir / "PROVENANCE.json"
        if prov_path.exists():
            self.research_provenance = json.loads(prov_path.read_text(encoding="utf-8"))
        source_id = str(self.research_provenance.get("source_id") or "gemini_research_v1")

        # 1) 12 detailed machine-readable research skills
        skills_p = rdir / "skills_12.json"
        if skills_p.exists():
            raw_list = json.loads(skills_p.read_text(encoding="utf-8"))
            schema = self.schemas.get("research_skill", {})
            for idx, item in enumerate(raw_list):
                errs = _validate_against_schema(item, schema, f"research_skill[{idx}]:{item.get('skill_id', '?')}")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                sid = str(item["skill_id"])
                self.research_skills[sid] = item
                # Normalize default parameter dict for unified skill registry
                norm_params: dict[str, Any] = {}
                for pk, pval in (item.get("parameters") or {}).items():
                    if isinstance(pval, dict) and "default_value" in pval:
                        norm_params[pk] = pval["default_value"]
                    else:
                        norm_params[pk] = pval
                cat = _RESEARCH_CAT_MAP.get(str(item.get("category", "")).lower(), "vfx")
                asset_types = ["video", "image"]
                if sid == "photo_25d_parallax":
                    asset_types = ["image"]
                elif sid in {"audio_dialogue_duck_and_master"}:
                    asset_types = ["audio", "video"]
                elif sid in {"speed_bezier_ramp", "trans_morph_cut", "motion_active_speaker_reframe_9_16"}:
                    asset_types = ["video"]
                tags = sorted(
                    _tokenize(
                        f"{sid.replace('_', ' ')} {item.get('skill_name', '')} {item.get('category', '')} "
                        f"{' '.join(item.get('best_use_cases', []))} {' '.join(item.get('emotional_context', []))}"
                    )
                )
                self.skills[sid] = {
                    "id": sid,
                    "name": item["skill_name"],
                    "category": cat,
                    "version": "1.0.0",
                    "source": "gemini_deep_research",
                    "provenance": f"{source_id}:skills_12.json",
                    "description": item["description"],
                    "creative_purpose": item["creative_purpose"],
                    "supported_asset_types": asset_types,
                    "required_inputs": item.get("input_requirements", []),
                    "preconditions": item.get("preconditions", []),
                    "min_visual_quality": 45 if sid in {"speed_bezier_ramp", "photo_25d_parallax"} else 0,
                    "parameters": norm_params,
                    "parameter_specs": item.get("parameters", {}),
                    "execution_steps": item.get("execution_steps", []),
                    "dependencies": [],
                    "compatible_skills": item.get("compatible_skills", []),
                    "conflicts_with": item.get("conflicting_skills", []),
                    "avoid_when": item.get("avoid_when", []),
                    "quality_checks": item.get("quality_checks", []),
                    "complexity": item.get("complexity", "intermediate"),
                    "tags": tags,
                    "anti_patterns": [],
                }
                for conf in item.get("conflicting_skills", []):
                    self.incompatible_pairs.append({
                        "a": sid,
                        "b": conf,
                        "reason": f"Research skill conflict declared by '{sid}' ({source_id})",
                    })

        # 2) 6 executable step-level research recipes
        rec6_p = rdir / "recipes_executable_6.json"
        if rec6_p.exists():
            raw_recs = json.loads(rec6_p.read_text(encoding="utf-8"))
            schema = self.schemas.get("executable_recipe", {})
            for idx, item in enumerate(raw_recs):
                errs = _validate_against_schema(item, schema, f"executable_recipe[{idx}]:{item.get('recipe_id', '?')}")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                rid = str(item["recipe_id"])
                seq = item.get("skill_sequence") or []
                req_skills = [str(s["skill_id"]) for s in seq if isinstance(s, dict) and s.get("skill_id")]
                overrides = {
                    str(s["skill_id"]): dict(s.get("parameters") or {})
                    for s in seq
                    if isinstance(s, dict) and s.get("skill_id") and isinstance(s.get("parameters"), dict)
                }
                # Map media profiles cleanly for ranking/compatibility
                cats_blob = f"{rid} {' '.join(item.get('video_category', []))} {item.get('creative_goal', '')}".lower()
                profiles = ["video_only", "mixed_media", "multi_video"]
                pacing = "balanced"
                avg_shot = 2.8
                if any(k in cats_blob for k in ("documentary", "interview", "verite")):
                    profiles.extend(["dialogue"])
                    pacing = "balanced"
                    avg_shot = 3.2
                elif any(k in cats_blob for k in ("wedding", "memory", "emotional")):
                    profiles.extend(["images_with_music", "images_only"])
                    pacing = "slow"
                    avg_shot = 3.4
                elif any(k in cats_blob for k in ("automotive", "sports", "velocity", "social", "retention")):
                    profiles.extend(["music_driven"])
                    pacing = "rapid"
                    avg_shot = 1.8
                elif any(k in cats_blob for k in ("luxury", "brand", "craftsmanship")):
                    profiles.extend(["images_only", "images_with_music"])
                    pacing = "slow"
                    avg_shot = 3.5
                elif "travel" in cats_blob:
                    profiles.extend(["images_with_music", "music_driven"])
                    pacing = "balanced"
                    avg_shot = 2.6

                tags = sorted(
                    _tokenize(
                        f"{rid.replace('_', ' ')} {item['recipe_name']} "
                        f"{' '.join(item.get('video_category', []))} {' '.join(item.get('mood', []))}"
                    )
                )
                normalized = {
                    "id": rid,
                    "name": item["recipe_name"],
                    "style": rid,
                    "version": "1.0.0",
                    "source": "gemini_deep_research",
                    "provenance": f"{source_id}:recipes_executable_6.json",
                    "executable": True,
                    "description": item["creative_goal"],
                    "video_category": item.get("video_category", []),
                    "mood": item.get("mood", []),
                    "suitable_media_profiles": sorted(set(profiles)),
                    "pacing": pacing,
                    "target_avg_shot_sec": avg_shot,
                    "required_skills": req_skills,
                    "optional_skills": [],
                    "avoid_skills": [],
                    "skill_sequence": seq,
                    "parameter_overrides": overrides,
                    "fallback_strategy": item.get("fallback_strategy", []),
                    "avoid": item.get("avoid", []),
                    "quality_checks": item.get("quality_checks", []),
                    "color_direction": " | ".join(item.get("color_strategy", [])),
                    "audio_direction": " | ".join(item.get("audio_strategy", [])),
                    "transition_philosophy": "Hard cuts baseline; apply motivated match cuts or transitions per step conditions.",
                    "typography_direction": "Respect platform safe zones and CPS readability guidelines.",
                    "tags": tags,
                }
                self.executable_research_recipes[rid] = normalized
                self.recipes[rid] = normalized

        # 3) 36 descriptive catalogue recipes (STRICTLY executable=False!)
        rec36_p = rdir / "recipes_catalogue_36.json"
        if rec36_p.exists():
            raw_cat = json.loads(rec36_p.read_text(encoding="utf-8"))
            schema = self.schemas.get("catalogue_recipe", {})
            for idx, item in enumerate(raw_cat):
                errs = _validate_against_schema(item, schema, f"catalogue_recipe[{idx}]:{item.get('recipe_id', '?')}")
                if item.get("executable") is not False:
                    errs.append(f"catalogue_recipe:{item.get('recipe_id')}: MUST remain executable=false")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.descriptive_catalogue_recipes[str(item["recipe_id"])] = item

        # 4) 12 decision matrix rows
        dm_p = rdir / "context_decision_matrix.json"
        if dm_p.exists():
            raw_dm = json.loads(dm_p.read_text(encoding="utf-8"))
            schema = self.schemas.get("context_decision_matrix", {})
            for idx, row in enumerate(raw_dm):
                errs = _validate_against_schema(row, schema, f"decision_matrix[{idx}]")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                row_copy = dict(row)
                row_copy["heuristic_default"] = True
                row_copy["provenance"] = f"{source_id}:context_decision_matrix.json"
                self.decision_matrix.append(row_copy)

        # 5) 17 anti-patterns
        ap17_p = rdir / "anti_patterns_17.json"
        if ap17_p.exists():
            raw_ap = json.loads(ap17_p.read_text(encoding="utf-8"))
            schema = self.schemas.get("anti_patterns_17", {})
            for idx, row in enumerate(raw_ap):
                errs = _validate_against_schema(row, schema, f"anti_pattern_17[{idx}]")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.research_anti_patterns.append(row)

        # 6) 8 compatibility rows (merge conflict pairs conservatively)
        cm_p = rdir / "skill_compatibility_matrix.json"
        if cm_p.exists():
            raw_cm = json.loads(cm_p.read_text(encoding="utf-8"))
            schema = self.schemas.get("compatibility_rows", {})
            for idx, row in enumerate(raw_cm):
                errs = _validate_against_schema(row, schema, f"compat_row[{idx}]")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.research_compatibility_rows.append(row)
                a_ids = _extract_skill_id_tokens(row.get("skill_a", ""))
                b_conf_ids = _extract_skill_id_tokens(row.get("conflicting_skills_or_conditions", ""))
                for a_id in a_ids:
                    for b_id in b_conf_ids:
                        if a_id != b_id:
                            self.incompatible_pairs.append({
                                "a": a_id,
                                "b": b_id,
                                "reason": f"Research compatibility conflict ({row.get('skill_a')} vs {b_id})",
                            })

        # 7) 14-stage post-production workflow & index
        wf_idx_p = rdir / "postproduction_stages_index.json"
        if wf_idx_p.exists():
            self.postproduction_stages_index = json.loads(wf_idx_p.read_text(encoding="utf-8"))
        wf_p = rdir / "postproduction_workflow_14.json"
        if wf_p.exists():
            raw_wf = json.loads(wf_p.read_text(encoding="utf-8"))
            schema = self.schemas.get("postproduction_workflow", {})
            for idx, row in enumerate(raw_wf):
                errs = _validate_against_schema(row, schema, f"workflow[{idx}]")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.postproduction_workflow.append(row)

        # 8) 14 analysis modules & 4-gate culling funnel
        am_p = rdir / "multimodal_analysis_modules_14.json"
        if am_p.exists():
            raw_am = json.loads(am_p.read_text(encoding="utf-8"))
            schema = self.schemas.get("analysis_modules", {})
            for idx, row in enumerate(raw_am):
                errs = _validate_against_schema(row, schema, f"analysis_module[{idx}]")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.analysis_modules.append(row)

        cf_p = rdir / "selects_culling_funnel.txt"
        if cf_p.exists():
            self.culling_funnel_text = cf_p.read_text(encoding="utf-8").strip()

    def reload(self) -> None:
        self.schemas.clear()
        self.skills.clear()
        self.recipes.clear()
        self.research_skills.clear()
        self.executable_research_recipes.clear()
        self.descriptive_catalogue_recipes.clear()
        self.decision_rules.clear()
        self.decision_matrix.clear()
        self.compatible_pairs.clear()
        self.incompatible_pairs.clear()
        self.dependencies.clear()
        self.anti_patterns.clear()
        self.research_anti_patterns.clear()
        self.research_compatibility_rows.clear()
        self.postproduction_workflow.clear()
        self.postproduction_stages_index.clear()
        self.analysis_modules.clear()
        self.culling_funnel_text = ""
        self.research_provenance = {}
        self.examples.clear()
        self.legacy_skill_slugs.clear()
        self.validation_errors.clear()

        # Load schemas
        schemas_dir = self.kb_root / "schemas"
        if schemas_dir.exists():
            for p in sorted(schemas_dir.glob("*.schema.json")):
                key = p.name.replace(".schema.json", "")
                self.schemas[key] = json.loads(p.read_text(encoding="utf-8"))

        # Load explicit JSON seed skills
        skills_dir = self.kb_root / "skills"
        if skills_dir.exists():
            for p in sorted(skills_dir.glob("*.json")):
                data = json.loads(p.read_text(encoding="utf-8"))
                errs = _validate_against_schema(data, self.schemas.get("skill", {}), f"skill:{p.name}")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.skills[data["id"]] = data
                if data.get("dependencies"):
                    self.dependencies.setdefault(data["id"], []).extend(
                        [d for d in data["dependencies"] if d not in self.dependencies.get(data["id"], [])]
                    )

        # Register explicit null-action editorial restraint skill
        self._register_virtual_restraint_skill()

        # Bridge all 87 taught Markdown skills from skills/editing/*.md
        self._load_taught_skills()

        # Load seed recipes
        recipes_dir = self.kb_root / "recipes"
        if recipes_dir.exists():
            for p in sorted(recipes_dir.glob("*.json")):
                data = json.loads(p.read_text(encoding="utf-8"))
                errs = _validate_against_schema(data, self.schemas.get("recipe", {}), f"recipe:{p.name}")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                data.setdefault("executable", True)
                self.recipes[data["id"]] = data

        # Load decision rules
        rules_dir = self.kb_root / "decision_rules"
        if rules_dir.exists():
            for p in sorted(rules_dir.glob("*.json")):
                data = json.loads(p.read_text(encoding="utf-8"))
                errs = _validate_against_schema(data, self.schemas.get("decision_rule", {}), f"rules:{p.name}")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.version = str(data.get("version") or self.version)
                self.decision_rules.extend(data.get("rules", []))

        # Load compatibility matrix
        compat_dir = self.kb_root / "compatibility"
        if compat_dir.exists():
            for p in sorted(compat_dir.glob("*.json")):
                data = json.loads(p.read_text(encoding="utf-8"))
                errs = _validate_against_schema(data, self.schemas.get("compatibility", {}), f"compat:{p.name}")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.compatible_pairs.extend(data.get("compatible_pairs", []))
                self.incompatible_pairs.extend(data.get("incompatible_pairs", []))
                for sk, deps in data.get("dependencies", {}).items():
                    merged = list(self.dependencies.get(sk, []))
                    for d in deps:
                        if d not in merged:
                            merged.append(d)
                    self.dependencies[sk] = merged

        # Load anti-patterns
        ap_dir = self.kb_root / "anti_patterns"
        if ap_dir.exists():
            for p in sorted(ap_dir.glob("*.json")):
                data = json.loads(p.read_text(encoding="utf-8"))
                errs = _validate_against_schema(data, self.schemas.get("anti_pattern", {}), f"anti_pattern:{p.name}")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.anti_patterns.extend(data.get("anti_patterns", []))

        # Load examples
        ex_dir = self.kb_root / "examples"
        if ex_dir.exists():
            for p in sorted(ex_dir.glob("*.json")):
                data = json.loads(p.read_text(encoding="utf-8"))
                errs = _validate_against_schema(data, self.schemas.get("example", {}), f"example:{p.name}")
                if errs:
                    self.validation_errors.extend(errs)
                    continue
                self.examples.extend(data.get("examples", []))

        # Load full Gemini Deep Research package (skills_12, recipes_6, catalogue_36, matrices, workflows)
        self._load_research_package()

    def resolve_skill_id(self, skill_id: str) -> str | None:
        """Resolve a skill ID directly or through REVIEWED_SKILL_ALIASES; return None if unresolved."""
        sid = (skill_id or "").strip()
        if sid in self.skills:
            return sid
        if sid in REVIEWED_SKILL_ALIASES and REVIEWED_SKILL_ALIASES[sid] in self.skills:
            return REVIEWED_SKILL_ALIASES[sid]
        return None

    def is_skill_executable(self, skill_id: str) -> tuple[bool, str]:
        resolved = self.resolve_skill_id(skill_id)
        if resolved is not None:
            return True, resolved
        return False, f"Unresolved skill ID '{skill_id}' (no validated spec or reviewed alias); blocked from execution."

    def get_unresolved_skill_report(self) -> dict[str, Any]:
        """Audit all referenced skill IDs across executable recipes, decision matrix, and compatibility rows."""
        unresolved_exec: list[str] = []
        for rid, rec in self.executable_research_recipes.items():
            for step in rec.get("skill_sequence", []):
                sid = str(step.get("skill_id") or "")
                if self.resolve_skill_id(sid) is None:
                    unresolved_exec.append(f"{rid}:{sid}")

        dm_ids: set[str] = set()
        for row in self.decision_matrix:
            dm_ids.update(_extract_skill_id_tokens(row.get("recommended_technique", "")))
        cm_ids: set[str] = set()
        for row in self.research_compatibility_rows:
            cm_ids.update(_extract_skill_id_tokens(row.get("skill_a", "")))
            cm_ids.update(_extract_skill_id_tokens(row.get("compatible_skills", "")))
            cm_ids.update(_extract_skill_id_tokens(row.get("conflicting_skills_or_conditions", "")))

        aliased: dict[str, str] = {}
        dm_unresolved: list[str] = []
        for sid in sorted(dm_ids):
            if sid in self.skills:
                continue
            res = self.resolve_skill_id(sid)
            if res:
                aliased[sid] = res
            else:
                dm_unresolved.append(sid)

        cm_unresolved: list[str] = []
        for sid in sorted(cm_ids):
            if sid in self.skills:
                continue
            res = self.resolve_skill_id(sid)
            if res:
                aliased[sid] = res
            else:
                cm_unresolved.append(sid)

        blocked = sorted(set(dm_unresolved) | set(cm_unresolved))
        return {
            "unresolved_in_executable_recipes": unresolved_exec,
            "aliased_skill_ids": aliased,
            "unresolved_in_decision_matrix": dm_unresolved,
            "unresolved_in_compatibility_matrix": cm_unresolved,
            "blocked_skill_ids": blocked,
            "blocked_count": len(blocked),
        }

    def validate_all(self) -> dict[str, Any]:
        """Return full validation summary including research schemas and unresolved-skill audit."""
        ref_errors: list[str] = []
        for rec_id, rec in self.recipes.items():
            for sk in rec.get("required_skills", []) + rec.get("optional_skills", []):
                if self.resolve_skill_id(sk) is None:
                    ref_errors.append(f"recipe:{rec_id} references unknown skill '{sk}'")
        for sk_id, deps in self.dependencies.items():
            if sk_id not in self.skills:
                ref_errors.append(f"dependency source '{sk_id}' not in skill registry")
            for d in deps:
                if d not in self.skills:
                    ref_errors.append(f"dependency target '{d}' for '{sk_id}' not in skill registry")

        # Confirm zero descriptive catalogue recipes are accidentally marked executable
        for cid, crec in self.descriptive_catalogue_recipes.items():
            if crec.get("executable") is not False:
                ref_errors.append(f"catalogue_recipe:{cid} must have executable=false")

        unres = self.get_unresolved_skill_report()
        if unres["unresolved_in_executable_recipes"]:
            ref_errors.extend([f"unresolved executable recipe skill: {u}" for u in unres["unresolved_in_executable_recipes"]])

        seed_cnt = sum(1 for s in self.skills.values() if s.get("source") == "sample_seed")
        taught_cnt = sum(1 for s in self.skills.values() if s.get("source") == "local_skill_bridge")
        research_cnt = sum(1 for s in self.skills.values() if s.get("source") == "gemini_deep_research")
        seed_rec_cnt = sum(1 for r in self.recipes.values() if r.get("source") == "sample_seed")

        all_errors = self.validation_errors + ref_errors
        return {
            "valid": len(all_errors) == 0,
            "kb_version": self.version,
            "skills_count": len(self.skills),
            "seed_skills_count": seed_cnt,
            "taught_skills_count": taught_cnt,
            "research_skills_count": research_cnt,
            "research_detailed_skills_12": len(self.research_skills),
            "recipes_count": len(self.recipes),
            "seed_recipes_count": seed_rec_cnt,
            "executable_research_recipes_count": len(self.executable_research_recipes),
            "descriptive_catalogue_recipes_count": len(self.descriptive_catalogue_recipes),
            "decision_rules_count": len(self.decision_rules),
            "decision_matrix_rows_count": len(self.decision_matrix),
            "anti_patterns_count": len(self.anti_patterns),
            "research_anti_patterns_count": len(self.research_anti_patterns),
            "research_compatibility_rows_count": len(self.research_compatibility_rows),
            "postproduction_workflow_stages_count": len(self.postproduction_workflow),
            "analysis_modules_count": len(self.analysis_modules),
            "examples_count": len(self.examples),
            "legacy_markdown_skills_indexed": len(self.legacy_skill_slugs),
            "reviewed_aliases_count": len(REVIEWED_SKILL_ALIASES),
            "unresolved_report": unres,
            "errors": all_errors,
        }

    def rank_recipes(
        self,
        *,
        media_profile: str,
        has_speech: bool,
        has_music: bool,
        has_videos: bool,
        has_images: bool,
        has_high_fps_video: bool,
        avg_visual_quality: float,
        query_text: str = "",
        preferred_style: str = "",
        mood_hint: str = "",
        top_k: int = 5,
    ) -> dict[str, list[dict[str, Any]]]:
        """Rank both executable recipes and the 36 non-executable catalogue recipes with evidence-based rationales."""
        q_tokens = _tokenize(f"{query_text} {preferred_style.replace('_', ' ')} {mood_hint} {media_profile.replace('_', ' ')}")

        def _score_exec(rec: dict[str, Any]) -> dict[str, Any]:
            rid = rec["id"]
            score = 0.0
            reasons: list[str] = []
            if rec.get("source") == "gemini_deep_research":
                score += 1.5
            if media_profile in rec.get("suitable_media_profiles", []):
                score += 3.0
                reasons.append(f"matches profile '{media_profile}'")
            rec_tags = {str(t).lower() for t in rec.get("tags", [])}
            overlap = sorted(q_tokens & rec_tags)
            if overlap:
                score += min(6.0, len(overlap) * 1.4)
                reasons.append(f"tag fit: {', '.join(overlap[:4])}")
            if preferred_style and (preferred_style.lower() == rid.lower() or preferred_style.lower() == str(rec.get("style", "")).lower()):
                score += 12.0
                reasons.append("explicit user preference")

            # Footage feasibility checks
            feasibility = 1.0
            if rid == "recipe_documentary_verite_interview" and has_speech:
                score += 4.0
                reasons.append("speech-led footage detected")
            if rid == "recipe_automotive_sports_velocity" and not has_videos:
                feasibility *= 0.65
                reasons.append("reduced feasibility: no video clips")
            if rid == "recipe_automotive_sports_velocity" and has_high_fps_video:
                score += 2.0
                reasons.append("60fps+ velocity-ready footage")
            if rid in {"recipe_emotional_wedding_memory", "photo_story_montage"} and has_images:
                score += 1.5
                reasons.append("photo assets available")
            if rid in {"minimalist_narrative", "recipe_luxury_brand_craftsmanship"} and avg_visual_quality < 42.0:
                score += 2.5
                reasons.append("restrained treatment suits lower quality footage")
            if has_music and rid in {"fast_social_reel", "recipe_fast_social_retention_reel", "recipe_cinematic_travel_visual_poem"}:
                score += 1.2
                reasons.append("music bed available")

            final = round(score * feasibility, 2)
            return {
                "recipe_id": rid,
                "name": rec["name"],
                "source": rec.get("source", "sample_seed"),
                "executable": True,
                "score": final,
                "feasibility": round(feasibility, 2),
                "reasons": reasons or ["baseline fallback candidate"],
            }

        def _score_desc(item: dict[str, Any]) -> dict[str, Any]:
            fields = item.get("fields") or {}
            blob = f"{item.get('source_heading', '')} {fields.get('target_category', '')} {fields.get('desired_emotional_impact', '')} {fields.get('creative_objective', '')}"
            d_tokens = _tokenize(blob)
            overlap = sorted(q_tokens & d_tokens)
            sc = len(overlap) * 1.5
            if has_speech and any(k in blob.lower() for k in ("documentary", "interview", "podcast", "talking")):
                sc += 3.0
            if has_images and not has_videos and "photo" in blob.lower():
                sc += 2.5
            return {
                "recipe_id": item["recipe_id"],
                "name": fields.get("recipe_name") or item["source_heading"],
                "category": item.get("source_category", ""),
                "executable": False,
                "source": "gemini_deep_research_catalogue",
                "score": round(sc, 2),
                "matched_tokens": overlap[:5],
            }

        ranked_exec = sorted((_score_exec(r) for r in self.recipes.values()), key=lambda x: x["score"], reverse=True)[:top_k]
        ranked_desc = sorted((_score_desc(c) for c in self.descriptive_catalogue_recipes.values()), key=lambda x: x["score"], reverse=True)[:top_k]
        return {"ranked_executable": ranked_exec, "ranked_descriptive": ranked_desc}

    def evaluate_decision_matrix(
        self,
        *,
        has_speech: bool,
        has_music: bool,
        has_high_fps: bool,
        has_parallax_candidate: bool,
        aspect_ratio: str,
        editing_style: str,
        avg_visual_quality: float,
    ) -> list[dict[str, Any]]:
        """Evaluate the 12 research decision-matrix scenarios and flag resolved vs blocked techniques."""
        matches: list[dict[str, Any]] = []
        for row in self.decision_matrix:
            scen = str(row.get("scenario", "")).lower()
            applicable = False
            if "hard cut vs. dissolve" in scen:
                applicable = True
            elif "speed ramping" in scen and has_high_fps and avg_visual_quality >= 45.0:
                applicable = True
            elif "slow motion" in scen and has_high_fps:
                applicable = True
            elif "ken burns" in scen and (has_parallax_candidate or editing_style in {"photo_story_montage", "recipe_emotional_wedding_memory"}):
                applicable = True
            elif "cinematic lut" in scen:
                applicable = True
            elif "captions vs. ott" in scen:
                applicable = True
            elif "sound effects" in scen and (has_speech or has_music):
                applicable = True
            elif "morph cut" in scen and has_speech:
                applicable = True
            elif "restraint" in scen and (avg_visual_quality < 42.0 or "luxury" in editing_style or "minimal" in editing_style):
                applicable = True

            if not applicable:
                continue
            tech_ids = _extract_skill_id_tokens(row.get("recommended_technique", ""))
            resolved: list[str] = []
            blocked: list[str] = []
            for tid in tech_ids:
                r = self.resolve_skill_id(tid)
                if r:
                    resolved.append(r)
                else:
                    blocked.append(tid)
            matches.append({
                "scenario": row["scenario"],
                "decision": row["editing_decision"],
                "resolved_skills": resolved,
                "blocked_unresolved_skills": blocked,
                "heuristic_default": True,
                "provenance": row.get("provenance", "gemini_research_v1"),
            })
        return matches

    def import_research_pack(self, pack_dir: Path) -> dict[str, Any]:
        """Validate & import either a full research package (with `knowledge_base/`) or a flat pack."""
        src = Path(pack_dir)
        if not src.exists() or not src.is_dir():
            return {"imported_count": 0, "skipped_count": 0, "errors": [f"Research pack directory not found: {src}"]}

        # Handle full package layout like ai_video_editing_research_package/
        nested_kb = src / "knowledge_base"
        if nested_kb.exists() and (nested_kb / "skills" / "skills_12.json").exists():
            return self.import_research_package(src)

        schema_map = {
            "skills": "skill",
            "recipes": "recipe",
            "decision_rules": "decision_rule",
            "anti_patterns": "anti_pattern",
            "compatibility": "compatibility",
            "examples": "example",
        }
        imported: list[str] = []
        skipped: list[str] = []
        errors: list[str] = []

        for subdir, schema_key in schema_map.items():
            src_sub = src / subdir
            if not src_sub.exists():
                continue
            dst_sub = self.kb_root / subdir
            dst_sub.mkdir(parents=True, exist_ok=True)
            schema = self.schemas.get(schema_key, {})
            for jf in sorted(src_sub.glob("*.json")):
                try:
                    data = json.loads(jf.read_text(encoding="utf-8"))
                except Exception as exc:
                    skipped.append(f"{subdir}/{jf.name}")
                    errors.append(f"{subdir}/{jf.name}: invalid JSON ({exc})")
                    continue
                if isinstance(data, dict):
                    data["source"] = "gemini_deep_research"
                errs = _validate_against_schema(data, schema, f"research:{subdir}/{jf.name}")
                if errs:
                    skipped.append(f"{subdir}/{jf.name}")
                    errors.extend(errs)
                    continue
                dst_path = dst_sub / jf.name
                dst_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
                imported.append(f"{subdir}/{jf.name}")

        self.reload()
        return {
            "imported_count": len(imported),
            "imported": imported,
            "skipped_count": len(skipped),
            "skipped": skipped,
            "errors": errors,
            "kb_valid": self.validate_all()["valid"],
        }

    def import_research_package(self, package_dir: Path) -> dict[str, Any]:
        """Validate & copy a structured Gemini Deep Research package into `knowledge_base/research/`."""
        src_kb = Path(package_dir) / "knowledge_base"
        if not src_kb.exists():
            return {"imported_count": 0, "skipped_count": 0, "errors": [f"Missing knowledge_base/ in {package_dir}"]}

        dst = self.kb_root / "research"
        dst.mkdir(parents=True, exist_ok=True)
        mapping = {
            "skills/skills_12.json": "skills_12.json",
            "recipes/recipes_executable_6.json": "recipes_executable_6.json",
            "recipes/recipes_catalogue_36.json": "recipes_catalogue_36.json",
            "decision_rules/context_decision_matrix.json": "context_decision_matrix.json",
            "guardrails/anti_patterns_17.json": "anti_patterns_17.json",
            "guardrails/skill_compatibility_matrix.json": "skill_compatibility_matrix.json",
            "workflows/postproduction_stages_index.json": "postproduction_stages_index.json",
            "workflows/postproduction_workflow_14.json": "postproduction_workflow_14.json",
            "analysis/multimodal_analysis_modules_14.json": "multimodal_analysis_modules_14.json",
            "analysis/selects_culling_funnel.txt": "selects_culling_funnel.txt",
        }
        imported: list[str] = []
        skipped: list[str] = []
        files_meta: list[dict[str, Any]] = []
        for rel, target_name in mapping.items():
            sp = src_kb / rel
            if not sp.exists():
                skipped.append(rel)
                continue
            dp = dst / target_name
            shutil.copy2(sp, dp)
            imported.append(target_name)
            files_meta.append({
                "file": target_name,
                "source_rel": rel,
                "bytes": dp.stat().st_size,
                "sha256": hashlib.sha256(dp.read_bytes()).hexdigest(),
            })

        prov = {
            "schema_version": "1.0.0",
            "source_id": "gemini_research_v1",
            "source_package": str(Path(package_dir).name),
            "imported_at": datetime.now(timezone.utc).isoformat(),
            "files": files_meta,
        }
        (dst / "PROVENANCE.json").write_text(json.dumps(prov, indent=2), encoding="utf-8")
        self.reload()
        val = self.validate_all()
        return {
            "imported_count": len(imported),
            "imported": imported,
            "skipped_count": len(skipped),
            "skipped": skipped,
            "errors": val["errors"],
            "kb_valid": val["valid"],
            "unresolved_report": val["unresolved_report"],
        }

    def get_skill(self, skill_id: str) -> dict[str, Any] | None:
        resolved = self.resolve_skill_id(skill_id)
        return self.skills.get(resolved) if resolved else None

    def get_recipe(self, recipe_id: str) -> dict[str, Any] | None:
        return self.recipes.get(recipe_id)

    def list_taught_skills(self) -> list[dict[str, Any]]:
        return [s for s in self.skills.values() if s.get("source") == "local_skill_bridge"]

    def resolve_dependencies(self, skill_ids: list[str]) -> list[str]:
        """Return topologically ordered skill IDs including all transitive dependencies."""
        ordered: list[str] = []
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(sid: str) -> None:
            resolved = self.resolve_skill_id(sid)
            if resolved is None or resolved in visited:
                return
            if resolved in visiting:
                return
            visiting.add(resolved)
            for dep in self.dependencies.get(resolved, []):
                visit(dep)
            visiting.remove(resolved)
            visited.add(resolved)
            ordered.append(resolved)

        for sid in skill_ids:
            visit(sid)
        return ordered

    def check_compatibility(self, skill_ids: list[str]) -> tuple[list[str], list[str]]:
        """Check selected skills against both seed and research compatibility/conflict matrices."""
        keep: list[str] = []
        warnings: list[str] = []
        incompat_map: dict[tuple[str, str], str] = {}
        for pair in self.incompatible_pairs:
            a_raw, b_raw = str(pair.get("a")), str(pair.get("b"))
            a = self.resolve_skill_id(a_raw) or a_raw
            b = self.resolve_skill_id(b_raw) or b_raw
            reason = str(pair.get("reason") or "incompatible pair")
            if a != b:
                incompat_map[(a, b)] = reason
                incompat_map[(b, a)] = reason

        for raw_sid in skill_ids:
            sid = self.resolve_skill_id(raw_sid)
            if sid is None:
                warnings.append(f"Blocked unresolved skill '{raw_sid}'")
                continue
            sk = self.skills[sid]
            conflict_found = False
            for existing in keep:
                if (sid, existing) in incompat_map:
                    warnings.append(f"Dropped '{sid}' (conflicts with '{existing}'): {incompat_map[(sid, existing)]}")
                    conflict_found = True
                    break
                existing_raw_conf = [self.resolve_skill_id(c) or c for c in sk.get("conflicts_with", [])]
                if existing in existing_raw_conf:
                    warnings.append(f"Dropped '{sid}' (declared conflict with '{existing}')")
                    conflict_found = True
                    break
            if not conflict_found and sid not in keep:
                keep.append(sid)
        return keep, warnings

    def retrieve_relevant_knowledge(
        self,
        *,
        query_tags: list[str],
        media_profile: str,
        preferred_style: str = "",
        max_recipes: int = 3,
        max_skills: int = 8,
    ) -> dict[str, Any]:
        """Retrieve only relevant recipes, skills, rules, and anti-patterns — never the full KB dump."""
        tokens = {t.lower().strip() for t in query_tags + preferred_style.replace("_", " ").split() if t.strip()}

        def score_recipe(rec: dict[str, Any]) -> float:
            sc = 0.0
            if media_profile in rec.get("suitable_media_profiles", []):
                sc += 3.0
            rec_tags = {str(t).lower() for t in rec.get("tags", [])}
            sc += len(tokens & rec_tags) * 1.5
            if preferred_style and (
                preferred_style.lower() in rec["id"].lower() or preferred_style.lower() in rec["style"].lower()
            ):
                sc += 5.0
            return sc

        ranked_recipes = sorted(self.recipes.values(), key=score_recipe, reverse=True)[:max_recipes]
        candidate_skill_ids: set[str] = set()
        for rec in ranked_recipes:
            candidate_skill_ids.update(rec.get("required_skills", []))
            candidate_skill_ids.update(rec.get("optional_skills", []))

        def score_skill(sk: dict[str, Any]) -> float:
            sc = 2.0 if sk["id"] in candidate_skill_ids else 0.0
            sk_tags = {str(t).lower() for t in sk.get("tags", [])}
            sc += len(tokens & sk_tags) * 1.2
            if sk["category"] == "cleanup":
                sc += 1.0
            return sc

        ranked_skills = sorted(self.skills.values(), key=score_skill, reverse=True)[:max_skills]
        return {
            "kb_version": self.version,
            "recipes": ranked_recipes,
            "skills": ranked_skills,
            "decision_rules": self.decision_rules,
            "anti_patterns": self.anti_patterns,
            "research_anti_patterns_count": len(self.research_anti_patterns),
        }

    def retrieve_taught_skills(
        self,
        *,
        query_text: str,
        editing_style: str,
        media_profile: str,
        requested_slugs: Sequence[str] = (),
        quarantined_skills: set[str] | None = None,
        skill_scores: dict[str, float] | None = None,
        allow_cutout: bool = True,
        max_auto_hero: int = 1,
        max_auto_polish: int = 1,
    ) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
        """Select from ANY of the 87 taught skills (`local_skill_bridge`), honoring Telegram feedback blocks."""
        blocked = quarantined_skills or set()
        scores_map = skill_scores or {}
        selected: list[dict[str, Any]] = []
        selected_ids: set[str] = set()
        excluded: list[tuple[str, str]] = []

        cleaned_req = [str(s).strip() for s in requested_slugs if str(s).strip()]
        for slug in cleaned_req:
            sk = self.skills.get(slug)
            if sk is None or sk.get("source") != "local_skill_bridge":
                excluded.append((slug, f"Requested taught skill '{slug}' not found in skills/editing/*.md."))
                continue
            if slug in blocked:
                excluded.append((slug, "Blocked by user Telegram feedback ('Worst' ratings)."))
                continue
            if sk.get("requires_clean_cutout") and not allow_cutout:
                excluded.append((slug, "Visual quality too low for clean neural cutout."))
                continue
            if slug not in selected_ids:
                selected.append(sk)
                selected_ids.add(slug)

        if cleaned_req:
            return selected, excluded

        q_tokens = _tokenize(f"{query_text} {editing_style.replace('_', ' ')} {media_profile.replace('_', ' ')}")
        target_energy = _STYLE_ENERGY_MAP.get(editing_style, "cinematic_dramatic")
        hero_candidates: list[tuple[float, dict[str, Any]]] = []
        polish_candidates: list[tuple[float, dict[str, Any]]] = []
        spec_candidates: list[tuple[float, dict[str, Any]]] = []

        for sk in self.list_taught_skills():
            sid = sk["id"]
            if sid in selected_ids:
                continue
            if sid in blocked:
                excluded.append((sid, "Quarantined by user Telegram feedback ('Worst' ratings)."))
                continue
            if sk.get("requires_clean_cutout") and not allow_cutout:
                continue

            sk_tokens = {t for tg in sk.get("tags", []) for t in _tokenize(str(tg))}
            overlap = len(q_tokens & sk_tokens)
            fb_boost = float(scores_map.get(sid, 0.0)) * 2.5
            slot = sk.get("slot", "specialized")
            energy_match = 2.0 if target_energy in sk.get("energy_tags", []) else 0.0
            total = overlap * 1.4 + energy_match + fb_boost

            if slot == "hero_vfx" and overlap >= 1 and total >= 2.2:
                hero_candidates.append((total, sk))
            elif slot == "polish_grade" and (overlap >= 1 or energy_match > 0) and total >= 1.5:
                if sid == "music-remix-natural-ending" and "music" not in q_tokens and "remix" not in q_tokens:
                    continue
                polish_candidates.append((total, sk))
            elif slot == "specialized" and overlap >= 3:
                spec_candidates.append((total, sk))

        hero_candidates.sort(key=lambda x: (x[0], 0 if x[1].get("requires_clean_cutout") else 1), reverse=True)
        polish_candidates.sort(key=lambda x: x[0], reverse=True)
        spec_candidates.sort(key=lambda x: x[0], reverse=True)

        if spec_candidates and max_auto_hero > 0:
            sk = spec_candidates[0][1]
            selected.append(sk)
            selected_ids.add(sk["id"])
        elif hero_candidates and max_auto_hero > 0:
            sk = hero_candidates[0][1]
            if not sk.get("requires_clean_cutout") or any(w in q_tokens for w in ("cutout", "freeze", "shatter", "holo")):
                selected.append(sk)
                selected_ids.add(sk["id"])

        for _, sk in polish_candidates:
            if len([s for s in selected if s.get("slot") == "polish_grade"]) >= max_auto_polish:
                break
            if sk["id"] not in selected_ids:
                selected.append(sk)
                selected_ids.add(sk["id"])

        return selected, excluded
