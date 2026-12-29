"""End-to-end pipeline: raw script -> 2D HTML/CSS/SVG cartoon Reel MP4 (+ optional IG publish)."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.models import AudioTrack, QuoteCandidate
from insta_agent.notifier import send_telegram_message
from insta_agent.pipeline import _upload_and_publish_reel
from insta_agent.renderer import _extract_video_cover_frame
from insta_agent.story2d.director import plan_story2d_from_script
from insta_agent.story2d.renderer import build_stage_html, render_story2d_html_to_mp4
from insta_agent.story2d.tts_audio import build_story2d_master_audio

logger = logging.getLogger(__name__)


def _slugify(txt: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (txt or "story2d").strip().lower()).strip("_")[:48] or "story2d"


def _write_reel_info_md(out_path: Path, plan_dict: dict[str, Any], duration_sec: float) -> Path:
    tags = " ".join(f"#{str(t).lstrip('#')}" for t in (plan_dict.get("hashtags") or [])[:5])
    content = (
        f"# {plan_dict.get('title', '2D Story Reel')}\n\n"
        f"- **Runtime:** {duration_sec:.2f}s | **Resolution:** 1080x1920 @ 30fps | **Handle:** {plan_dict.get('handle')}\n"
        f"- **Cover Text:** {plan_dict.get('cover_text', '')}\n"
        f"- **BGM Mood:** {plan_dict.get('bgm_mood', 'comedy_quirky')}\n\n"
        f"## Caption\n"
        f"{plan_dict.get('caption', '')}\n"
        f"{tags}\n\n"
        f"## Pinned Comment\n"
        f"{plan_dict.get('pinned_comment', '')}\n"
    )
    out_path.write_text(content, encoding="utf-8")
    return out_path


def run_story2d_pipeline(
    settings: Settings,
    script_text: str,
    *,
    handle: str = "@realsarcastic3151",
    language: str = "hi",
    voice_gender: str = "male",
    voice_engine: str = "auto",
    bgm_mood: str = "auto",
    art_mode: str = "pro",
    narration_mode: str = "narrator",
    target_duration_sec: int = 45,
    fps: int = 30,
    output_dir: Path | None = None,
    publish: bool = False,
    account: str = "hi",
    mock: bool = False,
) -> dict[str, Any]:
    """Generate a complete 1080x1920 2D HTML/CSS/SVG cartoon Reel directly from a raw script."""
    plan = plan_story2d_from_script(
        settings,
        script_text,
        handle=handle,
        language=language,
        voice_gender=voice_gender,
        bgm_mood=bgm_mood,
        art_mode=art_mode,
        narration_mode=narration_mode,
        target_duration_sec=target_duration_sec,
        mock=mock,
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    slug = _slugify(plan.title)
    out_dir = output_dir or (settings.output_dir / f"story2d_{slug}_{stamp}")
    out_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = out_dir / "_audio"

    master_wav, total_dur, timed_scenes = build_story2d_master_audio(
        settings,
        plan,
        audio_dir,
        voice_engine=voice_engine,
        fps=fps,
        mock=mock,
    )

    storyboard = {
        **plan.model_dump(),
        "total_duration_sec": round(total_dur, 3),
        "fps": int(fps),
        "scenes": timed_scenes,
    }
    storyboard_path = out_dir / "storyboard.json"
    storyboard_path.write_text(json.dumps(storyboard, ensure_ascii=False, indent=2), encoding="utf-8")

    html_path = build_stage_html(
        handle=plan.handle,
        title=plan.title,
        fps=fps,
        total_duration_sec=total_dur,
        timed_scenes=timed_scenes,
        out_html_path=out_dir / "preview.html",
    )

    out_mp4 = out_dir / f"{slug}_reel.mp4"
    render_info = render_story2d_html_to_mp4(
        settings,
        html_path=html_path,
        audio_path=master_wav,
        out_mp4_path=out_mp4,
        timed_scenes=timed_scenes,
        total_duration_sec=total_dur,
        fps=fps,
    )
    reel_info_path = _write_reel_info_md(out_dir / "reel_info.md", storyboard, float(render_info["duration_sec"]))

    cover_png = out_dir / "cover.png"
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    _extract_video_cover_frame(ffmpeg_exe, out_mp4, cover_png)

    result: dict[str, Any] = {
        "status": "RENDERED",
        "title": plan.title,
        "handle": plan.handle,
        "language": plan.language,
        "bgm_mood": plan.bgm_mood,
        "caption": plan.caption,
        "hashtags": plan.hashtags,
        "pinned_comment": plan.pinned_comment,
        "html_path": str(html_path),
        "storyboard_path": str(storyboard_path),
        "reel_info_path": str(reel_info_path),
        "cover_path": str(cover_png),
        **render_info,
    }

    if publish:
        pub_info = publish_story2d_result_to_instagram(
            settings,
            result,
            channel=account,
            notify_telegram=True,
        )
        result.update(pub_info)
    return result


def publish_story2d_result_to_instagram(
    settings: Settings,
    result: dict[str, Any],
    *,
    channel: str = "realsarcastic",
    notify_telegram: bool = True,
) -> dict[str, Any]:
    """Publish an already-rendered Story2D Reel dict to RealSarcastic, Katha Noir, or Apex Editss IG."""
    from insta_agent.storage import R2Storage

    ch = str(channel or "realsarcastic").strip().lower()
    if ch in ("katha", "stories"):
        target_cfg = settings.for_edit_destination("stories")
        db_path = settings.destination_db_path("stories")
        r2_key = "stories"
        label = "Katha Noir"
    elif ch in ("apex", "machines"):
        target_cfg = settings.for_edit_destination("machines")
        db_path = settings.destination_db_path("machines")
        r2_key = "machines"
        label = "Apex Editss"
    elif ch == "en":
        target_cfg = settings.for_account("en")
        db_path = target_cfg.db_path
        r2_key = "en"
        label = "English Account"
    else:
        target_cfg = settings.for_account("hi")
        db_path = target_cfg.db_path
        r2_key = "hi"
        label = "RealSarcastic"

    if not target_cfg.has_meta:
        msg = f"Instagram credentials not configured for {label}."
        logger.warning(msg)
        return {"status": "ERROR", "error": msg, "channel": label}

    out_mp4 = Path(str(result.get("video_path") or ""))
    cover_png = Path(str(result.get("cover_path") or ""))
    if not out_mp4.exists():
        return {"status": "ERROR", "error": f"Rendered video missing: {out_mp4}", "channel": label}

    storage = R2Storage(settings) if settings.has_r2 else None
    if storage:
        try:
            storage.download_state_db(r2_key, db_path)
        except Exception as exc:
            logger.warning("R2 state pull skipped for %s: %s", r2_key, exc)

    db = Database(db_path)
    title = str(result.get("title") or "2D Story Reel")
    slug = _slugify(title)
    hashtags = list(result.get("hashtags") or [])[:5]
    tag_str = " ".join(f"#{str(t).lstrip('#')}" for t in hashtags)
    caption = str(result.get("caption") or "").strip()
    full_caption = f"{caption}\n\n{tag_str}".strip()
    bgm_mood = str(result.get("bgm_mood") or "comedy_quirky")

    cand = QuoteCandidate(
        pillar="sarcasm",
        hook=title[:100],
        payoff="",
        visual_prompt="story2d_html_svg",
        audio_mood=bgm_mood,
        mood="sarcasm",
        caption=caption,
        hashtags=hashtags,
    )
    audio_meta = AudioTrack(
        audio_id=f"story2d:{slug}",
        source="synthetic",
        title=f"Story2D + {bgm_mood}",
        duration_ms=int(round(float(result.get("duration_sec") or 30.0) * 1000)),
    )
    reel_id = db.create_reel(candidate=cand, audio=audio_meta, critic_score=9.2, is_trial=False, status="RENDERED")
    db.update_reel(reel_id, video_path=str(out_mp4), cover_path=str(cover_png))
    media_id, container_id, published_as_trial, permalink = _upload_and_publish_reel(
        target_cfg,
        db,
        reel_id=reel_id,
        video_path=out_mp4,
        cover_path=cover_png,
        full_caption=full_caption,
        use_trial=False,
        audio_id=None,
        audio_source="synthetic",
        use_native_ig_audio=False,
    )
    if storage:
        try:
            storage.upload_state_db(r2_key, db_path)
        except Exception as exc:
            logger.warning("R2 state push failed for %s: %s", r2_key, exc)

    if notify_telegram and settings.has_telegram:
        send_telegram_message(
            settings,
            f"✅ [PUBLISHED 2D Story Reel #{reel_id} → {label}]\nTitle: {title}\nLink: {permalink or f'Media ID {media_id}'}\n\n{full_caption}",
        )
    return {
        "status": "PUBLISHED",
        "channel": label,
        "reel_id": reel_id,
        "ig_media_id": media_id,
        "ig_container_id": container_id,
        "is_trial": published_as_trial,
        "permalink": permalink,
    }
