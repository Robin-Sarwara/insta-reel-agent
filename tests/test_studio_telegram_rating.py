"""Tests verifying Telegram Multi-Agent Studio integration + self-improving Rate-Edit loop."""

from __future__ import annotations

from pathlib import Path

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.editor_agents import run_editor_pipeline
from insta_agent.studio.creative_agents import run_creative_intelligence_layer
from insta_agent.studio.media_analysts import run_media_intelligence_layer
from insta_agent.studio.project_store import ProjectStore, compute_file_sha256
from insta_agent.studio.providers import HeuristicFallbackProvider
from insta_agent.studio.schemas import AssetRecord, AssetType, OutputSettings, UserInstructions
from studio_fixtures import create_test_video


def _mk_asset(aid: str, p: Path, atype: AssetType) -> AssetRecord:
    return AssetRecord(
        asset_id=aid,
        path=str(p),
        filename=p.name,
        asset_type=atype,
        size_bytes=p.stat().st_size,
        sha256=compute_file_sha256(p),
    )


def test_studio_feedback_blocks_quarantined_style_and_applies_taste_lessons(tmp_path: Path) -> None:
    db_path = tmp_path / "feedback.db"
    db = Database(db_path)

    # Quarantine `fast_social_reel` with 2 "worst" ratings + add a distilled taste lesson
    p1 = db.record_edit_pattern(
        category_name="cars",
        subject_name="Clip A",
        base_engine="multi_agent_studio",
        base_style="fast_social_reel",
        timeline_pattern="4act_cv_0.30",
        hero_skill="whip_pan_transition",
        polish_skill="",
        skills=["fast_social_reel"],
    )
    p2 = db.record_edit_pattern(
        category_name="cars",
        subject_name="Clip B",
        base_engine="multi_agent_studio",
        base_style="fast_social_reel",
        timeline_pattern="4act_cv_0.28",
        hero_skill="whip_pan_transition",
        polish_skill="",
        skills=["fast_social_reel"],
    )
    db.save_edit_rating(p1, rating="worst", review_text="Too frantic")
    db.save_edit_rating(p2, rating="worst", review_text="Still too frantic")
    db.add_edit_taste_lesson(
        pattern_id=p2,
        rating="worst",
        raw_review="Too frantic on night clips",
        distilled_rule="Avoid whip transitions on night footage",
    )

    vid = create_test_video(tmp_path / "night.mp4", duration_sec=3.0)
    store = ProjectStore(workspace_root=tmp_path / "ws", db_path=db_path)
    mr, _ = run_media_intelligence_layer([_mk_asset("v1", vid, AssetType.VIDEO)], provider=HeuristicFallbackProvider(), store=store)

    strat, _ = run_creative_intelligence_layer(
        mr,
        UserInstructions(prompt="Fast high energy reel"),  # would normally pick fast_social_reel!
        OutputSettings(target_duration_sec=4.0, width=360, height=640),
        provider=HeuristicFallbackProvider(),
        db_path=db_path,
    )
    assert strat.direction.editing_style != "fast_social_reel"
    assert any("taste_lessons_applied:1" in r for r in strat.recipe_plan.applied_rules)


def test_telegram_studio_records_pattern_and_sends_rating_buttons(tmp_path: Path, monkeypatch) -> None:
    from contextlib import nullcontext
    import insta_agent.editor_agents as ea
    import insta_agent.notifier as nf

    vid = create_test_video(tmp_path / "tg_clip.mp4", width=480, height=854, fps=24.0, duration_sec=3.0)
    settings = Settings(
        output_dir=tmp_path / "out",
        db_path=tmp_path / "tg.db",
        telegram_bot_token="fake-token",
        telegram_chat_id="12345",
        gemini_api_key="",  # forces offline HeuristicFallbackProvider inside MasterOrchestrator
    )
    db = Database(settings.db_path)

    captured: dict = {"progress": [], "result": None, "rating_prompt": None}

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    # Select option 0 ("Multi-Agent AI Studio") in the Telegram style picker
    monkeypatch.setattr(ea, "telegram_polling_session", lambda *a, **kw: nullcontext())
    monkeypatch.setattr(ea, "request_telegram_creative_choice", lambda *a, **kw: ("pick", 0))
    monkeypatch.setattr(ea, "send_telegram_message", lambda *a, **kw: True)
    monkeypatch.setattr(nf, "send_studio_progress", lambda *a, **kw: captured["progress"].append(kw) or True)
    monkeypatch.setattr(nf, "send_studio_result", lambda *a, **kw: captured.update({"result": kw}) or True)
    monkeypatch.setattr(nf, "send_telegram_edit_rating_prompt", lambda *a, **kw: captured.update({"rating_prompt": kw}) or True)

    res = run_editor_pipeline(
        settings,
        db,
        media_paths=[vid],
        text_instructions=["Make a clean reel"],
        interactive_telegram=True,
        mock=False,
    )
    assert res["status"] == "EDITED", res
    assert res["engine"] == "multi_agent_studio"
    assert res["pattern_id"] > 0

    pats = db.get_recent_edit_patterns(limit=5)
    assert len(pats) == 1
    assert pats[0]["base_engine"] == "multi_agent_studio"
    assert pats[0]["id"] == res["pattern_id"]

    assert captured["result"] is not None
    assert captured["rating_prompt"] is not None
    assert captured["rating_prompt"]["pattern_id"] == res["pattern_id"]
    assert captured["rating_prompt"]["account"] == settings.account_key
