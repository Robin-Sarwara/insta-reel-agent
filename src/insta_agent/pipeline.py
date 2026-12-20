"""End-to-end Reel generation & publishing pipeline with SQLite state transitions."""

from __future__ import annotations

import json
import logging
import random
import shutil
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

from insta_agent.audio import (
    PILLAR_IG_AUDIO_QUERIES,
    PILLAR_IG_AUDIO_QUERIES_EN,
    extract_ig_audio_id_from_text,
    extract_song_family_key,
    extract_synced_lyrics_from_audio,
    prepare_custom_local_audio,
    resolve_audio_track_by_id,
    safe_audio_file_stem,
    select_audio_candidates,
    select_audio_track,
    slice_audio_preview_clip,
)
from insta_agent.config import PILLAR_CONFIG, Settings
from insta_agent.db import Database
from insta_agent.ideation import (
    build_custom_quote_candidate,
    format_caption,
    generate_ranked_candidates,
    generate_winning_quote,
    sanitize_hashtags,
)
from insta_agent.instagram import InstagramAPIError, InstagramClient
from insta_agent.models import (
    AudioLyricAnalysis,
    AudioTrack,
    CriticScore,
    Language,
    LyricCue,
    Pillar,
    QuoteCandidate,
    ReelTemplate,
    StylePreset,
)
from insta_agent.notifier import (
    BgMediaMode,
    request_telegram_bg_count_selection,
    request_telegram_bg_type_selection,
    request_telegram_category_selection,
    request_telegram_creative_choice,
    request_telegram_duration_selection,
    request_telegram_language_selection,
    request_telegram_lyrics_category_selection,
    request_telegram_music_mode_selection,
    request_telegram_quote_selection,
    request_telegram_reel_type_selection,
    request_telegram_song_selection,
    send_telegram_message,
    send_telegram_video,
    telegram_polling_session,
)
from insta_agent.renderer import REEL_DURATION_SEC, get_reel_duration_sec, render_reel_video, verify_mp4
from insta_agent.storage import R2Storage
from insta_agent.trends import build_daily_trend_brief
from insta_agent.visuals import acquire_visual_asset

logger = logging.getLogger(__name__)


def _upload_and_publish_reel(
    settings: Settings,
    db: Database,
    *,
    reel_id: int,
    video_path: Path,
    cover_path: Path | None,
    full_caption: str,
    use_trial: bool,
    audio_id: str | None,
    audio_source: str,
    use_native_ig_audio: bool,
) -> tuple[str, str, bool, str | None]:
    """Upload assets to R2, create & poll IG Reels container, publish, fetch permalink, and clean up R2."""
    storage = R2Storage(settings)
    uploaded = storage.upload_reel_assets(reel_id, video_path, cover_path)
    db.update_reel(reel_id, status="UPLOADED")

    ig_client = InstagramClient(settings, db=db)
    published_as_trial = use_trial
    try:
        container_kwargs = dict(
            video_url=uploaded["video_url"],
            cover_url=uploaded.get("cover_url"),
            caption=full_caption,
            audio_id=audio_id if use_native_ig_audio else None,
            audio_volume=100 if use_native_ig_audio else 0,
            video_volume=0 if use_native_ig_audio else 100,
            graduation_strategy=settings.trial_graduation_strategy,
        )
        try:
            container_id = ig_client.create_reel_container(is_trial=use_trial, **container_kwargs)
        except InstagramAPIError as trial_exc:
            err_lower = str(trial_exc).lower()
            if use_trial and any(k in err_lower for k in ("trial", "follower", "eligible", "permission")):
                logger.warning(
                    "Trial Reel rejected (%s); falling back to regular Reel publish.",
                    trial_exc,
                )
                published_as_trial = False
                db.update_reel(reel_id, is_trial=0)
                container_id = ig_client.create_reel_container(is_trial=False, **container_kwargs)
            else:
                raise

        db.update_reel(reel_id, ig_container_id=container_id)
        ig_client.poll_container_status(container_id)
        media_id = ig_client.publish_container(container_id)
        permalink = ig_client.get_media_permalink(media_id)
        db.update_reel(
            reel_id,
            status="PUBLISHED",
            ig_media_id=media_id,
            is_trial=1 if published_as_trial else 0,
        )
        if audio_source in {"ig_audio", "itunes", "deezer"} and audio_id:
            db.mark_audio_used(audio_id)
        return media_id, container_id, published_as_trial, permalink
    finally:
        ig_client.close()
        try:
            storage.delete_objects([uploaded.get("video_key", ""), uploaded.get("cover_key", "")])
        except Exception as cleanup_exc:
            logger.warning("R2 cleanup failed for reel %d: %s", reel_id, cleanup_exc)


def publish_existing_reel(
    settings: Settings,
    db: Database,
    reel_id: int,
    *,
    caption_body: str | None = None,
    hashtags: list[str] | None = None,
    is_trial: bool | None = None,
    force: bool = False,
) -> dict[str, object]:
    """Publish an already-rendered local Reel MP4 (keeping its chorus-synced audio track)."""
    row = db.get_reel(reel_id)
    if row is None:
        raise ValueError(f"Reel #{reel_id} not found in {settings.db_path}.")
    previous_status = str(row["status"])
    if previous_status == "PUBLISHED" and not force:
        raise ValueError(f"Reel #{reel_id} is already PUBLISHED (ig_media_id={row.get('ig_media_id')}). Pass force=True to republish.")

    raw_video = str(row.get("video_path") or "").strip()
    if not raw_video:
        raise FileNotFoundError(f"Reel #{reel_id} has no recorded video_path.")
    video_path = Path(raw_video)
    if not video_path.exists():
        raise FileNotFoundError(f"Reel #{reel_id} MP4 not found at {video_path}.")

    raw_cover = str(row.get("cover_path") or "").strip()
    cover_path = Path(raw_cover) if raw_cover else None

    pillar: Pillar = row["pillar"]  # type: ignore[assignment]
    language = settings.account_key
    existing_tags = json.loads(str(row.get("hashtags_json") or "[]"))

    if caption_body is not None or hashtags is not None:
        body = (caption_body if caption_body is not None else str(row.get("caption") or "")).strip()
        raw_tags = hashtags if hashtags is not None else [str(t) for t in existing_tags]
        clean_tags = sanitize_hashtags(raw_tags, pillar, language=language)
        db.update_reel(reel_id, caption=body, hashtags_json=json.dumps(clean_tags))
    else:
        body = str(row.get("caption") or "").strip()
        clean_tags = [str(t).strip().lstrip("#") for t in existing_tags if str(t).strip()][:5]

    tag_str = " ".join(f"#{t}" for t in clean_tags)
    full_caption = f"{body}\n\n{tag_str}".strip()
    use_trial = settings.enable_trial_reels if is_trial is None else is_trial
    mp4_info = verify_mp4(video_path, settings)

    try:
        # Preserve the already-rendered MP4 audio track (exact chorus slice) via video_volume=100
        media_id, container_id, published_as_trial, permalink = _upload_and_publish_reel(
            settings,
            db,
            reel_id=reel_id,
            video_path=video_path,
            cover_path=cover_path,
            full_caption=full_caption,
            use_trial=use_trial,
            audio_id=str(row["audio_id"]) if row.get("audio_id") else None,
            audio_source=str(row.get("audio_source") or ""),
            use_native_ig_audio=False,
        )
    except Exception as exc:
        db.update_reel(reel_id, status=previous_status, error_message=str(exc))
        send_telegram_message(settings, f"[FAILED] Publish existing Reel #{reel_id} ({pillar}): {exc}")
        raise

    meta_path = video_path.parent / "metadata.json"
    if meta_path.exists():
        try:
            meta_payload = json.loads(meta_path.read_text(encoding="utf-8"))
            meta_payload.update(
                {
                    "dry_run": False,
                    "is_trial": published_as_trial,
                    "ig_media_id": media_id,
                    "ig_container_id": container_id,
                    "permalink": permalink,
                    "caption": full_caption,
                    "hashtags": clean_tags,
                }
            )
            meta_path.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")
        except Exception as meta_exc:
            logger.warning("Failed to update metadata.json for reel %d: %s", reel_id, meta_exc)

    send_telegram_message(
        settings,
        f"Published existing Reel #{reel_id} ({pillar}, trial={published_as_trial})\n"
        f"IG Media ID: {media_id}\n{permalink or ''}".strip(),
    )
    return {
        "reel_id": reel_id,
        "account": settings.account_key,
        "status": "PUBLISHED",
        "is_trial": published_as_trial,
        "pillar": pillar,
        "ig_media_id": media_id,
        "ig_container_id": container_id,
        "permalink": permalink,
        "audio_id": row.get("audio_id"),
        "audio_title": row.get("audio_title"),
        "caption": full_caption,
        "hashtags": clean_tags,
        "video_path": str(video_path),
        "cover_path": str(cover_path) if cover_path else None,
        "mp4_info": mp4_info,
    }


def _cancelled_result(settings: Settings, language: Language, stage: str) -> dict[str, object]:
    """Return a structured early-exit result when the user cancels in Telegram."""
    return {
        "reel_id": None,
        "account": settings.account_key,
        "language": language,
        "status": "CANCELLED",
        "cancelled": True,
        "stage": stage,
    }


def _build_lyrics_seed_candidate(
    *,
    language: Language,
    lyrics_mood: Pillar | None,
    music_query: str | None,
    style_preset: StylePreset | None,
) -> tuple[QuoteCandidate, CriticScore]:
    """Create initial song-first QuoteCandidate & CriticScore tailored to `lyrics_mood` and `language`."""
    chosen_style_seed: StylePreset = style_preset or random.choice(
        ["poetic_serif", "golden_editorial", "whisper_minimal"]
    )
    pool_map = PILLAR_IG_AUDIO_QUERIES_EN if language == "en" else PILLAR_IG_AUDIO_QUERIES
    default_queries = pool_map.get(lyrics_mood or "lyrics", pool_map["lyrics"])
    seed_song = default_queries[0] if default_queries else ("sparks coldplay" if language == "en" else "zara sa kk")
    visual_tone = (
        PILLAR_CONFIG[lyrics_mood]["visual_tone"]
        if (lyrics_mood and lyrics_mood in PILLAR_CONFIG)
        else "Lush misty mountain waterfall and serene sunset valley clouds"
    )
    first_visual = visual_tone.split(",")[0].strip()
    mood_desc = f"{lyrics_mood} iconic soulful sung lyrics" if lyrics_mood else "iconic soulful sung lyrics"
    candidate = QuoteCandidate(
        pillar="lyrics",
        hook=(
            music_query
            or (
                f"iconic {lyrics_mood or 'soulful'} english lyrics"
                if language == "en"
                else f"soulful {lyrics_mood or 'iconic'} hindi song lyrics"
            )
        ),
        payoff="",
        visual_prompt=f"{visual_tone}, clean dark negative space, zero text",
        video_search_query=first_visual,
        music_search_query=seed_song,
        audio_mood=mood_desc,
        caption="Breathe in this melody ✨",
        hashtags=sanitize_hashtags([], "lyrics", language=language),
        style_preset=chosen_style_seed,
        template="lyric_sync",
    )
    critic_score = CriticScore(
        candidate_index=0,
        scroll_stop=9.2,
        anti_cliche=9.2,
        shareability=9.2,
        audio_visual_fit=9.4,
        overall_score=9.25,
        reasoning="Song-first synced lyrics Reel.",
        approved=True,
    )
    return candidate, critic_score


def _run_comic_story_from_drive_flow(
    settings: Settings,
    db: Database,
    *,
    dry_run: bool,
    use_trial: bool,
    timeout_sec: int,
    mock: bool,
) -> dict[str, object]:
    """Interactive `reel` -> `📖 Comic Story (Drive)` flow: pick Series/Standalone -> story -> part(s) -> render -> deliver/upload."""
    from insta_agent.comic_story import render_comic_story_part
    from insta_agent.drive_queue import (
        download_comic_story_part_dir,
        is_drive_available,
        list_comic_story_buckets,
        list_drive_children,
        pick_next_unedited_folder,
    )

    drive_ok, drive_err = is_drive_available(settings)
    if not drive_ok:
        msg = f"⚠️ Google Drive isn't available right now ({drive_err})."
        if settings.has_telegram and not mock:
            send_telegram_message(settings, msg)
        return {"status": "NO_MEDIA", "cancelled": False, "error": msg}

    edited_ids = db.get_edited_drive_folder_ids()
    buckets = list_comic_story_buckets(settings)
    if not buckets:
        msg = "📂 No folders found inside 'Comic Stories' yet."
        if settings.has_telegram and not mock:
            send_telegram_message(settings, msg)
        return {"status": "NO_MEDIA", "cancelled": False, "error": msg}

    # Step 1: Pick Series (Multi-Part) vs Standalone (1-Part)
    b_act, b_val = request_telegram_creative_choice(
        settings,
        question="📖 Which Comic Story type?",
        options=[f"📁 {b.name}" for b in buckets],
        default_index=0,
        timeout_sec=timeout_sec,
    )
    if b_act == "cancel":
        return _cancelled_result(settings, settings.account_key, "story_bucket")
    bucket = buckets[b_val] if (b_act in {"pick", "timeout"} and isinstance(b_val, int) and 0 <= b_val < len(buckets)) else buckets[0]

    # Step 2: Pick Story / Series folder inside bucket
    story_folders = sorted([x for x in list_drive_children(settings, bucket.id) if x.is_folder], key=lambda x: x.name.lower())
    if not story_folders:
        msg = f"📂 No stories inside '{bucket.name}' yet."
        if settings.has_telegram and not mock:
            send_telegram_message(settings, msg)
        return {"status": "NO_MEDIA", "cancelled": False, "error": msg}

    auto_story = pick_next_unedited_folder(story_folders, edited_ids) or story_folders[0]
    s_opts = [f"🎲 Next Unedited: {auto_story.name}"] + [
        (f"✅ {sf.name}" if sf.id in edited_ids else f"📖 {sf.name}")
        for sf in story_folders[:12]
    ]
    s_act, s_val = request_telegram_creative_choice(
        settings,
        question=f"Pick a story inside '{bucket.name}' (✅ = already rendered):",
        options=s_opts,
        default_index=0,
        timeout_sec=timeout_sec,
    )
    if s_act == "cancel":
        return _cancelled_result(settings, settings.account_key, "story_select")
    if s_act in {"pick", "timeout"} and isinstance(s_val, int) and 1 <= s_val <= len(story_folders[:12]):
        chosen_story = story_folders[s_val - 1]
    else:
        chosen_story = auto_story

    # Step 3: Check if this story contains Part subfolders (multi-part) or direct media (standalone)
    sub_items = list_drive_children(settings, chosen_story.id)
    part_dirs = sorted([x for x in sub_items if x.is_folder], key=lambda x: x.name.lower())
    targets_to_render: list[tuple[str, str]] = []  # (folder_id, label)

    if part_dirs:
        unedited_parts = [p for p in part_dirs if p.id not in edited_ids]
        next_part = unedited_parts[0] if unedited_parts else part_dirs[0]
        p_opts = [f"🎲 Next Unedited: {next_part.name}"] + [
            (f"✅ {pd.name}" if pd.id in edited_ids else f"🎬 {pd.name}")
            for pd in part_dirs[:10]
        ]
        if len(unedited_parts) > 1:
            p_opts.append(f"🚀 Render All Unedited ({len(unedited_parts)} parts)")
        p_act, p_val = request_telegram_creative_choice(
            settings,
            question=f"'{chosen_story.name}' — pick which part to render:",
            options=p_opts,
            default_index=0,
            timeout_sec=timeout_sec,
        )
        if p_act == "cancel":
            return _cancelled_result(settings, settings.account_key, "story_part")
        if p_act in {"pick", "timeout"} and isinstance(p_val, int):
            if p_val == 0:
                targets_to_render = [(next_part.id, f"{chosen_story.name} - {next_part.name}")]
            elif 1 <= p_val <= len(part_dirs[:10]):
                pd_sel = part_dirs[p_val - 1]
                targets_to_render = [(pd_sel.id, f"{chosen_story.name} - {pd_sel.name}")]
            elif len(unedited_parts) > 1 and p_val == len(p_opts) - 1:
                targets_to_render = [(pd_u.id, f"{chosen_story.name} - {pd_u.name}") for pd_u in unedited_parts]
        if not targets_to_render:
            targets_to_render = [(next_part.id, f"{chosen_story.name} - {next_part.name}")]
    else:
        targets_to_render = [(chosen_story.id, chosen_story.name)]

    rendered_results: list[dict[str, object]] = []
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    base_dir = settings.output_dir / f"comic_reel_{stamp}"

    for f_id, label in targets_to_render:
        safe_lbl = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in label).strip("_") or f_id
        part_src = base_dir / f"{safe_lbl}_src"
        part_work = base_dir / f"{safe_lbl}_work"
        out_mp4 = base_dir / f"{safe_lbl}.mp4"
        if settings.has_telegram and not mock:
            send_telegram_message(
                settings,
                f"☁️ Downloading '{label}' from Drive & syncing audio word-by-word (auto punch-in cuts enabled)...",
            )
        download_comic_story_part_dir(settings, f_id, part_src)
        res = render_comic_story_part(
            settings,
            part_dir=part_src,
            output_mp4=out_mp4,
            work_dir=part_work,
            fps=30,
            sync_subtitles=True,
        )
        res["story_label"] = label
        res["drive_folder_id"] = f_id
        try:
            db.record_drive_edit(
                folder_id=f_id,
                folder_name=label,
                category_name="Comic Stories",
                edit_style="comic_story",
                destination=("telegram" if dry_run else "instagram"),
                music_title="",
                video_path=str(out_mp4),
            )
        except Exception as exc_db:
            logger.warning("Failed to record comic story history: %s", exc_db)

        if not dry_run and settings.has_meta and settings.has_r2 and not mock:
            from insta_agent.upload_reel import run_upload_reel_pipeline

            up_res = run_upload_reel_pipeline(
                settings,
                db,
                video_path=out_mp4,
                user_note=f"Hindi Sci-Fi Comic Story Reel: {label}",
                interactive_telegram=True,
                is_trial=use_trial,
                dry_run=False,
                mock=False,
            )
            res["ig_upload_result"] = up_res
        elif settings.has_telegram and not mock:
            tg_cap = (
                f"📖 [COMIC STORY · {label}]\n"
                f"{res['duration_sec']}s · {res.get('word_cues_count', 0)} word-synced cues · {res['scenes_count']} dynamic shots"
            )
            res["telegram_delivered"] = send_telegram_video(settings, out_mp4, caption=tg_cap)
        rendered_results.append(res)

    return {
        "status": "DRY_RUN" if dry_run else "PUBLISHED",
        "reel_type": "story",
        "count": len(rendered_results),
        "stories": rendered_results,
        "video_path": rendered_results[-1]["video_path"] if rendered_results else "",
    }


def run_reel_pipeline(
    settings: Settings,
    db: Database,
    *,
    pillar: Pillar | None = None,
    style_preset: StylePreset | None = None,
    template: ReelTemplate | None = None,
    dry_run: bool = True,
    mock: bool = False,
    is_trial: bool | None = None,
    visual_provider: str | None = None,
    music_query: str | None = None,
    duration_sec: float | None = None,
    quote_language: Language | None = None,
    lyrics_mood: Pillar | None = None,
    interactive_telegram: bool | None = None,
    approval_timeout_sec: int | None = None,
    no_music: bool | None = None,
    bg_mode: BgMediaMode | None = None,
    bg_count: int | None = None,
) -> dict[str, object]:
    """Execute Trend -> (Language/Type/Category/Lyrics) -> Quote/Song -> Visual -> Render -> (Publish)."""
    language: Language = quote_language or settings.account_key
    use_trial = settings.enable_trial_reels if is_trial is None else is_trial
    use_picker = (
        (settings.require_telegram_approval if interactive_telegram is None else interactive_telegram)
        and settings.has_telegram
        and (not mock)
    )

    # 1. Fetch or build today's Trend Brief (populates trending IG audio + niche pulse)
    latest = db.get_latest_trend_brief()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if latest and latest[1].date == today and not mock:
        brief_id, trend_brief = latest
    else:
        brief_id, trend_brief = build_daily_trend_brief(settings, db, mock=mock)

    # 2. Interactive Telegram Pickers + Step 3 Song Selection (wrapped cleanly in polling session)
    is_lyrics_mode = pillar == "lyrics" or template == "lyric_sync"
    active_lyrics_mood: Pillar | None = lyrics_mood
    lyrics_search_override = ""
    direct_ig_audio_id = ""
    lyric_cues: list[LyricCue] | None = None
    candidate: QuoteCandidate
    critic_score: CriticScore
    chosen_pillar: Pillar
    temp_root = settings.output_dir / "_tmp"
    temp_root.mkdir(parents=True, exist_ok=True)
    audio_track: AudioTrack | None = None
    consecutive_timeouts = 0
    user_inactive = False

    def _quote_next_note(*, custom: bool = False) -> str:
        if user_inactive:
            return "⏱️ Continuing with smart defaults..."
        if use_picker and (bg_mode is None or bg_count is None or duration_sec is None):
            return "🎨 Choosing background & Reel length next..."
        if no_music is True:
            return "🔇 Rendering silent Reel (no music) for Telegram..."
        if dry_run and not (music_query or "").strip() and no_music is None:
            return "🔇 Asking if you want music added (Telegram Chat Only defaults to silent)..."
        if custom:
            return "Moving to song selection..."
        has_picker = settings.enable_catalog_music or (
            settings.enable_native_ig_audio
            and settings.has_meta
            and settings.meta_auth_mode == "facebook_login"
        )
        return (
            "🎧 Searching trending IG + Apple Music + Deezer songs & slicing previews for you to listen..."
            if has_picker
            else "🎬 Matching song & rendering your Reel..."
        )

    with ExitStack() as poll_stack:
        def _note_picker_action(act: str) -> None:
            nonlocal consecutive_timeouts, user_inactive
            if act == "timeout":
                consecutive_timeouts += 1
                if consecutive_timeouts >= 2 and not user_inactive:
                    user_inactive = True
                    send_telegram_message(
                        settings,
                        "⏱️ You seem inactive — auto-completing remaining steps with smart defaults!",
                    )
            else:
                consecutive_timeouts = 0

        if use_picker:
            poll_stack.enter_context(telegram_polling_session(settings))

        if use_picker:
            timeout = (
                approval_timeout_sec
                if approval_timeout_sec is not None
                else settings.telegram_approval_timeout_sec
            )
            cat_timeout = min(timeout, settings.telegram_category_timeout_sec)
            if quote_language is None:
                _lang_act, picked_lang = request_telegram_language_selection(
                    settings,
                    default_language=language,
                    timeout_sec=cat_timeout,
                )
                if _lang_act == "cancel":
                    return _cancelled_result(settings, language, "language")
                _note_picker_action(_lang_act)
                language = picked_lang

            selected_pillar = pillar
            if selected_pillar is None and not is_lyrics_mode and not user_inactive:
                _rt_act, picked_type = request_telegram_reel_type_selection(
                    settings,
                    language=language,
                    timeout_sec=cat_timeout,
                )
                if _rt_act == "cancel":
                    return _cancelled_result(settings, language, "reel_type")
                _note_picker_action(_rt_act)
                if picked_type == "story":
                    return _run_comic_story_from_drive_flow(
                        settings,
                        db,
                        dry_run=dry_run,
                        use_trial=use_trial,
                        timeout_sec=cat_timeout,
                        mock=mock,
                    )
                if picked_type == "lyrics":
                    is_lyrics_mode = True
                    selected_pillar = "lyrics"
            elif is_lyrics_mode and selected_pillar is None:
                selected_pillar = "lyrics"

            chosen_pair: tuple[QuoteCandidate, CriticScore] | None = None
            if not is_lyrics_mode and selected_pillar is None:
                if user_inactive:
                    selected_pillar = db.pick_weighted_pillar(
                        allowed_pillars=("motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal", "relatable", "sarcasm", "peace")
                    )
                else:
                    cat_action, cat_val = request_telegram_category_selection(
                        settings,
                        language=language,
                        timeout_sec=cat_timeout,
                    )
                    if cat_action == "cancel":
                        return _cancelled_result(settings, language, "category")
                    _note_picker_action(cat_action)
                    if cat_action == "custom" and isinstance(cat_val, str) and cat_val.strip():
                        custom_cand, custom_score = build_custom_quote_candidate(
                            settings,
                            db,
                            cat_val,
                            pillar=None,
                            language=language,
                            forced_style=style_preset,
                            mock=mock,
                        )
                        chosen_pair = (custom_cand, custom_score)
                        db.record_taste_feedback(custom_cand.pillar, custom_cand.hook, custom_cand.payoff, liked=True)
                        send_telegram_message(
                            settings,
                            f"✅ Custom quote ready [{custom_cand.pillar}]! {_quote_next_note(custom=True)}",
                        )
                    elif cat_val == "lyrics":
                        is_lyrics_mode = True
                        selected_pillar = "lyrics"
                    else:
                        selected_pillar = cat_val  # type: ignore[assignment]

            if is_lyrics_mode:
                chosen_pillar = "lyrics"
                if active_lyrics_mood is None and not (music_query or "").strip() and not user_inactive:
                    _lcat_act, picked_lmood = request_telegram_lyrics_category_selection(
                        settings,
                        language=language,
                        timeout_sec=cat_timeout,
                    )
                    if _lcat_act == "cancel":
                        return _cancelled_result(settings, language, "lyrics_category")
                    _note_picker_action(_lcat_act)
                    if _lcat_act == "search" and isinstance(picked_lmood, str) and picked_lmood.strip():
                        maybe_aid = extract_ig_audio_id_from_text(picked_lmood)
                        if maybe_aid:
                            direct_ig_audio_id = maybe_aid
                        else:
                            lyrics_search_override = picked_lmood.strip()
                    else:
                        active_lyrics_mood = picked_lmood  # type: ignore[assignment]
                candidate, critic_score = _build_lyrics_seed_candidate(
                    language=language,
                    lyrics_mood=active_lyrics_mood,
                    music_query=(music_query or lyrics_search_override or None),
                    style_preset=style_preset,
                )
            else:
                max_rounds = max(1, settings.telegram_approval_max_rounds)
                google_ctx: str | None = None
                excluded: list[tuple[str, str]] = []
                if chosen_pair is None and user_inactive:
                    auto_pillar = selected_pillar or db.pick_weighted_pillar(
                        allowed_pillars=("motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal", "relatable", "sarcasm", "peace")
                    )
                    chosen_pair = generate_winning_quote(
                        settings,
                        db,
                        pillar=auto_pillar,
                        trend_brief=trend_brief,
                        audio_track=None,
                        language=language,
                        forced_style=style_preset,
                        mock=mock,
                    )
                if chosen_pair is None:
                    for round_num in range(1, max_rounds + 1):
                        google_ctx, ranked = generate_ranked_candidates(
                            settings,
                            db,
                            pillar=selected_pillar,
                            trend_brief=trend_brief,
                            audio_track=None,
                            language=language,
                            forced_style=style_preset,
                            mock=mock,
                            num_candidates=10,
                            extra_excluded_quotes=excluded,
                            google_quotes_context=google_ctx,
                        )
                        action, picked_val = request_telegram_quote_selection(
                            settings,
                            selected_pillar or "mixed",
                            ranked,
                            round_num=round_num,
                            max_rounds=max_rounds,
                            timeout_sec=timeout,
                        )
                        if action == "cancel":
                            return _cancelled_result(settings, language, "quote")
                        if action == "more" and round_num < max_rounds:
                            _note_picker_action("pick")
                            for c, _s in ranked:
                                excluded.append((c.hook, c.payoff))
                                db.record_taste_feedback(c.pillar, c.hook, c.payoff, liked=False)
                            google_ctx = None
                            continue
                        _note_picker_action(action)
                        if action == "custom" and isinstance(picked_val, str) and picked_val.strip():
                            custom_cand, custom_score = build_custom_quote_candidate(
                                settings,
                                db,
                                picked_val,
                                pillar=selected_pillar,
                                language=language,
                                forced_style=style_preset,
                                mock=mock,
                            )
                            chosen_pair = (custom_cand, custom_score)
                            db.record_taste_feedback(custom_cand.pillar, custom_cand.hook, custom_cand.payoff, liked=True)
                            send_telegram_message(
                                settings,
                                f"✅ Custom quote ready [{custom_cand.pillar}]! {_quote_next_note(custom=True)}",
                            )
                            break
                        picked_idx = int(picked_val) if isinstance(picked_val, int) else 0
                        safe_idx = max(0, min(picked_idx, len(ranked) - 1))
                        chosen_pair = ranked[safe_idx]
                        if action == "pick":
                            picked_cand = chosen_pair[0]
                            db.record_taste_feedback(picked_cand.pillar, picked_cand.hook, picked_cand.payoff, liked=True)
                            send_telegram_message(
                                settings,
                                f"✅ Picked #{safe_idx + 1} [{picked_cand.pillar}]! {_quote_next_note(custom=False)}",
                            )
                        break
                assert chosen_pair is not None
                candidate, critic_score = chosen_pair
                chosen_pillar = candidate.pillar
        else:
            chosen_pillar = (
                "lyrics"
                if is_lyrics_mode
                else (
                    pillar
                    or db.pick_weighted_pillar(
                        allowed_pillars=("motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal", "relatable", "sarcasm", "peace")
                    )
                )
            )
            if chosen_pillar == "lyrics":
                is_lyrics_mode = True
                candidate, critic_score = _build_lyrics_seed_candidate(
                    language=language,
                    lyrics_mood=active_lyrics_mood,
                    music_query=music_query,
                    style_preset=style_preset,
                )
            else:
                candidate, critic_score = generate_winning_quote(
                    settings,
                    db,
                    pillar=chosen_pillar,
                    trend_brief=trend_brief,
                    audio_track=None,
                    language=language,
                    forced_style=style_preset,
                    mock=mock,
                )

        # 3. Select quote/category-matched trending IG audio (Top 5 for Lyrics mode, Top 3 for Quotes mode)
        chosen_template: ReelTemplate = template or candidate.template or ("lyric_sync" if is_lyrics_mode else "minimal_single")
        candidate.template = chosen_template
        if chosen_template == "lyric_sync":
            clip_count = 4
        elif chosen_template == "rapid_list":
            rapid_cnt = len([p for p in candidate.payoff.split("|") if p.strip()])
            clip_count = max(2, min(6, rapid_cnt or 4))
        elif chosen_template == "black_drop":
            clip_count = 2
        else:
            clip_count = 3
        lang_name = "English" if language == "en" else "Hindi"
        effective_music_query = (music_query or lyrics_search_override or "").strip()
        full_quote_for_audio = (
            (effective_music_query or f"Soulful {lang_name} {active_lyrics_mood or 'iconic'} song with clear sung lyrics")
            if is_lyrics_mode
            else f"{candidate.hook} {candidate.payoff}".strip()
        )
        reel_duration = (
            float(duration_sec)
            if duration_sec is not None
            else (
                get_reel_duration_sec(candidate.hook, candidate.payoff, template="lyric_sync")
                if chosen_template == "lyric_sync"
                else (
                    10.5
                    if clip_count >= 2
                    else get_reel_duration_sec(candidate.hook, candidate.payoff, template=chosen_template)
                )
            )
        )
        song_pick_count = 5 if is_lyrics_mode else 3
        lyrics_song_mood = active_lyrics_mood if is_lyrics_mode else None

        active_bg_mode: BgMediaMode | None = bg_mode
        if bg_count is not None:
            clip_count = max(1, min(6, int(bg_count)))
        user_set_duration = False

        if use_picker and not user_inactive:
            bg_timeout = min(
                approval_timeout_sec
                if approval_timeout_sec is not None
                else settings.telegram_category_timeout_sec,
                settings.telegram_category_timeout_sec,
                120,
            )
            if active_bg_mode is None and visual_provider is None and not user_inactive:
                _bgt_act, picked_bgt = request_telegram_bg_type_selection(
                    settings,
                    default_mode="video",
                    timeout_sec=bg_timeout,
                )
                if _bgt_act == "cancel":
                    return _cancelled_result(settings, language, "bg_type")
                _note_picker_action(_bgt_act)
                active_bg_mode = picked_bgt

            if bg_count is None and not user_inactive:
                def_cnt = max(2, clip_count) if active_bg_mode == "mix" else clip_count
                _bgc_act, picked_cnt = request_telegram_bg_count_selection(
                    settings,
                    bg_mode=active_bg_mode or "video",
                    default_count=def_cnt,
                    timeout_sec=bg_timeout,
                )
                if _bgc_act == "cancel":
                    return _cancelled_result(settings, language, "bg_count")
                _note_picker_action(_bgc_act)
                clip_count = max(1, min(6, int(picked_cnt)))

            if duration_sec is None and not user_inactive:
                _dur_act, picked_dur = request_telegram_duration_selection(
                    settings,
                    default_sec=reel_duration,
                    timeout_sec=bg_timeout,
                )
                if _dur_act == "cancel":
                    return _cancelled_result(settings, language, "duration")
                _note_picker_action(_dur_act)
                if picked_dur is not None:
                    reel_duration = float(picked_dur)
                    user_set_duration = True

        skip_music = False
        if not is_lyrics_mode:
            if no_music is True:
                skip_music = True
            elif dry_run and use_picker and (no_music is None) and (not effective_music_query):
                if user_inactive:
                    skip_music = True
                else:
                    mm_timeout = min(
                        approval_timeout_sec
                        if approval_timeout_sec is not None
                        else settings.telegram_category_timeout_sec,
                        settings.telegram_category_timeout_sec,
                    )
                    _mm_act, picked_mm = request_telegram_music_mode_selection(
                        settings,
                        default_choice="none",
                        timeout_sec=mm_timeout,
                    )
                    if _mm_act == "cancel":
                        return _cancelled_result(settings, language, "music_mode")
                    _note_picker_action(_mm_act)
                    skip_music = picked_mm == "none"

        if skip_music:
            audio_track = AudioTrack(
                audio_id="silent:none",
                source="synthetic",
                title="No Music (Silent — Add in IG App)",
                artist="",
                duration_ms=int(round(reel_duration * 1000)),
                mood_tags=[chosen_pillar, "silent"],
                local_path=None,
            )

        has_song_picker = settings.enable_catalog_music or (
            settings.enable_native_ig_audio
            and settings.has_meta
            and settings.meta_auth_mode == "facebook_login"
        )

        if (
            direct_ig_audio_id
            and use_picker
            and not mock
            and not skip_music
            and has_song_picker
        ):
            resolved = resolve_audio_track_by_id(
                settings,
                db,
                direct_ig_audio_id,
                chosen_pillar,
                quote_text=full_quote_for_audio,
                temp_dir=temp_root,
                target_duration_sec=reel_duration,
            )
            if resolved is not None:
                audio_track = resolved
                db.record_song_taste_feedback(
                    chosen_pillar,
                    audio_track.audio_id,
                    audio_track.title,
                    audio_track.artist,
                    audio_track.title,
                    liked=True,
                )
                send_telegram_message(
                    settings,
                    f"🎬 Using IG Song: {audio_track.title} (from {audio_track.start_sec:.1f}s) — building your synced lyrics Reel now!",
                )
            else:
                send_telegram_message(
                    settings,
                    "⚠️ Couldn't fetch stream for that Instagram audio link/ID. Showing trending picks instead...",
                )

        if (
            audio_track is None
            and use_picker
            and not user_inactive
            and not mock
            and has_song_picker
        ):
            audio_max_rounds = max(1, settings.telegram_audio_max_rounds)
            audio_timeout = min(
                approval_timeout_sec if approval_timeout_sec is not None else settings.telegram_audio_timeout_sec,
                settings.telegram_audio_timeout_sec,
            )
            seen_audio_ids: set[str] = set()
            seen_song_keys: set[str] = set()
            used_queries: list[str] = []
            active_override = effective_music_query
            round_num = 1
            search_hops = 0

            while round_num <= audio_max_rounds and search_hops <= 3:
                round_queries: list[str] = []
                cands = select_audio_candidates(
                    settings,
                    db,
                    chosen_pillar,
                    quote_text=full_quote_for_audio,
                    mood_hint=candidate.audio_mood,
                    music_search_query=candidate.music_search_query,
                    music_query_override=active_override,
                    language=language,
                    trend_brief=trend_brief,
                    temp_dir=temp_root,
                    mock=mock,
                    max_results=song_pick_count,
                    exclude_audio_ids=seen_audio_ids if not active_override else None,
                    exclude_queries=used_queries if not active_override else None,
                    exclude_song_keys=seen_song_keys if not active_override else None,
                    out_queries=round_queries,
                    target_duration_sec=reel_duration,
                    song_mood_pillar=lyrics_song_mood,
                )
                if not cands and active_override:
                    send_telegram_message(
                        settings,
                        f"⚠️ No downloadable song found for '{active_override}'. Showing trending picks instead...",
                    )
                    active_override = ""
                    continue
                if not cands:
                    break

                options: list[tuple[AudioTrack, AudioLyricAnalysis, Path | None]] = []
                for track, analysis in cands:
                    preview_path = None
                    if track.local_path:
                        preview_path = slice_audio_preview_clip(
                            Path(track.local_path),
                            temp_root / f"preview_{safe_audio_file_stem(track.audio_id)}_r{round_num}_s{search_hops}.mp3",
                            start_sec=track.start_sec,
                            duration_sec=reel_duration,
                            settings=settings,
                        )
                    options.append((track, analysis, preview_path))

                lyrics_header = (
                    f"🎵 Lyrics Category [{active_lyrics_mood or 'mixed'} · {lang_name}]"
                    if is_lyrics_mode
                    else ""
                )
                song_action, song_idx, custom_query = request_telegram_song_selection(
                    settings,
                    full_quote_for_audio,
                    chosen_pillar,
                    options,
                    round_num=round_num,
                    max_rounds=audio_max_rounds,
                    timeout_sec=audio_timeout,
                    search_label=active_override,
                    clip_duration_sec=reel_duration,
                    download_dir=temp_root,
                    initial_search_query=candidate.music_search_query,
                    header_context=lyrics_header,
                )
                if song_action == "cancel":
                    return _cancelled_result(settings, language, "song")
                if song_action == "audio_id" and custom_query.strip():
                    try:
                        aid_info = json.loads(custom_query)
                    except (ValueError, TypeError):
                        aid_info = {"audio_id": custom_query.strip(), "start_sec": -1}
                    try:
                        raw_start = float(aid_info.get("start_sec", -1))
                    except (ValueError, TypeError):
                        raw_start = -1.0
                    resolved = resolve_audio_track_by_id(
                        settings,
                        db,
                        str(aid_info.get("audio_id") or ""),
                        chosen_pillar,
                        quote_text=full_quote_for_audio,
                        temp_dir=temp_root,
                        target_duration_sec=reel_duration,
                        custom_start_sec=raw_start if raw_start >= 0 else None,
                        fallback_download_url=str(aid_info.get("preview_url") or ""),
                        fallback_title=str(aid_info.get("title") or ""),
                        fallback_artist=str(aid_info.get("artist") or ""),
                    )
                    if resolved is not None:
                        audio_track = resolved
                        db.record_song_taste_feedback(
                            chosen_pillar,
                            audio_track.audio_id,
                            audio_track.title,
                            audio_track.artist,
                            audio_track.title,
                            liked=True,
                        )
                        send_telegram_message(
                            settings,
                            f"🎬 Using Song: {audio_track.title} (from {audio_track.start_sec:.1f}s) — rendering your Reel now!",
                        )
                        break
                    send_telegram_message(
                        settings,
                        "⚠️ Couldn't fetch stream for that audio ID (it may be region/copyright locked). Pick another song or search below.",
                    )
                    search_hops += 1
                    continue
                if song_action == "local_audio" and custom_query.strip():
                    local_path = Path(custom_query.strip())
                    if local_path.exists():
                        audio_track = prepare_custom_local_audio(
                            settings,
                            local_path,
                            chosen_pillar,
                            quote_text=full_quote_for_audio,
                            target_duration_sec=reel_duration,
                        )
                        send_telegram_message(
                            settings,
                            f"🎬 Using uploaded audio (from {audio_track.start_sec:.1f}s) — rendering your Reel now!",
                        )
                        break
                if song_action == "more" and round_num < audio_max_rounds:
                    recorded_neg_keys: set[str] = set()
                    for tr, _an, _p in options:
                        skey = extract_song_family_key(tr.title, tr.artist)
                        if skey:
                            seen_song_keys.add(skey)
                        if skey and skey in recorded_neg_keys:
                            continue
                        if skey:
                            recorded_neg_keys.add(skey)
                        q_tag = active_override or (tr.mood_tags[0] if tr.mood_tags else "")
                        db.record_song_taste_feedback(
                            chosen_pillar,
                            tr.audio_id,
                            tr.title,
                            tr.artist,
                            q_tag,
                            liked=False,
                        )
                    seen_audio_ids.update(tr.audio_id for tr, _an, _p in options)
                    used_queries.extend(round_queries)
                    active_override = ""
                    round_num += 1
                    continue
                if song_action == "search" and custom_query.strip():
                    active_override = custom_query.strip()
                    search_hops += 1
                    continue

                safe_song_idx = max(0, min(song_idx, len(options) - 1))
                audio_track = options[safe_song_idx][0]
                if song_action == "pick":
                    for idx, (tr, _an, _p) in enumerate(options):
                        q_tag = active_override if (idx == safe_song_idx and active_override) else (tr.mood_tags[0] if tr.mood_tags else "")
                        db.record_song_taste_feedback(
                            chosen_pillar,
                            tr.audio_id,
                            tr.title,
                            tr.artist,
                            q_tag,
                            liked=(idx == safe_song_idx),
                        )
                    send_telegram_message(
                        settings,
                        f"🎬 Selected song: {audio_track.title} — rendering your Reel now!",
                    )
                break

    if audio_track is None:
        audio_track = select_audio_track(
            settings,
            db,
            chosen_pillar,
            quote_text=full_quote_for_audio,
            mood_hint=candidate.audio_mood,
            music_search_query=candidate.music_search_query,
            music_query_override=effective_music_query,
            language=language,
            trend_brief=trend_brief,
            temp_dir=temp_root,
            mock=mock,
            target_duration_sec=reel_duration,
            song_mood_pillar=lyrics_song_mood,
        )

    cue_texts: list[str] = []
    if is_lyrics_mode:
        track_dur_sec = audio_track.duration_ms / 1000.0 if audio_track.duration_ms else 0.0
        if (duration_sec is None and not user_set_duration) and track_dur_sec >= 8.0 and audio_track.source != "synthetic":
            avail = track_dur_sec - max(0.0, float(audio_track.start_sec or 0.0))
            if avail < reel_duration:
                if track_dur_sec >= reel_duration:
                    audio_track.start_sec = round(max(0.0, track_dur_sec - reel_duration), 2)
                else:
                    reel_duration = round(max(8.0, track_dur_sec), 2)
        lyrics_plan = extract_synced_lyrics_from_audio(
            settings,
            audio_track,
            start_sec=audio_track.start_sec,
            duration_sec=reel_duration,
            language=language,
            temp_dir=temp_root,
            mock=mock,
            mood_category=active_lyrics_mood,
        )
        lyric_cues = list(lyrics_plan.cues)
        cue_texts = [c.text for c in lyric_cues]
        candidate = QuoteCandidate(
            pillar="lyrics",
            hook=cue_texts[0] if cue_texts else audio_track.title,
            payoff=" | ".join(cue_texts[1:]) if len(cue_texts) > 1 else "",
            visual_prompt=f"9:16 aesthetic cinema ({lyrics_plan.visual_mood}), dark negative space, zero text",
            video_search_query=(lyrics_plan.video_search_queries[0] if lyrics_plan.video_search_queries else candidate.video_search_query),
            music_search_query=audio_track.title[:35],
            audio_mood=lyrics_plan.visual_mood or candidate.audio_mood or "soulful scenic lyrics",
            caption=lyrics_plan.caption,
            hashtags=sanitize_hashtags(lyrics_plan.hashtags, "lyrics", language=language),
            style_preset=candidate.style_preset,
            template=chosen_template,
        )
        if settings.has_telegram and not mock:
            cue_lines = "\n".join(f"• {c.start_sec:.1f}s–{c.end_sec:.1f}s: {c.text}" for c in lyric_cues)
            send_telegram_message(
                settings,
                f"🎵 Synced word-by-word lyrics for '{audio_track.title}':\n{cue_lines}\n\n🎬 Fetching music-matched aesthetic B-roll & rendering...",
            )

    reel_id = db.create_reel(
        candidate,
        audio_track,
        critic_score.overall_score,
        is_trial=use_trial,
        trend_brief_id=brief_id,
        status="IDEATED",
        has_voice=False,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    reel_dir = settings.output_dir / f"reel_{reel_id}_{language}_{chosen_pillar}_{stamp}"
    reel_dir.mkdir(parents=True, exist_ok=True)
    cover_path = reel_dir / "cover.png"
    video_path = reel_dir / f"reel_{reel_id}.mp4"
    meta_path = reel_dir / "metadata.json"

    try:
        # 4. Acquire multiple real moving HD B-roll clips (or fallback AI image) matched to quote/lyrics & music
        effective_provider = visual_provider or settings.visual_provider
        if chosen_template == "cinema_letterbox" and (
            active_bg_mode in {"image", "mix"}
            or effective_provider in {"cloudflare_flux", "gemini_image", "imagen"}
        ):
            chosen_template = "scenic_montage" if clip_count >= 2 else "minimal_single"
            candidate.template = chosen_template
        visual_orient = "landscape" if chosen_template == "cinema_letterbox" else "portrait"
        visual_pillar: Pillar = active_lyrics_mood if (is_lyrics_mode and active_lyrics_mood) else chosen_pillar
        visual_quote_text = " ".join(cue_texts) if (is_lyrics_mode and cue_texts) else full_quote_for_audio
        visual_asset = acquire_visual_asset(
            settings,
            prompt=candidate.visual_prompt,
            pillar=visual_pillar,
            style_preset=candidate.style_preset,
            out_dir=reel_dir,
            db=db,
            mock=mock,
            visual_provider_override=visual_provider,
            video_search_query=candidate.video_search_query,
            clip_count=clip_count,
            orientation=visual_orient,
            quote_text=visual_quote_text,
            audio_mood=(candidate.audio_mood if skip_music else f"{audio_track.title} ({candidate.audio_mood})"),
            bg_mode=active_bg_mode,
        )
        if chosen_template == "cinema_letterbox" and visual_asset.kind in {"image", "mix"}:
            chosen_template = "scenic_montage" if len(visual_asset.clip_paths) >= 2 else "minimal_single"
            candidate.template = chosen_template
        if visual_asset.clip_ids:
            db.record_reel_visual_clips(reel_id, visual_asset.clip_ids)

        # 5. Render 1080x1920 MP4 using chosen template + font preset + chorus-synced audio
        use_native_ig_audio = (
            (not dry_run)
            and (audio_track.source == "ig_audio")
            and (audio_track.start_sec <= 2.5)
            and (not is_lyrics_mode)
        )
        use_media_list = bool(visual_asset.clip_paths) and (
            visual_asset.kind in {"video", "mix"} or len(visual_asset.clip_paths) > 1
        )
        render_reel_video(
            settings,
            background_path=(visual_asset.path if (visual_asset.kind == "image" and not use_media_list) else None),
            background_video_path=(visual_asset.path if (visual_asset.kind == "video" and not visual_asset.clip_paths) else None),
            background_video_paths=(visual_asset.clip_paths if use_media_list else None),
            hook=candidate.hook,
            payoff=candidate.payoff,
            output_video_path=video_path,
            output_cover_path=cover_path,
            audio_path=(None if skip_music else (Path(audio_track.local_path) if audio_track.local_path else None)),
            use_silent_audio=(use_native_ig_audio or skip_music),
            audio_start_sec=audio_track.start_sec,
            duration_sec=reel_duration,
            style_preset=candidate.style_preset,
            template=chosen_template,
            language=language,
            work_dir=reel_dir / "_tmp",
            lyric_cues=lyric_cues,
            song_label=(audio_track.title if is_lyrics_mode else ""),
        )
        shutil.rmtree(reel_dir / "_tmp", ignore_errors=True)

        mp4_info = verify_mp4(video_path, settings)
        full_caption = format_caption(candidate)
        meta_payload = {
            "reel_id": reel_id,
            "account": settings.account_key,
            "language": language,
            "pillar": chosen_pillar,
            "lyrics_mood": active_lyrics_mood if is_lyrics_mode else None,
            "style_preset": candidate.style_preset,
            "template": chosen_template,
            "visual_kind": visual_asset.kind,
            "visual_source": visual_asset.source,
            "visual_clips": len(visual_asset.clip_paths),
            "bg_mode": active_bg_mode,
            "bg_count": clip_count,
            "visual_clip_ids": list(visual_asset.clip_ids),
            "video_search_query": candidate.video_search_query,
            "music_search_query": candidate.music_search_query,
            "hook": candidate.hook,
            "payoff": candidate.payoff,
            "caption": full_caption,
            "hashtags": candidate.hashtags,
            "audio": audio_track.model_dump(),
            "audio_start_sec": audio_track.start_sec,
            "audio_lyric_snippet": audio_track.lyric_snippet,
            "lyric_cues": ([c.model_dump() for c in lyric_cues] if lyric_cues else []),
            "has_voice": False,
            "voice_name": None,
            "voice_engine": None,
            "duration_sec": reel_duration,
            "critic_score": critic_score.model_dump(),
            "mp4_info": mp4_info,
            "dry_run": dry_run,
            "no_music": skip_music,
            "mock": mock,
        }
        meta_path.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")

        db.update_reel(
            reel_id,
            status="DRY_RUN" if dry_run else "RENDERED",
            video_path=str(video_path),
            cover_path=str(cover_path),
            voice_name=None,
            voice_engine=None,
        )

        if dry_run:
            if settings.has_telegram:
                dry_caption = f"[DRY-RUN #{reel_id} | {chosen_pillar} | {chosen_template} | {candidate.style_preset}]\n{candidate.hook}\n{candidate.payoff}".strip()
                if skip_music:
                    dry_caption += "\n\n🔇 Silent Reel (no music) — open Instagram & attach any official IG song directly in the app!"
                sent_ok = send_telegram_video(
                    settings,
                    video_path,
                    caption=dry_caption,
                )
                if not sent_ok:
                    logger.error("Failed to deliver dry-run Reel #%s to Telegram.", reel_id)
            return {
                "reel_id": reel_id,
                "account": settings.account_key,
                "language": language,
                "status": "DRY_RUN",
                "pillar": chosen_pillar,
                "style_preset": candidate.style_preset,
                "template": chosen_template,
                "visual_kind": visual_asset.kind,
                "visual_source": visual_asset.source,
                "bg_mode": active_bg_mode,
                "bg_count": clip_count,
                "duration_sec": reel_duration,
                "has_voice": False,
                "no_music": skip_music,
                "hook": candidate.hook,
                "payoff": candidate.payoff,
                "critic_score": critic_score.overall_score,
                "audio_source": audio_track.source,
                "audio_id": audio_track.audio_id,
                "audio_title": audio_track.title,
                "audio_artist": audio_track.artist,
                "audio_start_sec": audio_track.start_sec,
                "audio_lyric_snippet": audio_track.lyric_snippet,
                "audio_preview_link": audio_track.preview_link,
                "video_path": str(video_path),
                "cover_path": str(cover_path),
                "meta_path": str(meta_path),
                "mp4_info": mp4_info,
            }

        # 6. Ephemeral R2 Upload + Instagram Graph API Publish
        media_id, _container_id, published_as_trial, permalink = _upload_and_publish_reel(
            settings,
            db,
            reel_id=reel_id,
            video_path=video_path,
            cover_path=cover_path,
            full_caption=full_caption,
            use_trial=use_trial,
            audio_id=audio_track.audio_id,
            audio_source=audio_track.source,
            use_native_ig_audio=use_native_ig_audio,
        )

        send_telegram_message(
            settings,
            f"[{settings.account_key.upper()}] Published Reel #{reel_id} ({chosen_pillar}, trial={published_as_trial})\n"
            f"Quote: {candidate.hook}\n"
            f"Audio: {audio_track.title}\n"
            f"Link: {permalink or media_id}",
        )
        return {
            "reel_id": reel_id,
            "status": "PUBLISHED",
            "is_trial": published_as_trial,
            "pillar": chosen_pillar,
            "ig_media_id": media_id,
            "permalink": permalink,
            "audio_id": audio_track.audio_id,
            "audio_title": audio_track.title,
            "bg_mode": active_bg_mode,
            "bg_count": clip_count,
            "duration_sec": reel_duration,
            "video_path": str(video_path),
            "cover_path": str(cover_path),
            "mp4_info": mp4_info,
        }

    except Exception as exc:
        db.update_reel(reel_id, status="FAILED", error_message=str(exc))
        send_telegram_message(settings, f"[FAILED] Reel #{reel_id} ({chosen_pillar}): {exc}")
        raise
