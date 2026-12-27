"""Selective-retrieval Gemini planner outputting validated JSON edit plans."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Sequence

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from insta_agent.config import Settings
from insta_agent.editing_skills.registry import SkillRegistry, SkillSpec

logger = logging.getLogger(__name__)

# Gemini 2.5 Flash standard pay-as-you-go estimate (USD per 1M tokens)
GEMINI_25_FLASH_INPUT_USD_PER_M = 0.15
GEMINI_25_FLASH_OUTPUT_USD_PER_M = 0.60


class SkillStepPlan(BaseModel):
    skill_slug: str
    reason: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


class EditingSkillPlan(BaseModel):
    goal: str
    target_duration_sec: float = 8.0
    target_resolution: str = "1080x1920"
    target_fps: int = 30
    title_text: str = ""
    caption_text: str = ""
    steps: list[SkillStepPlan] = Field(default_factory=list)


class _GeminiSkillStepSchema(BaseModel):
    """Gemini-safe schema (avoids arbitrary dict additionalProperties errors)."""

    skill_slug: str = Field(description="Exact slug from the provided skills list.")
    reason: str = Field(description="Concise 1-sentence reason why this skill applies.")
    params_json: str = Field(
        default="{}",
        description="JSON object string of optional skill settings (e.g. '{\"preset\": \"black_gold\"}').",
    )


class _GeminiEditingPlanSchema(BaseModel):
    goal: str
    target_duration_sec: float = 8.0
    target_resolution: str = "1080x1920"
    target_fps: int = 30
    title_text: str = ""
    caption_text: str = ""
    steps: list[_GeminiSkillStepSchema] = Field(default_factory=list)


@dataclass(frozen=True)
class PlanResult:
    plan: EditingSkillPlan
    retrieved_slugs: list[str]
    model_used: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    used_fallback: bool = False


def _estimate_cost_usd(model_name: str, input_tokens: int, output_tokens: int) -> float:
    low = (model_name or "").lower()
    if "lite" in low:
        in_rate, out_rate = 0.10, 0.40
    else:
        in_rate, out_rate = GEMINI_25_FLASH_INPUT_USD_PER_M, GEMINI_25_FLASH_OUTPUT_USD_PER_M
    return round((input_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate, 6)


def _sanitize_plan_steps(
    raw_steps: Sequence[SkillStepPlan],
    allowed_specs: Sequence[SkillSpec],
) -> list[SkillStepPlan]:
    allowed_set = {s.slug for s in allowed_specs}
    seen: set[str] = set()
    cleaned: list[SkillStepPlan] = []
    for st in raw_steps:
        slug = st.skill_slug.strip()
        if slug not in allowed_set or slug in seen:
            continue
        seen.add(slug)
        cleaned.append(st)
    if not cleaned:
        cleaned = [
            SkillStepPlan(skill_slug=s.slug, reason=f"Matched request for {s.name}.", params={})
            for s in allowed_specs
        ]
    return cleaned


def _build_fallback_plan(
    specs: Sequence[SkillSpec],
    *,
    user_prompt: str,
    target_duration_sec: float,
    title_text: str,
    caption_text: str,
) -> EditingSkillPlan:
    steps = [
        SkillStepPlan(
            skill_slug=s.slug,
            reason=f"Selected deterministically from retrieved skill '{s.name}'.",
            params={},
        )
        for s in specs
    ]
    return EditingSkillPlan(
        goal=user_prompt.strip() or "Apply selected editing skills cleanly.",
        target_duration_sec=max(4.0, min(60.0, float(target_duration_sec))),
        target_resolution="1080x1920",
        target_fps=30,
        title_text=title_text.strip(),
        caption_text=caption_text.strip(),
        steps=steps,
    )


def plan_edit_with_gemini(
    settings: Settings,
    registry: SkillRegistry,
    *,
    user_prompt: str,
    video_meta: dict[str, Any],
    requested_slugs: Sequence[str] = (),
    target_duration_sec: float = 8.0,
    title_text: str = "",
    caption_text: str = "",
    user_taste_rules: Sequence[str] = (),
    max_skills: int = 4,
    mock: bool = False,
) -> PlanResult:
    """Retrieve ONLY relevant skill specs and ask Gemini for a structured JSON edit plan."""
    retrieved = registry.retrieve(
        user_prompt,
        requested_slugs=requested_slugs,
        max_skills=max_skills,
    )
    retrieved_slugs = [s.slug for s in retrieved]
    fallback_plan = _build_fallback_plan(
        retrieved,
        user_prompt=user_prompt,
        target_duration_sec=target_duration_sec,
        title_text=title_text,
        caption_text=caption_text,
    )

    if mock or not settings.has_gemini or not retrieved:
        return PlanResult(
            plan=fallback_plan,
            retrieved_slugs=retrieved_slugs,
            model_used="fallback_mock",
            input_tokens=0,
            output_tokens=0,
            estimated_cost_usd=0.0,
            used_fallback=True,
        )

    skill_docs_block = "\n\n".join(
        f"### SKILL SLUG: `{s.slug}` (#{s.skill_id} — {s.name})\n{s.markdown_body[:1800]}"
        for s in retrieved
    )
    taste_block = ""
    clean_rules = [str(r).strip() for r in user_taste_rules if str(r).strip()][:10]
    if clean_rules:
        taste_block = (
            "\n\nOwner's STRICT Taste Rules (learned from past Telegram ratings & written reviews — obey these!):\n"
            + "\n".join(f"- {r}" for r in clean_rules)
        )
    prompt = f"""
You are an expert vertical Instagram Reels editing planner.
Produce a concise, deterministic JSON edit plan using **ONLY** the retrieved skill slugs below (never invent slugs outside this list!).

User request:
{user_prompt.strip()}

Input video metadata:
{json.dumps(video_meta, ensure_ascii=False)}

Desired duration: ~{target_duration_sec:.1f}s
Requested title text (optional): {title_text!r}
Requested caption text (optional): {caption_text!r}{taste_block}

Allowed skills (ONLY these {len(retrieved)} retrieved entries):
{skill_docs_block}

Rules:
1. Order `steps` logically (e.g. timing/cuts/transitions -> masks -> colour grade -> text/captions -> `final-polish-qc-pass` LAST if included).
2. Keep `target_resolution` = `"1080x1920"` and `target_fps` = `30`.
3. Put any skill parameters inside `params_json` as valid JSON matching the skill's `Settings` / `Inputs` (e.g. `{{"preset": "black_gold", "glow_strength": 0.35}}`).
4. Preserve user-supplied `caption_text` / `title_text` if provided.
"""
    client = genai.Client(api_key=settings.gemini_api_key)
    candidates = list(dict.fromkeys(["gemini-2.5-flash", settings.gemini_text_model]))
    for model_name in candidates:
        if not model_name:
            continue
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=_GeminiEditingPlanSchema,
                    temperature=0.2,
                ),
            )
            raw_plan = _GeminiEditingPlanSchema.model_validate_json(res.text)
            parsed_steps: list[SkillStepPlan] = []
            for st in raw_plan.steps:
                params: dict[str, Any] = {}
                try:
                    loaded = json.loads(st.params_json or "{}")
                    if isinstance(loaded, dict):
                        params = loaded
                except Exception:
                    params = {}
                parsed_steps.append(
                    SkillStepPlan(skill_slug=st.skill_slug, reason=st.reason, params=params)
                )
            sanitized_steps = _sanitize_plan_steps(parsed_steps, retrieved)
            plan = EditingSkillPlan(
                goal=raw_plan.goal or fallback_plan.goal,
                target_duration_sec=max(4.0, min(60.0, float(raw_plan.target_duration_sec or target_duration_sec))),
                target_resolution="1080x1920",
                target_fps=30,
                title_text=(title_text.strip() or raw_plan.title_text.strip()),
                caption_text=(caption_text.strip() or raw_plan.caption_text.strip()),
                steps=sanitized_steps,
            )
            usage = getattr(res, "usage_metadata", None)
            in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
            out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
            return PlanResult(
                plan=plan,
                retrieved_slugs=retrieved_slugs,
                model_used=model_name,
                input_tokens=in_tok,
                output_tokens=out_tok,
                estimated_cost_usd=_estimate_cost_usd(model_name, in_tok, out_tok),
                used_fallback=False,
            )
        except Exception as exc:
            logger.warning("Gemini skill planner failed on %s: %s", model_name, exc)

    return PlanResult(
        plan=fallback_plan,
        retrieved_slugs=retrieved_slugs,
        model_used="fallback_error",
        input_tokens=0,
        output_tokens=0,
        estimated_cost_usd=0.0,
        used_fallback=True,
    )
