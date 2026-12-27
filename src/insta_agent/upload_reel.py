"""Direct Reel Upload Agent: watches a user-uploaded finished Reel, writes caption + tags & publishes to IG."""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from google import genai
from google.genai import types

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.ideation import sanitize_hashtags
from insta_agent.models import (
    AudioTrack,
    Pillar,
    QuoteCandidate,
    UploadedReelMetadata,
)
from insta_agent.notifier import (
    request_telegram_upload_caption_approval,
    request_telegram_upload_reel_intake,
    send_telegram_message,
    telegram_polling_session,
)
from insta_agent.pipeline import _upload_and_publish_reel
from insta_agent.pro_effects import build_video_analysis_proxy
from insta_agent.renderer import _extract_video_cover_frame, verify_mp4

logger = logging.getLogger(__name__)


def _probe_video_streams(ffmpeg_exe: str, path: Path) -> dict[str, object]:
    """Inspect video/audio codecs and geometry via FFmpeg stderr."""
    proc = subprocess.run([ffmpeg_exe, "-i", str(path)], capture_output=True, text=True, check=False)
    stderr = proc.stderr or ""
    v_codec = ""
    a_codec = ""
    width, height = 1080, 1920
    has_audio = False

    vm = re.search(r"Stream\s+#\d+:\d+.*?Video:\s*([a-zA-Z0-9_]+)", stderr)
    if vm:
        v_codec = vm.group(1).lower()
    sz_m = re.search(r"Stream\s+#\d+:\d+.*?Video:.*?\b(\d{2,5})x(\d{2,5})\b", stderr)
    if sz_m:
        width, height = int(sz_m.group(1)), int(sz_m.group(2))
    am = re.search(r"Stream\s+#\d+:\d+.*?Audio:\s*([a-zA-Z0-9_]+)", stderr)
    if am:
        has_audio = True
        a_codec = am.group(1).lower()

    dur = 0.0
    dm = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    if dm:
        dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))
    return {
        "video_codec": v_codec,
        "audio_codec": a_codec,
        "width": width,
        "height": height,
        "has_audio": has_audio,
        "duration_sec": round(dur, 2),
    }


def ensure_ig_compatible_mp4(ffmpeg_exe: str, src_video: Path, out_mp4: Path) -> Path:
    """Ensure uploaded Reel is IG-compatible H.264 + AAC MP4 without altering original visual colors."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    probe = _probe_video_streams(ffmpeg_exe, src_video)
    v_codec = str(probe["video_codec"])
    a_codec = str(probe["audio_codec"])
    has_audio = bool(probe["has_audio"])
    width = int(probe["width"])
    height = int(probe["height"])

    # Lossless remux if already MP4 H.264 + AAC (and within IG width limits)
    if (
        src_video.suffix.lower() == ".mp4"
        and v_codec == "h264"
        and has_audio
        and a_codec == "aac"
        and 0 < width <= 1920
        and 0 < height <= 1920
    ):
        proc = subprocess.run(
            [ffmpeg_exe, "-y", "-i", str(src_video), "-c", "copy", "-movflags", "+faststart", str(out_mp4)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 1000:
            return out_mp4

    # Clean high-quality transcode (zero filters applied — keeps colors/exposure untouched)
    if has_audio:
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            str(src_video),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-profile:v",
            "high",
            "-level:v",
            "4.0",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
    else:
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            str(src_video),
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-profile:v",
            "high",
            "-level:v",
            "4.0",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "44100",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not out_mp4.exists():
        raise RuntimeError(f"FFmpeg IG prepare failed ({proc.returncode}): {(proc.stderr or '')[-600:]}")
    return out_mp4


_EDIT_NICHE_KEYWORDS = (
    "ferrari", "lamborghini", "lambo", "bmw", "porsche", "mustang", "supra", "gtr", "nissan",
    "mclaren", "aston", "bugatti", "chiron", "audi", "koenigsegg", "supercar", "hypercar", "car edit",
    "caredit", "cars", "bike", "bikes", "superbike", "ducati", "panigale", "kawasaki", "ninja",
    "suv", "truck", "fighter jet", "yacht", "apex", "apex editss",
    "part_flash_glow", "portal_slide_reveal", "car_cutout_funk", "lyrical_car_edit",
    "split_panel_velocity", "stomp_title_strobe", "cinema_strip_hype", "viral_mashup",
    "spiderman", "spider-man", "batman", "ironman", "superhero",
)


_STORY_NICHE_KEYWORDS = (
    "katha noir", "kathanoir", "comic stor", "motion comic", "comic_story", "the last signal",
    "midnight station", "part 1", "part 2", "part 3", "hindi story", "kahani", "noir story",
    "thriller story", "sci-fi story",
)


def _is_story_niche_note(text: str) -> bool:
    low = (text or "").lower()
    return any(k in low for k in _STORY_NICHE_KEYWORDS)


def _is_edit_niche_note(text: str) -> bool:
    low = (text or "").lower()
    return any(k in low for k in _EDIT_NICHE_KEYWORDS) or _is_story_niche_note(low)


def _clean_niche_hashtags(raw_tags: Sequence[str], user_note: str = "") -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for t in raw_tags:
        tok = re.sub(r"[^a-z0-9]", "", str(t).strip().lstrip("#").lower())
        if len(tok) >= 3 and tok not in seen:
            seen.add(tok)
            cleaned.append(tok)
        if len(cleaned) >= 5:
            break
    if cleaned:
        return cleaned
    low = (user_note or "").lower()
    if _is_story_niche_note(low):
        return ["kathanoir", "hindistories", "motioncomic", "storytelling", "reels"]
    if any(k in low for k in ("bike", "kawasaki", "ducati", "yamaha", "superbike")):
        return ["superbikes", "bikeedit", "bikelife", "apexeditss", "viralreels"]
    if any(k in low for k in ("jet", "fighter", "f22", "f35", "rafale", "su57")):
        return ["fighterjets", "aviation", "jetedit", "apexeditss", "reels"]
    if "yacht" in low:
        return ["luxuryyacht", "superyacht", "yachtlife", "apexeditss", "reels"]
    if "truck" in low:
        return ["trucks", "truckedit", "beastmode", "apexeditss", "reels"]
    if "suv" in low:
        return ["luxurysuv", "caredits", "automotive", "apexeditss", "reels"]
    return ["supercars", "caredits", "hypercars", "apexeditss", "viralreels"]


class ReelCaptionAnalyzerAgent:
    """Watches a ready user-uploaded Reel video and crafts high-retention Instagram captions + hashtags."""

    @classmethod
    def _fallback_metadata(
        cls,
        settings: Settings,
        *,
        user_note: str = "",
        variant: int = 0,
    ) -> UploadedReelMetadata:
        lang = settings.account_key
        pillar: Pillar = "relatable"
        low = user_note.lower()
        for cand_pillar, kws in (
            ("peace", ("peace", "sukoon", "calm", "mountain", "nature")),
            ("travel", ("travel", "trip", "safar", "vibes")),
            ("love", ("love", "pyar", "ishq", "romantic")),
            ("motivational", ("motivat", "hustle", "grind", "success")),
            ("lyrics", ("song", "lyrics", "music", "gaana")),
        ):
            if any(k in low for k in kws):
                pillar = cand_pillar  # type: ignore[assignment]
                break

        if lang == "hi":
            captions = [
                "Har pal ki apni ek kahani hoti hai ✨ Save this if you felt it today.",
                "Shanti aur sukoon sabse badi jeet hai 🤍 Share with someone who needs this today.",
                "Dil ki baat bina shor ke ✨ Save this Reel for later.",
            ]
        else:
            captions = [
                "Some moments hit deeper when you actually slow down and feel them ✨ Save this for later.",
                "Quiet energy, real feelings. Send this to someone who gets it 🤍",
                "Right place, right moment ✨ Save this if it speaks to you.",
            ]
        if _is_edit_niche_note(user_note):
            subject = re.split(r"[|\n]", user_note.strip())[0].strip() or "Pure machine energy"
            if _is_story_niche_note(user_note):
                chosen_cap = (
                    f"{subject}\n"
                    "Wait till the final frame…\n\n"
                    "Follow @katha.noir79 for the next part."
                )
            else:
                chosen_cap = (
                    f"{subject}.\n"
                    "Turn the volume up and feel every frame.\n\n"
                    "Follow for daily insane edits."
                )
            return UploadedReelMetadata(
                detected_language="en",
                detected_pillar="motivational",
                hook_summary=subject[:80],
                caption=chosen_cap,
                hashtags=_clean_niche_hashtags([], user_note),
                visual_summary=("Motion comic story Reel." if _is_story_niche_note(user_note) else "High-energy 60fps vehicle edit."),
            )
        chosen_cap = captions[variant % len(captions)]
        if user_note.strip():
            chosen_cap = f"{user_note.strip()} ✨\n\nSave & share with someone who relates."
        tags = sanitize_hashtags([], pillar, language=lang)
        return UploadedReelMetadata(
            detected_language=lang,
            detected_pillar=pillar,
            hook_summary=user_note.strip()[:80] or "Uploaded Reel",
            caption=chosen_cap,
            hashtags=tags,
            visual_summary="User-uploaded Reel analyzed locally.",
        )

    @classmethod
    def analyze(
        cls,
        settings: Settings,
        *,
        video_path: Path,
        user_note: str = "",
        previous_captions: Sequence[str] = (),
        ffmpeg_exe: str,
        work_dir: Path,
        mock: bool = False,
    ) -> UploadedReelMetadata:
        """Watch uploaded Reel proxy with Gemini 2.5 Flash to generate caption + tags."""
        fallback = cls._fallback_metadata(settings, user_note=user_note, variant=len(previous_captions))
        if mock or not settings.has_gemini:
            return fallback

        proxy_path = work_dir / "_upload_analysis_proxy.mp4"
        proxy = build_video_analysis_proxy(ffmpeg_exe, video_path, proxy_path, max_duration_sec=120.0)
        if proxy is None or not proxy.exists():
            return fallback

        raw_bytes = proxy.read_bytes()
        prev_block = (
            f"\nDo NOT repeat these previously generated captions:\n- " + "\n- ".join(previous_captions)
            if previous_captions
            else ""
        )
        note_block = f"\nUser's extra note/hint: {user_note.strip()}" if user_note.strip() else ""
        prompt = f"""
You are a viral Instagram Reels Strategist & Copywriter.
Watch the entire attached MP4 video carefully — read any on-screen quotes/text, listen to the music/dialogue, and understand the visual mood & story.
Target IG account language preference: `{settings.account_key}` (`hi` accepts natural Hinglish/Hindi or poetic match if English text is on screen; `en` expects crisp natural English).
{note_block}{prev_block}

Produce `UploadedReelMetadata` JSON:
- `detected_language`: `"hi"` or `"en"`.
- `detected_pillar`: one of `motivational`, `emotional`, `heartbreak`, `nostalgia`, `travel`, `love`, `betrayal`, `relatable`, `sarcasm`, `peace`, `lyrics`.
- `visual_summary`: 1 concise sentence (MAX 20 words) summarizing what appears in the Reel.
- `hook_summary`: short 3–8 word summary of the Reel's core hook/vibe.
- `caption`: authentic, scroll-stopping 1–3 line Instagram Reels caption matched directly to the Reel + a soft natural save/share/follow CTA (no robotic fluff, no excessive emojis, do not put hashtags inside caption).
- `hashtags`: 5 targeted niche hashtags without `#` that maximize Instagram Reels discovery for this exact Reel (e.g. for car edits use supercar/car-edit tags, NOT quote/lyrics tags).
"""
        genai_client = genai.Client(api_key=settings.gemini_api_key)
        for model_name in dict.fromkeys(("gemini-2.5-flash", settings.gemini_text_model, settings.gemini_utility_model)):
            if not model_name:
                continue
            try:
                res = genai_client.models.generate_content(
                    model=model_name,
                    contents=[
                        types.Part.from_bytes(data=raw_bytes, mime_type="video/mp4"),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=UploadedReelMetadata,
                        temperature=0.55 if previous_captions else 0.35,
                        max_output_tokens=700,
                    ),
                )
                parsed = UploadedReelMetadata.model_validate_json(res.text)
                if not parsed.caption.strip():
                    continue
                if _is_edit_niche_note(f"{user_note} {parsed.visual_summary}"):
                    parsed.hashtags = _clean_niche_hashtags(parsed.hashtags, user_note)
                else:
                    parsed.hashtags = sanitize_hashtags(
                        parsed.hashtags,
                        parsed.detected_pillar,
                        language=parsed.detected_language,
                    )
                return parsed
            except Exception as exc:
                logger.warning("ReelCaptionAnalyzerAgent failed on %s: %s", model_name, exc)

        return fallback


def _parse_custom_caption_and_tags(
    raw_text: str,
    fallback_tags: Sequence[str],
    *,
    pillar: Pillar,
    language: str,
) -> tuple[str, list[str]]:
    """Split optional `#tags` out of a user-entered Telegram caption override."""
    found_tags = re.findall(r"#([A-Za-z0-9_]+)", raw_text)
    cleaned_body = re.sub(r"(?:^|\s)#[A-Za-z0-9_]+", "", raw_text).strip()
    if not cleaned_body:
        cleaned_body = raw_text.strip()
    tags = sanitize_hashtags(
        found_tags if found_tags else list(fallback_tags),
        pillar,
        language=language,  # type: ignore[arg-type]
    )
    return cleaned_body, tags


def run_upload_reel_pipeline(
    settings: Settings,
    db: Database,
    *,
    video_path: Path | None = None,
    user_note: str = "",
    interactive_telegram: bool | None = None,
    intake_timeout_sec: int = 600,
    is_trial: bool | None = None,
    dry_run: bool = False,
    mock: bool = False,
) -> dict[str, object]:
    """Collect user-uploaded Reel, read it with Gemini 2.5 Flash for best caption & tags, and publish to IG."""
    is_interactive = (settings.has_telegram if interactive_telegram is None else interactive_telegram) and not mock
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    work_root = settings.output_dir / f"upload_{settings.account_key}_{stamp}"
    work_root.mkdir(parents=True, exist_ok=True)
    tmp_dir = work_root / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    src_video = Path(video_path) if video_path is not None else None
    note_txt = user_note.strip()

    with ExitStack() as poll_stack:
        if is_interactive:
            poll_stack.enter_context(telegram_polling_session(settings))

        if src_video is None and is_interactive:
            act, bundle = request_telegram_upload_reel_intake(
                settings,
                work_dir=tmp_dir,
                timeout_sec=intake_timeout_sec,
            )
            if act in {"cancel", "timeout"}:
                shutil.rmtree(work_root, ignore_errors=True)
                return {
                    "status": "CANCELLED" if act == "cancel" else "TIMEOUT",
                    "cancelled": act == "cancel",
                    "stage": "upload_intake",
                }
            got_vid = bundle.get("video_path")
            src_video = Path(str(got_vid)) if got_vid else None
            got_note = str(bundle.get("user_note") or "").strip()
            if got_note:
                note_txt = f"{note_txt} | {got_note}".strip(" |")

        if src_video is None or not src_video.exists():
            shutil.rmtree(work_root, ignore_errors=True)
            return {"status": "NO_VIDEO", "cancelled": False, "error": "No Reel video file provided."}

        ffmpeg_exe = resolve_ffmpeg_exe(settings)
        ready_mp4 = work_root / "uploaded_reel_ready.mp4"
        cover_png = work_root / "cover.png"
        ensure_ig_compatible_mp4(ffmpeg_exe, src_video, ready_mp4)
        _extract_video_cover_frame(ffmpeg_exe, ready_mp4, cover_png)
        mp4_info = verify_mp4(ready_mp4, settings)
        dur_sec = float(mp4_info["duration_sec"])

        previous_captions: list[str] = []
        meta: UploadedReelMetadata | None = None
        chosen_caption = ""
        chosen_tags: list[str] = []

        max_rounds = 3 if is_interactive else 1
        for _ in range(max_rounds):
            meta = ReelCaptionAnalyzerAgent.analyze(
                settings,
                video_path=ready_mp4,
                user_note=note_txt,
                previous_captions=previous_captions,
                ffmpeg_exe=ffmpeg_exe,
                work_dir=tmp_dir,
                mock=mock,
            )
            chosen_caption = meta.caption.strip()
            if _is_edit_niche_note(f"{note_txt} {meta.visual_summary}"):
                chosen_tags = _clean_niche_hashtags(meta.hashtags, note_txt)
            else:
                chosen_tags = sanitize_hashtags(
                    meta.hashtags,
                    meta.detected_pillar,
                    language=meta.detected_language,
                )
            if not is_interactive:
                break

            ap_act, ap_val = request_telegram_upload_caption_approval(
                settings,
                caption=chosen_caption,
                hashtags=chosen_tags,
                visual_summary=meta.visual_summary,
                timeout_sec=min(180, settings.telegram_approval_timeout_sec),
            )
            if ap_act == "cancel":
                shutil.rmtree(work_root, ignore_errors=True)
                send_telegram_message(settings, "🛑 Reel upload cancelled.")
                return {"status": "CANCELLED", "cancelled": True, "stage": "caption_approval"}
            if ap_act == "reroll":
                previous_captions.append(chosen_caption)
                continue
            if ap_act == "custom":
                chosen_caption, chosen_tags = _parse_custom_caption_and_tags(
                    ap_val,
                    chosen_tags,
                    pillar=meta.detected_pillar,
                    language=meta.detected_language,
                )
            break

    shutil.rmtree(tmp_dir, ignore_errors=True)
    assert meta is not None

    use_trial = settings.enable_trial_reels if is_trial is None else is_trial
    candidate = QuoteCandidate(
        pillar=meta.detected_pillar,
        hook=meta.hook_summary or chosen_caption[:80],
        payoff="",
        visual_prompt=meta.visual_summary or "User uploaded video",
        audio_mood="uploaded",
        mood="uploaded",
        caption=chosen_caption,
        hashtags=chosen_tags,
    )
    audio = AudioTrack(
        audio_id="user_upload",
        source="local",
        title="User Uploaded Reel",
        duration_ms=int(round(dur_sec * 1000)),
    )
    reel_id = db.create_reel(
        candidate=candidate,
        audio=audio,
        critic_score=9.0,
        is_trial=use_trial,
        status="DRY_RUN" if dry_run else "RENDERED",
    )
    db.update_reel(reel_id, video_path=str(ready_mp4), cover_path=str(cover_png))

    tag_str = " ".join(f"#{t.lstrip('#')}" for t in chosen_tags)
    full_caption = f"{chosen_caption}\n\n{tag_str}".strip()

    if dry_run:
        return {
            "status": "DRY_RUN",
            "reel_id": reel_id,
            "account": settings.account_key,
            "video_path": str(ready_mp4),
            "cover_path": str(cover_png),
            "caption": chosen_caption,
            "hashtags": chosen_tags,
            "visual_summary": meta.visual_summary,
            "mp4_info": mp4_info,
        }

    media_id, container_id, published_as_trial, permalink = _upload_and_publish_reel(
        settings,
        db,
        reel_id=reel_id,
        video_path=ready_mp4,
        cover_path=cover_png,
        full_caption=full_caption,
        use_trial=use_trial,
        audio_id=None,
        audio_source="local",
        use_native_ig_audio=False,
    )
    if settings.has_telegram and not mock:
        send_telegram_message(
            settings,
            f"✅ [PUBLISHED Reel #{reel_id} | {settings.account_key.upper()}]\n"
            f"Mode: {'Trial Reel' if published_as_trial else 'Public Reel'}\n"
            f"Link: {permalink or f'Media ID {media_id}'}\n\n"
            f"{full_caption}",
        )

    return {
        "status": "PUBLISHED",
        "reel_id": reel_id,
        "account": settings.account_key,
        "ig_media_id": media_id,
        "ig_container_id": container_id,
        "is_trial": published_as_trial,
        "permalink": permalink,
        "caption": chosen_caption,
        "hashtags": chosen_tags,
        "visual_summary": meta.visual_summary,
        "video_path": str(ready_mp4),
        "cover_path": str(cover_png),
        "mp4_info": mp4_info,
    }
