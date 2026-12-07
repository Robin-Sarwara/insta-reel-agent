"""End-to-end Reel generation & publishing pipeline with SQLite state transitions."""

from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

from insta_agent.audio import (
    extract_song_family_key,
    prepare_custom_local_audio,
    resolve_audio_track_by_id,
    select_audio_candidates,
    select_audio_track,
    slice_audio_preview_clip,
)
from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.ideation import (
    build_custom_quote_candidate,
    format_caption,
    generate_ranked_candidates,
    generate_winning_quote,
    sanitize_hashtags,
)
from insta_agent.instagram import InstagramAPIError, InstagramClient
from insta_agent.models import AudioLyricAnalysis, AudioTrack, Pillar, ReelTemplate, StylePreset
from insta_agent.notifier import (
    request_telegram_category_selection,
    request_telegram_quote_selection,
    request_telegram_song_selection,
    send_telegram_message,
    send_telegram_video,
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
        if audio_source == "ig_audio" and audio_id:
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
    interactive_telegram: bool | None = None,
    approval_timeout_sec: int | None = None,
) -> dict[str, object]:
    """Execute Trend -> Quote Search -> Match IG Audio -> Visual -> Render -> (Publish)."""
    language = settings.account_key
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

    # 2. Telegram Category Picker FIRST (if interactive & not forced via --pillar) -> 10 Quotes Picker
    if use_picker:
        timeout = (
            approval_timeout_sec
            if approval_timeout_sec is not None
            else settings.telegram_approval_timeout_sec
        )
        selected_pillar = pillar
        chosen_pair = None
        if selected_pillar is None:
            cat_action, cat_val = request_telegram_category_selection(
                settings,
                timeout_sec=min(timeout, settings.telegram_category_timeout_sec),
            )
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
                    f"✅ Custom quote ready [{custom_cand.pillar}]! Moving to song selection...",
                )
            else:
                selected_pillar = cat_val  # type: ignore[assignment]

        max_rounds = max(1, settings.telegram_approval_max_rounds)
        google_ctx: str | None = None
        excluded: list[tuple[str, str]] = []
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
                if action == "more" and round_num < max_rounds:
                    for c, _s in ranked:
                        excluded.append((c.hook, c.payoff))
                        db.record_taste_feedback(c.pillar, c.hook, c.payoff, liked=False)
                    continue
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
                        f"✅ Custom quote ready [{custom_cand.pillar}]! Moving to song selection...",
                    )
                    break
                picked_idx = int(picked_val) if isinstance(picked_val, int) else 0
                safe_idx = max(0, min(picked_idx, len(ranked) - 1))
                chosen_pair = ranked[safe_idx]
                if action == "pick":
                    picked_cand = chosen_pair[0]
                    db.record_taste_feedback(picked_cand.pillar, picked_cand.hook, picked_cand.payoff, liked=True)
                    has_ig_song_picker = (
                        settings.enable_native_ig_audio
                        and settings.has_meta
                        and settings.meta_auth_mode == "facebook_login"
                    )
                    status_note = (
                        "🎧 Searching top trending IG songs & slicing 7s previews for you to listen..."
                        if has_ig_song_picker
                        else "🎬 Matching song & rendering your Reel..."
                    )
                    send_telegram_message(
                        settings,
                        f"✅ Picked #{safe_idx + 1} [{picked_cand.pillar}]! {status_note}",
                    )
                break
        assert chosen_pair is not None
        candidate, critic_score = chosen_pair
        chosen_pillar = candidate.pillar
    else:
        chosen_pillar = pillar or db.pick_weighted_pillar()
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

    # 3. Select quote-matched trending Instagram /ig_audio track (playable 3-clip Telegram picker when interactive)
    temp_root = settings.output_dir / "_tmp"
    temp_root.mkdir(parents=True, exist_ok=True)
    chosen_template: ReelTemplate = template or candidate.template or "minimal_single"
    candidate.template = chosen_template
    # Always use multiple changing HD B-roll cuts for every Reel (2 scenic cuts + 2.6s black hook for black_drop; 3 scenic cuts otherwise)
    clip_count = 2 if chosen_template == "black_drop" else 3
    full_quote_for_audio = f"{candidate.hook} {candidate.payoff}".strip()
    reel_duration = (
        float(duration_sec)
        if duration_sec is not None
        else (
            10.5
            if clip_count >= 2
            else get_reel_duration_sec(candidate.hook, candidate.payoff, template=chosen_template)
        )
    )
    audio_track: AudioTrack | None = None

    if (
        use_picker
        and not mock
        and settings.enable_native_ig_audio
        and settings.has_meta
        and settings.meta_auth_mode == "facebook_login"
    ):
        audio_max_rounds = max(1, settings.telegram_audio_max_rounds)
        audio_timeout = min(
            approval_timeout_sec if approval_timeout_sec is not None else settings.telegram_audio_timeout_sec,
            settings.telegram_audio_timeout_sec,
        )
        seen_audio_ids: set[str] = set()
        seen_song_keys: set[str] = set()
        used_queries: list[str] = []
        active_override = (music_query or "").strip()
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
                max_results=3,
                exclude_audio_ids=seen_audio_ids if not active_override else None,
                exclude_queries=used_queries if not active_override else None,
                exclude_song_keys=seen_song_keys if not active_override else None,
                out_queries=round_queries,
                target_duration_sec=reel_duration,
            )
            if not cands and active_override:
                send_telegram_message(
                    settings,
                    f"⚠️ No downloadable IG audio found for '{active_override}'. Showing trending picks instead...",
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
                        temp_root / f"preview_{track.audio_id}_r{round_num}_s{search_hops}.mp3",
                        start_sec=track.start_sec,
                        duration_sec=reel_duration,
                        settings=settings,
                    )
                options.append((track, analysis, preview_path))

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
            )
            if song_action == "audio_id" and custom_query.strip():
                try:
                    aid_info = json.loads(custom_query)
                except (ValueError, TypeError):
                    aid_info = {"audio_id": custom_query.strip(), "start_sec": -1}
                raw_start = float(aid_info.get("start_sec", -1))
                resolved = resolve_audio_track_by_id(
                    settings,
                    db,
                    str(aid_info.get("audio_id") or ""),
                    chosen_pillar,
                    quote_text=full_quote_for_audio,
                    temp_dir=temp_root,
                    target_duration_sec=reel_duration,
                    custom_start_sec=raw_start if raw_start >= 0 else None,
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
                        f"🎬 Using IG Song: {audio_track.title} (from {audio_track.start_sec:.1f}s) — rendering your Reel now!",
                    )
                    break
                send_telegram_message(
                    settings,
                    "⚠️ Couldn't fetch stream for that Instagram audio ID (it may be region/copyright locked). Pick another song or search below.",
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
            music_query_override=(music_query or ""),
            language=language,
            trend_brief=trend_brief,
            temp_dir=temp_root,
            mock=mock,
            target_duration_sec=reel_duration,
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
        # 4. Acquire multiple real moving HD B-roll clips (or fallback AI image) matched to quote
        visual_orient = "landscape" if chosen_template == "cinema_letterbox" else "portrait"
        visual_asset = acquire_visual_asset(
            settings,
            prompt=candidate.visual_prompt,
            pillar=chosen_pillar,
            style_preset=candidate.style_preset,
            out_dir=reel_dir,
            db=db,
            mock=mock,
            visual_provider_override=visual_provider,
            video_search_query=candidate.video_search_query,
            clip_count=clip_count,
            orientation=visual_orient,
            quote_text=full_quote_for_audio,
            audio_mood=f"{audio_track.title} ({candidate.audio_mood})",
        )
        if visual_asset.clip_ids:
            db.record_reel_visual_clips(reel_id, visual_asset.clip_ids)

        # 5. Render 1080x1920 MP4 using chosen template + font preset + chorus-synced audio
        use_native_ig_audio = (
            (not dry_run)
            and (audio_track.source == "ig_audio")
            and (audio_track.start_sec <= 2.5)
        )
        render_reel_video(
            settings,
            background_path=visual_asset.path if visual_asset.kind == "image" else None,
            background_video_path=visual_asset.path if visual_asset.kind == "video" else None,
            background_video_paths=visual_asset.clip_paths if visual_asset.kind == "video" else None,
            hook=candidate.hook,
            payoff=candidate.payoff,
            output_video_path=video_path,
            output_cover_path=cover_path,
            audio_path=Path(audio_track.local_path) if audio_track.local_path else None,
            use_silent_audio=use_native_ig_audio,
            audio_start_sec=audio_track.start_sec,
            duration_sec=reel_duration,
            style_preset=candidate.style_preset,
            template=chosen_template,
            language=language,
            work_dir=reel_dir / "_tmp",
        )
        shutil.rmtree(reel_dir / "_tmp", ignore_errors=True)

        mp4_info = verify_mp4(video_path, settings)
        full_caption = format_caption(candidate)
        meta_payload = {
            "reel_id": reel_id,
            "account": settings.account_key,
            "language": language,
            "pillar": chosen_pillar,
            "style_preset": candidate.style_preset,
            "template": chosen_template,
            "visual_kind": visual_asset.kind,
            "visual_source": visual_asset.source,
            "visual_clips": len(visual_asset.clip_paths),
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
            "has_voice": False,
            "voice_name": None,
            "voice_engine": None,
            "duration_sec": reel_duration,
            "critic_score": critic_score.model_dump(),
            "mp4_info": mp4_info,
            "dry_run": dry_run,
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
                send_telegram_video(
                    settings,
                    video_path,
                    caption=f"[DRY-RUN #{reel_id} | {chosen_pillar} | {chosen_template} | {candidate.style_preset}]\n{candidate.hook}\n{candidate.payoff}".strip(),
                )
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
                "has_voice": False,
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
            "video_path": str(video_path),
            "cover_path": str(cover_path),
            "mp4_info": mp4_info,
        }

    except Exception as exc:
        db.update_reel(reel_id, status="FAILED", error_message=str(exc))
        send_telegram_message(settings, f"[FAILED] Reel #{reel_id} ({chosen_pillar}): {exc}")
        raise
