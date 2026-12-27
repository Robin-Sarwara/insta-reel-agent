"""Phase 2 tests: foundation schemas, BaseAgent retry/validation, KnowledgeBase, ProjectStore."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import BaseModel

from insta_agent.studio.agent_base import AgentExecutionError, BaseAgent, UsageAccumulator
from insta_agent.studio.knowledge import KnowledgeBase
from insta_agent.studio.project_store import ProjectStore, transition_state
from insta_agent.studio.schemas import ProjectStage, ProjectState


class _EchoIn(BaseModel):
    value: int


class _EchoOut(BaseModel):
    doubled: int


class _FlakyAgent(BaseAgent[_EchoIn, _EchoOut]):
    agent_id = "flaky_test_agent"
    name = "Flaky Test Agent"
    input_schema = _EchoIn
    output_schema = _EchoOut
    max_retries = 2

    def __init__(self, fail_times: int) -> None:
        super().__init__(provider=None)
        self.fail_times = fail_times
        self.calls = 0

    def _execute(self, payload: _EchoIn, usage: UsageAccumulator) -> _EchoOut:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError(f"transient failure #{self.calls}")
        usage.record(prompt_tokens=10, output_tokens=5, estimated_cost_usd=0.0001, model_name="test")
        return _EchoOut(doubled=payload.value * 2)


def test_knowledge_base_validates_all_seed_entries() -> None:
    kb = KnowledgeBase()
    summary = kb.validate_all()
    assert summary["valid"], f"KB validation failed: {summary['errors']}"
    assert summary["skills_count"] >= 12
    assert summary["recipes_count"] >= 6
    assert summary["decision_rules_count"] >= 5
    assert summary["anti_patterns_count"] >= 5


def test_knowledge_base_compatibility_and_dependencies() -> None:
    kb = KnowledgeBase()
    cleaned, warnings = kb.check_compatibility(["ken_burns_motion", "parallax_2_5d", "whip_pan_transition", "cinematic_dissolve"])
    assert "ken_burns_motion" in cleaned
    assert "parallax_2_5d" not in cleaned
    assert "whip_pan_transition" in cleaned
    assert "cinematic_dissolve" not in cleaned
    assert len(warnings) >= 2

    ordered = kb.resolve_dependencies(["film_grain_vignette"])
    assert ordered.index("exposure_correction") < ordered.index("cinematic_color_grade") < ordered.index("film_grain_vignette")


def test_knowledge_base_selective_retrieval() -> None:
    kb = KnowledgeBase()
    res = kb.retrieve_relevant_knowledge(
        query_tags=["dialogue", "speech", "voiceover"],
        media_profile="dialogue",
        max_recipes=2,
        max_skills=5,
    )
    assert len(res["recipes"]) == 2
    assert res["recipes"][0]["id"] == "talking_head_dialogue"
    assert len(res["skills"]) == 5


def test_base_agent_retries_and_validates() -> None:
    agent = _FlakyAgent(fail_times=1)
    out, rec = agent.run({"value": 7}, stage="TEST")
    assert out.doubled == 14
    assert rec.status == "retried"
    assert rec.attempts == 2
    assert rec.prompt_tokens == 10

    always_fail = _FlakyAgent(fail_times=5)
    with pytest.raises(AgentExecutionError):
        always_fail.run({"value": 1}, stage="TEST")


def test_project_store_persistence_transitions_and_cache(tmp_path: Path) -> None:
    store = ProjectStore(workspace_root=tmp_path / "projects", db_path=tmp_path / "test.db")
    state = ProjectState(project_id="proj_001")
    store.save_state(state)
    transition_state(state, ProjectStage.ASSET_INGESTION, reason="registered", store=store)
    transition_state(state, ProjectStage.MEDIA_ANALYSIS, reason="analyzing", store=store)

    loaded = store.load_state("proj_001")
    assert loaded.stage == ProjectStage.MEDIA_ANALYSIS
    assert len(loaded.stage_history) == 2

    events = store.get_stage_events("proj_001")
    assert [e["to_stage"] for e in events] == ["ASSET_INGESTION", "MEDIA_ANALYSIS"]

    store.set_cached_analysis("abc123", "video", {"duration_sec": 4.2})
    assert store.get_cached_analysis("abc123", "video") == {"duration_sec": 4.2}
    assert store.get_cached_analysis("missing", "video") is None
