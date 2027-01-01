"""Rich CLI entrypoint for the Autonomous Instagram Quote-Reel Agent."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Sequence

from rich.console import Console
from rich.table import Table

from insta_agent.config import STYLE_PRESETS, get_settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.drive_queue import (
    choose_next_auto_drive_job,
    choose_next_comic_story_item,
    download_comic_story_part_dir,
)
from insta_agent.editor_agents import VoiceInstructionAgent, run_editor_pipeline
from insta_agent.invideo_engine import is_invideo_ready, run_invideo_editor_pipeline, run_invideo_post_edit
from insta_agent.insights import run_insights_sync
from insta_agent.instagram import InstagramClient
from insta_agent.models import Pillar
from insta_agent.notifier import (
    delete_telegram_webhook,
    get_telegram_webhook_info,
    request_telegram_editor_intake,
    send_telegram_message,
    set_telegram_webhook,
    telegram_polling_session,
)
from insta_agent.pipeline import publish_existing_reel, run_reel_pipeline
from insta_agent.scheduler import start_daemon
from insta_agent.storage import R2Storage
from insta_agent.trends import build_daily_trend_brief
from insta_agent.upload_reel import run_upload_reel_pipeline

SLOT_PILLARS: dict[str, tuple[Pillar, ...]] = {
    "morning": ("motivational", "travel", "peace"),
    "afternoon": ("love", "nostalgia", "relatable", "sarcasm", "lyrics"),
    "night": ("emotional", "heartbreak", "betrayal"),
}

console = Console()


def _add_telegram_pick_args(subparser: argparse.ArgumentParser) -> None:
    subparser.add_argument(
        "--telegram-pick",
        action="store_true",
        help="Send 5 quotes to Telegram and wait for selection before rendering",
    )
    subparser.add_argument(
        "--no-telegram-pick",
        action="store_true",
        help="Skip interactive Telegram quote picker even if enabled in config",
    )
    subparser.add_argument(
        "--pick-timeout",
        type=int,
        default=None,
        help="Seconds to wait for Telegram quote selection (default 600)",
    )


def _resolve_telegram_pick(args: argparse.Namespace) -> bool | None:
    if getattr(args, "telegram_pick", False):
        return True
    if getattr(args, "no_telegram_pick", False):
        return False
    return None


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="insta-agent",
        description="Autonomous Trend-Driven Instagram Quote-Reel Publisher",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    sub = parser.add_subparsers(dest="command", required=True)

    p_dry = sub.add_parser("dry-run", help="Generate and render a Reel locally without publishing")
    p_dry.add_argument("--account", choices=["en", "hi"], default="en", help="Target IG account profile")
    p_dry.add_argument(
        "--pillar",
        choices=["motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal", "relatable", "sarcasm", "peace", "lyrics"],
        default=None,
    )
    p_dry.add_argument("--style", choices=list(STYLE_PRESETS.keys()), default=None)
    p_dry.add_argument(
        "--template",
        choices=["minimal_single", "scenic_montage", "black_drop", "cinema_letterbox", "rapid_list", "lyric_sync"],
        default=None,
        help="Override visual Reel layout template",
    )
    p_dry.add_argument(
        "--language",
        choices=["en", "hi"],
        default=None,
        help="Override quote/lyrics language (skips Telegram language prompt)",
    )
    p_dry.add_argument(
        "--lyrics-mood",
        choices=["heartbreak", "love", "peace", "motivational", "emotional", "travel", "nostalgia"],
        default=None,
        help="Override song mood category when generating Music Lyrics Reels",
    )
    p_dry.add_argument(
        "--music",
        default=None,
        help="Override Instagram /ig_audio search query (e.g. 'alfaaz', 'lofi')",
    )
    p_dry.add_argument(
        "--visual",
        choices=["cloudflare_flux", "pixabay_video", "coverr_video", "gemini_image", "pexels_video", "mix"],
        default=None,
        help="Override VISUAL_PROVIDER for this run",
    )
    p_dry.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Optional duration override in seconds (e.g. 6.8)",
    )
    p_dry.add_argument(
        "--bg-mode",
        choices=["video", "image", "mix"],
        default=None,
        help="Override background media type (video, image, or mix)",
    )
    p_dry.add_argument(
        "--bg-count",
        type=int,
        default=None,
        help="Override number of background images/videos (1-6)",
    )
    p_dry.add_argument("--mock", action="store_true", help="Run fully offline with procedural visuals & mock LLM")
    p_dry.add_argument(
        "--no-music",
        action="store_true",
        help="Render a silent Reel without music (add any official song in the Instagram app)",
    )
    _add_telegram_pick_args(p_dry)

    p_pub = sub.add_parser("publish", help="Generate, render, upload to R2, and publish to Instagram")
    p_pub.add_argument("--account", choices=["en", "hi"], default="en", help="Target IG account profile")
    p_pub.add_argument(
        "--pillar",
        choices=["motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal", "relatable", "sarcasm", "peace", "lyrics"],
        default=None,
    )
    p_pub.add_argument("--style", choices=list(STYLE_PRESETS.keys()), default=None)
    p_pub.add_argument(
        "--template",
        choices=["minimal_single", "scenic_montage", "black_drop", "cinema_letterbox", "rapid_list", "lyric_sync"],
        default=None,
        help="Override visual Reel layout template",
    )
    p_pub.add_argument(
        "--language",
        choices=["en", "hi"],
        default=None,
        help="Override quote/lyrics language (skips Telegram language prompt)",
    )
    p_pub.add_argument(
        "--lyrics-mood",
        choices=["heartbreak", "love", "peace", "motivational", "emotional", "travel", "nostalgia"],
        default=None,
        help="Override song mood category when generating Music Lyrics Reels",
    )
    p_pub.add_argument(
        "--music",
        default=None,
        help="Override Instagram /ig_audio search query (e.g. 'alfaaz', 'lofi')",
    )
    p_pub.add_argument(
        "--visual",
        choices=["cloudflare_flux", "pixabay_video", "coverr_video", "gemini_image", "pexels_video", "mix"],
        default=None,
        help="Override VISUAL_PROVIDER for this run",
    )
    p_pub.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Optional duration override in seconds (e.g. 12.0)",
    )
    p_pub.add_argument(
        "--bg-mode",
        choices=["video", "image", "mix"],
        default=None,
        help="Override background media type (video, image, or mix)",
    )
    p_pub.add_argument(
        "--bg-count",
        type=int,
        default=None,
        help="Override number of background images/videos (1-6)",
    )
    p_pub.add_argument("--no-trial", action="store_true", help="Publish directly to followers (skip Trial Reels)")
    _add_telegram_pick_args(p_pub)

    p_pub_id = sub.add_parser("publish-reel", help="Publish an already-rendered local Reel MP4 by DB ID")
    p_pub_id.add_argument("--account", choices=["en", "hi"], default="en", help="Target IG account profile")
    p_pub_id.add_argument("--reel-id", type=int, required=True, help="SQLite Reel ID to publish")
    p_pub_id.add_argument("--caption", default=None, help="Optional replacement caption body (without hashtags)")
    p_pub_id.add_argument(
        "--hashtags",
        default=None,
        help="Optional comma-separated replacement hashtags (without #; max 5)",
    )
    p_pub_id.add_argument("--no-trial", action="store_true", help="Publish directly to followers (skip Trial Reels)")
    p_pub_id.add_argument("--force", action="store_true", help="Republish even if DB status is already PUBLISHED")

    p_trends = sub.add_parser("trends", help="Run the Daily Trend Radar and save a TrendBrief")
    p_trends.add_argument("--account", choices=["en", "hi"], default="en")
    p_trends.add_argument("--mock", action="store_true", help="Generate offline mock TrendBrief")

    p_ins = sub.add_parser("insights", help="Sync Instagram Insights and rebalance pillar weights")
    p_ins.add_argument("--account", choices=["en", "hi"], default="en")
    p_ins.add_argument("--notify", action="store_true", help="Send weekly Insights summary via Telegram")

    p_tok = sub.add_parser("refresh-token", help="Check or refresh Meta access token")
    p_tok.add_argument("--account", choices=["en", "hi"], default="en")
    p_tok.add_argument("--notify", action="store_true", help="Send Telegram alert if token is expiring or invalid")

    p_slot = sub.add_parser("run-slot", help="Run a single mood-matched peak-hour Reel slot (for cron / CI)")
    p_slot.add_argument("--account", choices=["en", "hi"], default="hi")
    p_slot.add_argument("--slot", choices=["morning", "afternoon", "night"], required=True)
    p_slot.add_argument("--no-trial", action="store_true", help="Publish directly to followers (skip Trial Reels)")
    p_slot.add_argument("--dry-run", action="store_true", help="Render locally without publishing")
    p_slot.add_argument(
        "--language",
        choices=["en", "hi"],
        default=None,
        help="Override quote/lyrics language (skips Telegram language prompt)",
    )
    _add_telegram_pick_args(p_slot)

    p_sync = sub.add_parser("sync-state", help="Pull or push account SQLite state DB with Cloudflare R2")
    p_sync.add_argument("--account", choices=["en", "hi", "machines", "stories", "youtube"], default="hi")
    p_sync.add_argument("--direction", choices=["pull", "push"], required=True)

    p_tg = sub.add_parser("test-telegram", help="Send a test Telegram alert using configured BotFather credentials")
    p_tg.add_argument("--account", choices=["en", "hi"], default="hi")

    p_wh = sub.add_parser("setup-telegram-webhook", help="Register, inspect, or remove the on-demand Telegram webhook")
    p_wh.add_argument("--account", choices=["en", "hi"], default="hi")
    p_wh.add_argument("--url", default="", help="Webhook URL (falls back to TELEGRAM_WEBHOOK_URL)")
    p_wh.add_argument("--secret", default="", help="Webhook secret token (falls back to TELEGRAM_WEBHOOK_SECRET)")
    p_wh.add_argument("--status", action="store_true", help="Show current Telegram webhook status")
    p_wh.add_argument("--delete", action="store_true", help="Delete the active Telegram webhook")

    p_rwh = sub.add_parser("restore-webhook", help="Restore configured Telegram webhook after polling")
    p_rwh.add_argument("--account", choices=["en", "hi"], default="hi")

    p_stat = sub.add_parser("status", help="Show recent Reels, pillar weights, and environment readiness")
    p_stat.add_argument("--account", choices=["en", "hi"], default="en")

    p_pats = sub.add_parser(
        "edit-patterns",
        help="Inspect stored Smart Vision skill-combo & timeline choreography patterns",
    )
    p_pats.add_argument("--account", choices=["machines", "hi", "en", "stories"], default="machines")
    p_pats.add_argument("--limit", type=int, default=20)

    p_rate = sub.add_parser(
        "record-edit-rating",
        help="Record a human rating and/or written review for a Smart Vision edit pattern & train taste rules",
    )
    p_rate.add_argument("--account", choices=["machines", "hi", "en", "stories"], default="machines")
    p_rate.add_argument("--pattern-id", type=int, required=True)
    p_rate.add_argument("--rating", choices=["", "excellent", "good", "average", "worst"], default="")
    p_rate.add_argument("--review", default="")
    p_rate.add_argument("--mock", action="store_true")
    p_rate.add_argument("--no-telegram", action="store_true")

    p_mrate = sub.add_parser(
        "record-music-rating",
        help="Record a BG music rating, block scope, review, or suggested better song & train RealSarcastic taste rules",
    )
    p_mrate.add_argument("--account", choices=["hi", "en"], default="hi")
    p_mrate.add_argument("--feedback-id", type=int, required=True)
    p_mrate.add_argument("--rating", choices=["", "excellent", "good", "average", "worst", "block_all"], default="")
    p_mrate.add_argument("--review", default="")
    p_mrate.add_argument("--suggested-song", default="")
    p_mrate.add_argument("--mock", action="store_true")
    p_mrate.add_argument("--no-telegram", action="store_true")

    p_daemon = sub.add_parser(
        "daemon",
        help="Start the 24/7 autonomous scheduler (3 Reels/day peak-hour mood-matched per account)",
    )
    p_daemon.add_argument("--account", choices=["en", "hi", "both"], default="both")
    p_daemon.add_argument("--dry-run", action="store_true", help="Run scheduled jobs in local dry-run mode")

    p_edit = sub.add_parser(
        "edit",
        help="Run the multi-agent AI Video/Reel Editor (Telegram intake or local media + voice/text)",
    )
    p_edit.add_argument("--account", choices=["en", "hi"], default="hi")
    p_edit.add_argument("--media", action="append", default=None, help="Path to input video or image (repeatable)")
    p_edit.add_argument("--voice", action="append", default=None, help="Path to voice instruction audio (repeatable)")
    p_edit.add_argument("--music-file", action="append", default=None, help="Path to custom music track (repeatable)")
    p_edit.add_argument("--song", default="", help="Song name to search automatically via iTunes/Deezer when no --music-file is provided")
    p_edit.add_argument("--music-duration", type=float, default=None, help="Pick the best N-second clip from the music track (e.g. 15)")
    p_edit.add_argument("--sfx-file", action="append", default=None, help="Path to optional SFX audio file for invideo mode (repeatable)")
    p_edit.add_argument("--captions", action="store_true", help="Add word-by-word captions/lyrics using Gemini/MMS-300M")
    p_edit.add_argument("--captions-mode", choices=["auto", "speech", "lyrics"], default="auto", help="Caption extraction mode")
    p_edit.add_argument("--edit-url", default="", help="Existing invideo edit URL for post-edit music swap / captions")
    p_edit.add_argument("--no-resync", action="store_true", help="Keep original cut timings when swapping music on --edit-url")
    p_edit.add_argument("--prompt", default="", help="Text edit instructions")
    p_edit.add_argument(
        "--viral-style",
        choices=[
            "auto_best",
            "viral_mashup",
            "car_cutout_funk",
            "split_panel_velocity",
            "stomp_title_strobe",
            "cinema_strip_hype",
            "soft_cinema_slowmo",
            "part_flash_glow",
            "lyrical_car_edit",
            "portal_slide_reveal",
        ],
        default=None,
        help="Render directly with the 60fps Viral VFX Engine (or auto_best to let AI pick the best style!)",
    )
    p_edit.add_argument("--source", choices=["auto", "drive", "manual"], default="auto", help="Media source: Google Drive Queue, manual upload, or ask via Telegram")
    p_edit.add_argument("--drive-category", default="", help="Drive category folder name (e.g. Cars, Bikes)")
    p_edit.add_argument("--drive-folder", default="", help="Drive subject subfolder ID to render directly")
    p_edit.add_argument("--destination", choices=["auto", "telegram", "machines", "quotes"], default="auto", help="Destination for finished edit")
    p_edit.add_argument("--engine", choices=["auto", "ffmpeg", "invideo"], default=None, help="Editor backend engine (defaults to EDITOR_ENGINE / invideo with automatic ffmpeg fallback)")
    p_edit.add_argument("--target-duration", type=float, default=20.0, help="Target Reel length in seconds for invideo mode")
    p_edit.add_argument("--title", default="", help="Project title for invideo mode")
    p_edit.add_argument("--mock", action="store_true", help="Run editor offline with heuristic/mock subagents")
    p_edit.add_argument("--no-telegram", action="store_true", help="Disable Telegram intake/notifications")
    p_edit.add_argument("--timeout", type=int, default=600, help="Telegram intake timeout in seconds")

    p_up = sub.add_parser(
        "upload-reel",
        help="Accept a finished Reel video, watch it for best caption & tags, and publish to Instagram",
    )
    p_up.add_argument("--account", choices=["en", "hi"], default="hi")
    p_up.add_argument("--video", default=None, help="Optional local MP4/MOV video path")
    p_up.add_argument("--note", default="", help="Optional topic or caption hint")
    p_up.add_argument("--no-trial", action="store_true", help="Publish straight to Reels feed instead of Trial")
    p_up.add_argument("--dry-run", action="store_true", help="Skip R2 upload and IG publish")
    p_up.add_argument("--mock", action="store_true", help="Use offline mock caption analyzer")
    p_up.add_argument("--no-telegram", action="store_true", help="Disable Telegram intake/approval")
    p_up.add_argument("--timeout", type=int, default=600, help="Telegram upload timeout in seconds")

    p_auto = sub.add_parser(
        "auto-edit-publish",
        help="Autonomously pick an unedited Drive folder (Cars/Bikes) + non-repeating crazy edit style and publish to Machines (Apex Editss) IG",
    )
    p_auto.add_argument("--account", choices=["machines"], default="machines")
    p_auto.add_argument("--category", default="", help="Optional Drive category override (e.g. Cars, Bikes)")
    p_auto.add_argument("--folder-id", default="", help="Optional Drive subject subfolder ID override")
    p_auto.add_argument("--style", default="", help="Optional viral edit style override")
    p_auto.add_argument("--dry-run", action="store_true", help="Render locally and skip Instagram upload")
    p_auto.add_argument("--mock", action="store_true", help="Run offline with mock analysis")
    p_auto.add_argument("--no-telegram", action="store_true", help="Disable Telegram alerts")

    p_story = sub.add_parser(
        "auto-story-publish",
        help="Upload today's ready Comic Stories/YYYY-MM-DD Reel to Katha Noir IG (or legacy --part-id render)",
    )
    p_story.add_argument("--date", default="", help="Optional YYYY-MM-DD date folder override (defaults to today in TIMEZONE)")
    p_story.add_argument("--file", default="", help="Optional video filename override inside the date folder")
    p_story.add_argument("--part-id", default="", help="Optional legacy Drive part folder ID override")
    p_story.add_argument("--dry-run", action="store_true", help="Download/prepare locally and skip Instagram upload")
    p_story.add_argument("--no-sync", action="store_true", help="Skip MMS-300M forced alignment subtitle sync (legacy mode)")
    p_story.add_argument("--no-telegram", action="store_true", help="Disable Telegram alerts")
    p_story.add_argument("--force", action="store_true", help="Allow re-uploading an already recorded Drive file ID")
    p_story.add_argument("--mock", action="store_true", help="Use offline mock caption fallback if doc missing")

    p_hdr = sub.add_parser(
        "auto-drive-reel",
        help="Autonomously upload today's hindiquotes/YYYY-MM-DD Drive Reel with mood-matched music (zero Telegram questions)",
    )
    p_hdr.add_argument("--account", choices=["hi", "en"], default="hi")
    p_hdr.add_argument("--date", default="", help="Optional YYYY-MM-DD date folder override (defaults to today in TIMEZONE)")
    p_hdr.add_argument("--slot", type=int, default=None, help="Optional 1-based slot index (1..4) for idempotent scheduled posts")
    p_hdr.add_argument("--file", default="", help="Optional filename override (e.g. reel-1.mp4)")
    p_hdr.add_argument("--no-trial", action="store_true", help="Publish straight to Reels feed instead of Trial")
    p_hdr.add_argument("--dry-run", action="store_true", help="Download + mix music locally without publishing to Instagram")
    p_hdr.add_argument("--mock", action="store_true", help="Use offline mock mood/audio selection")
    p_hdr.add_argument("--no-telegram", action="store_true", help="Disable upload notification message")
    p_hdr.add_argument("--force", action="store_true", help="Allow re-rendering/re-posting an already recorded Drive file ID")

    p_2dr = sub.add_parser(
        "auto-2d-drive-reel",
        help="Autonomously upload the next unuploaded 2D animated Reel from Drive `2d story content/` (preserves original audio)",
    )
    p_2dr.add_argument("--account", choices=["hi", "en"], default="hi")
    p_2dr.add_argument("--bucket", choices=["sarcastic", "emotional"], default="sarcastic")
    p_2dr.add_argument("--folder", default="", help="Optional subfolder name override")
    p_2dr.add_argument("--no-trial", action="store_true", help="Publish straight to Reels feed instead of Trial")
    p_2dr.add_argument("--dry-run", action="store_true", help="Download/verify locally without publishing to Instagram")
    p_2dr.add_argument("--mock", action="store_true")
    p_2dr.add_argument("--no-telegram", action="store_true")
    p_2dr.add_argument("--force", action="store_true", help="Allow re-posting an already uploaded 2D Reel folder")
    p_2dr.add_argument("--fallback-quote", action="store_true", help="Fall back to a daily hindiquotes Quote Reel if bucket is empty")

    p_edu = sub.add_parser(
        "auto-edu-drive-reel",
        help="Autonomously upload the next round-robin Education Reel from Drive `education reels/` (preserves original audio)",
    )
    p_edu.add_argument("--account", default="machines", help="Target DB/account destination (default: machines)")
    p_edu.add_argument("--category", default="", help="Optional category folder override (e.g. tech, science)")
    p_edu.add_argument("--folder", default="", help="Optional reel subfolder override")
    p_edu.add_argument("--no-trial", action="store_true", help="Publish straight to Reels feed instead of Trial")
    p_edu.add_argument("--dry-run", action="store_true", help="Download/verify locally without publishing to Instagram")
    p_edu.add_argument("--mock", action="store_true")
    p_edu.add_argument("--no-telegram", action="store_true")
    p_edu.add_argument("--force", action="store_true", help="Allow re-posting an already uploaded Education Reel folder")

    p_kbio = sub.add_parser(
        "auto-katha-bio-reel",
        help="Autonomously upload the next unuploaded Katha Noir biography or documentary from Drive `Real Stories/` (preserves original audio)",
    )
    p_kbio.add_argument(
        "--type",
        choices=["biography", "documentary"],
        default="biography",
        help="Content subfolder under Real Stories/ to pull from (default: biography)",
    )
    p_kbio.add_argument("--folder", default="", help="Optional person/topic folder override (e.g. Pankaj-Tripathi)")
    p_kbio.add_argument("--no-trial", action="store_true", help="Publish straight to Reels feed instead of Trial")
    p_kbio.add_argument("--dry-run", action="store_true", help="Download/verify locally without publishing to Instagram")
    p_kbio.add_argument("--mock", action="store_true")
    p_kbio.add_argument("--no-telegram", action="store_true")
    p_kbio.add_argument("--force", action="store_true", help="Allow re-posting an already uploaded biography/documentary folder")

    p_skill = sub.add_parser(
        "skill-edit",
        help="Run the modular Phase 1 editing skill engine (selective Gemini planner + executor + validator)",
    )
    p_skill.add_argument("--input", required=True, help="Input video path")
    p_skill.add_argument("--prompt", default="Beat-sync edit with colour grade and QC pass", help="Edit request prompt")
    p_skill.add_argument("--skills", default="", help="Optional comma-separated skill slugs")
    p_skill.add_argument("--output-dir", default="", help="Output folder path")
    p_skill.add_argument("--duration", type=float, default=8.0, help="Target duration in seconds")
    p_skill.add_argument("--title", default="", help="Optional title text")
    p_skill.add_argument("--caption", default="", help="Optional caption text")
    p_skill.add_argument("--mock", action="store_true", help="Use deterministic offline planner")

    p_studio = sub.add_parser(
        "studio",
        help="Run or inspect the Multi-Agent AI Video Editing Studio pipeline",
    )
    studio_sub = p_studio.add_subparsers(dest="studio_command", required=True)

    p_st_run = studio_sub.add_parser("run", help="Run a multi-agent editing project end-to-end")
    p_st_run.add_argument("--media", nargs="+", required=True, help="Video and/or image paths")
    p_st_run.add_argument("--music", nargs="*", default=[], help="Optional background music paths")
    p_st_run.add_argument("--voiceover", nargs="*", default=[], help="Optional voiceover audio paths")
    p_st_run.add_argument("--instructions", default="", help="Creative instructions")
    p_st_run.add_argument("--style", default="", help="Optional preferred style/recipe ID")
    p_st_run.add_argument("--title", default="", help="Optional opening title overlay text")
    p_st_run.add_argument("--skills", default="", help="Optional comma-separated taught skill slugs from skills/editing/")
    p_st_run.add_argument("--no-taught-skills", action="store_true", help="Disable auto-bridging the 87 taught skills")
    p_st_run.add_argument("--auto-music", action="store_true", help="Auto-scout matching music with beat-drop DSP when --music is omitted")
    p_st_run.add_argument("--music-hint", default="", help="Optional music search hint for --auto-music")
    p_st_run.add_argument("--account", default="hi", help="Account key used for DB feedback & Telegram rating callbacks")
    p_st_run.add_argument("--duration", type=float, default=15.0, help="Target duration in seconds")
    p_st_run.add_argument("--aspect", choices=["9:16", "16:9", "1:1", "4:5"], default="9:16")
    p_st_run.add_argument("--fps", type=float, default=30.0)
    p_st_run.add_argument("--max-refinements", type=int, default=2)
    p_st_run.add_argument("--fast", action="store_true", help="Use faster preview resolution")
    p_st_run.add_argument("--offline", action="store_true", help="Use deterministic offline reasoning")
    p_st_run.add_argument("--notify-telegram", action="store_true", help="Send milestone updates and final video to Telegram")

    p_st_status = studio_sub.add_parser("status", help="Inspect a saved studio project state")
    p_st_status.add_argument("project_id", help="Studio project ID")

    p_st_var = studio_sub.add_parser("variation", help="Render a new variation reusing cached media analysis")
    p_st_var.add_argument("project_id", help="Parent studio project ID")
    p_st_var.add_argument("--instructions", default="", help="New creative instructions")
    p_st_var.add_argument("--style", default="", help="Optional preferred style/recipe ID")
    p_st_var.add_argument("--title", default="", help="Optional opening title text")
    p_st_var.add_argument("--skills", default="", help="Optional comma-separated taught skill slugs from skills/editing/")
    p_st_var.add_argument("--no-taught-skills", action="store_true", help="Disable auto-bridging the 87 taught skills")
    p_st_var.add_argument("--duration", type=float, default=0.0, help="Optional duration override")
    p_st_var.add_argument("--offline", action="store_true")

    studio_sub.add_parser("kb-validate", help="Validate knowledge_base schemas, skills, recipes, and references")
    studio_sub.add_parser("kb-report", help="Print full knowledge base audit including unresolved/blocked research IDs")
    p_st_imp = studio_sub.add_parser(
        "import-research",
        help="Validate and import a Gemini Deep Research JSON pack into knowledge_base/",
    )
    p_st_imp.add_argument("pack_dir", help="Path to directory containing skills/, recipes/, decision_rules/, etc.")

    p_yt_auth = sub.add_parser(
        "youtube-auth",
        help="Run one-time browser OAuth to obtain a permanent YOUTUBE_REFRESH_TOKEN",
    )
    p_yt_auth.add_argument("--client-id", default="", help="Google OAuth Desktop Client ID (or set YOUTUBE_CLIENT_ID)")
    p_yt_auth.add_argument("--client-secret", default="", help="Google OAuth Desktop Client Secret (or set YOUTUBE_CLIENT_SECRET)")
    p_yt_auth.add_argument("--no-browser", action="store_true", help="Print URL without opening browser automatically")

    p_yt_up = sub.add_parser(
        "auto-youtube-upload",
        help="Autonomously upload today's YouTube/YYYY-MM-DD video from Drive to YouTube",
    )
    p_yt_up.add_argument("--date", default="", help="Optional YYYY-MM-DD folder override (defaults to today in TIMEZONE)")
    p_yt_up.add_argument("--slot", type=int, default=None, help="Optional 1-based video slot index inside the date folder")
    p_yt_up.add_argument("--file", default="", help="Optional video filename override")
    p_yt_up.add_argument("--privacy", choices=["", "public", "unlisted", "private"], default="")
    p_yt_up.add_argument("--dry-run", action="store_true", help="Download and parse metadata without uploading to YouTube")
    p_yt_up.add_argument("--force", action="store_true", help="Allow re-uploading an already recorded Drive video ID")
    p_yt_up.add_argument("--no-telegram", action="store_true", help="Disable upload notification message")

    p_bp = sub.add_parser(
        "build-biopic",
        help="Assemble a long-form 1080p biopic from Drive `youtube content/biopics/<Person>/` (preview or publish)",
    )
    p_bp.add_argument("--person", default="", help="Person/documentary folder name; defaults to next un-published")
    p_bp.add_argument("--category", choices=["", "biopics", "documentary"], default="", help="Filter queue strictly to biopics or documentaries")
    p_bp.add_argument("--publish", action="store_true", help="Upload directly to YouTube after rendering (omit for local preview)")
    p_bp.add_argument("--privacy", choices=["", "public", "unlisted", "private"], default="")
    p_bp.add_argument("--force", action="store_true", help="Re-process even if already recorded in DB")
    p_bp.add_argument("--no-telegram", action="store_true", help="Disable upload notification message")

    p_s2d = sub.add_parser(
        "story-2d",
        help="Generate a 1080x1920 2D HTML/CSS/SVG animated cartoon Reel directly from a script",
    )
    p_s2d.add_argument("--script", default="", help="Raw story/comedy script text (Hindi, Hinglish, or English)")
    p_s2d.add_argument("--script-file", default="", help="Path to a .txt/.md file containing the script")
    p_s2d.add_argument("--handle", default="@realsarcastic3151", help="Bottom-right watermark handle")
    p_s2d.add_argument("--language", choices=["hi", "en"], default="hi")
    p_s2d.add_argument("--voice-gender", choices=["male", "female"], default="male")
    p_s2d.add_argument("--voice-engine", choices=["auto", "gemini_tts", "google_cloud", "edge", "gtts"], default="auto")
    p_s2d.add_argument("--art-mode", choices=["pro", "standard"], default="pro", help="pro uses gemini-3.8-flash for bespoke custom SVGs")
    p_s2d.add_argument(
        "--narration-mode",
        choices=["narrator", "dialogue"],
        default="narrator",
        help="narrator = single storytelling voice (default); dialogue = 2-speaker character voices",
    )
    p_s2d.add_argument(
        "--bgm",
        choices=["auto", "comedy_quirky", "corporate_upbeat", "nostalgia_warm", "dramatic_reveal"],
        default="auto",
    )
    p_s2d.add_argument("--duration", type=int, default=45, help="Target Reel duration in seconds")
    p_s2d.add_argument("--fps", type=int, default=30)
    p_s2d.add_argument("--output-dir", default="", help="Optional output folder")
    p_s2d.add_argument("--publish", action="store_true", help="Publish directly to Instagram after rendering")
    p_s2d.add_argument("--account", choices=["hi", "en"], default="hi")
    p_s2d.add_argument("--mock", action="store_true", help="Offline deterministic mock director + synth audio")

    p_s2d_tg = sub.add_parser(
        "story-2d-telegram",
        help="Interactive Telegram flow to create, review, render & optionally publish a 2D Animated Story Reel",
    )
    p_s2d_tg.add_argument("--mode", choices=["auto", "custom"], default="auto")
    p_s2d_tg.add_argument("--category", default="relatable_funny")
    p_s2d_tg.add_argument("--duration", type=int, default=45)
    p_s2d_tg.add_argument("--language", choices=["hi", "en"], default="hi")
    p_s2d_tg.add_argument("--art-mode", choices=["pro", "standard"], default="pro")
    p_s2d_tg.add_argument("--voice-engine", choices=["auto", "gemini_tts", "google_cloud", "edge", "gtts"], default="auto")
    p_s2d_tg.add_argument("--timeout", type=int, default=600)
    p_s2d_tg.add_argument("--mock", action="store_true")

    return parser


def _cmd_status(account: str = "en") -> int:
    settings = get_settings().for_account(account)  # type: ignore[arg-type]
    db = Database(settings.db_path)

    env_table = Table(title=f"Environment Readiness (Account: {account.upper()})")
    env_table.add_column("Component", style="cyan")
    env_table.add_column("Status", style="green")
    env_table.add_row("Account DB", str(settings.db_path))
    env_table.add_row("Gemini API", "Configured" if settings.has_gemini else "Not set (--mock ready)")
    env_table.add_row(
        "Audio Mode",
        "Hybrid Music (IG /ig_audio + Apple Music + Deezer)"
        if settings.enable_catalog_music
        else "Instagram Music (/ig_audio, no AI voice)",
    )
    env_table.add_row("Visual Provider", settings.visual_provider)
    cf_used = db.get_daily_usage("cloudflare_flux")
    env_table.add_row(
        "Cloudflare FLUX",
        f"Configured ({cf_used}/{settings.cloudflare_max_images_per_day} today)"
        if settings.has_cloudflare_ai
        else "Not set",
    )
    env_table.add_row("Pixabay B-Roll", "Configured" if settings.has_pixabay else "Not set (optional)")
    env_table.add_row("Pexels B-Roll", "Configured" if settings.has_pexels else "Not set (optional)")
    env_table.add_row("Meta Graph API", f"Configured ({settings.meta_auth_mode})" if settings.has_meta else "Not set")
    env_table.add_row("Cloudflare R2", "Configured" if settings.has_r2 else "Not set")
    env_table.add_row("Telegram Alerts", "Configured" if settings.has_telegram else "Not set")
    try:
        ffmpeg_path = resolve_ffmpeg_exe(settings)
        env_table.add_row("FFmpeg", ffmpeg_path)
    except Exception as exc:
        env_table.add_row("FFmpeg", f"Unavailable: {exc}")
    try:
        import onnxruntime as ort  # type: ignore[import-not-found]

        env_table.add_row("MMS-300M Aligner", f"Ready (onnxruntime {ort.__version__})")
    except ImportError:
        env_table.add_row(
            "MMS-300M Aligner",
            "Gemini Audio-Timing Fallback (install onnxruntime on Python 3.12 for MMS-300M)",
        )
    console.print(env_table)

    weights = db.get_pillar_weights()
    w_table = Table(title="Pillar Weights")
    w_table.add_column("Pillar", style="magenta")
    w_table.add_column("Weight", justify="right")
    for p, w in weights.items():
        w_table.add_row(p, f"{w:.2%}")
    console.print(w_table)

    recent = db.get_recent_reels(limit=10)
    r_table = Table(title=f"Recent Reels ({len(recent)})")
    r_table.add_column("ID", justify="right")
    r_table.add_column("Pillar")
    r_table.add_column("Style")
    r_table.add_column("Audio")
    r_table.add_column("Status")
    r_table.add_column("Score", justify="right")
    r_table.add_column("Hook")
    for r in recent:
        score = f"{r['critic_score']:.2f}" if r.get("critic_score") is not None else "-"
        audio_label = str(r.get("audio_title") or "Ambient")[:28]
        r_table.add_row(
            str(r["id"]),
            str(r["pillar"]),
            str(r["style_preset"]),
            audio_label,
            str(r["status"]),
            score,
            str(r["hook"]).replace("\n", " ")[:50],
        )
    console.print(r_table)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    if not args.verbose:
        # Keep public GitHub Actions logs free of raw third-party request URLs
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)

    base_settings = get_settings()

    if args.command == "status":
        return _cmd_status(account=args.account)

    if args.command == "edit-patterns":
        acct = str(args.account)
        if acct in {"machines", "stories"}:
            p_db_path = base_settings.destination_db_path(acct)  # type: ignore[arg-type]
        else:
            p_db_path = base_settings.for_account(acct).db_path  # type: ignore[arg-type]
        p_db = Database(p_db_path)
        rows = p_db.get_recent_edit_patterns(limit=max(1, int(args.limit)))
        table = Table(title=f"Stored Edit Patterns ({acct.upper()} · {len(rows)} rows)")
        table.add_column("ID", justify="right")
        table.add_column("Date")
        table.add_column("Subject")
        table.add_column("Base Style")
        table.add_column("Pattern")
        table.add_column("Hero VFX")
        table.add_column("Polish")
        table.add_column("Rating")
        table.add_column("Review")
        table.add_column("IG Media ID")
        rating_icons = {"excellent": "🌟 exc", "good": "👍 good", "average": "😐 avg", "worst": "👎 worst"}
        for r in rows:
            ur = str(r.get("user_rating") or "").strip().lower()
            table.add_row(
                str(r.get("id") or ""),
                str(r.get("created_at") or "")[:10],
                str(r.get("subject_name") or r.get("category_name") or "-")[:20],
                str(r.get("base_style") or ""),
                str(r.get("timeline_pattern") or ""),
                str(r.get("hero_skill") or "-"),
                str(r.get("polish_skill") or "-"),
                rating_icons.get(ur, "-"),
                (str(r.get("user_review") or "").strip()[:32] or "-"),
                str(r.get("ig_media_id") or "-"),
            )
        console.print(table)
        lessons = p_db.get_recent_taste_lessons(limit=6)
        if lessons:
            console.print(f"[bold cyan]Learned Taste Rules ({len(lessons)} recent):[/bold cyan]")
            for ls in lessons:
                console.print(f"  • #{ls.get('pattern_id') or '-'} [{ls.get('rating') or 'note'}] {ls.get('distilled_rule')}")
        return 0

    if args.command == "record-edit-rating":
        from insta_agent.editing_skills.feedback_learner import process_edit_feedback

        acct = str(args.account)
        if acct in {"machines", "stories"}:
            r_db_path = base_settings.destination_db_path(acct)  # type: ignore[arg-type]
        else:
            r_db_path = base_settings.for_account(acct).db_path  # type: ignore[arg-type]
        r_db = Database(r_db_path)
        res = process_edit_feedback(
            base_settings,
            r_db,
            pattern_id=int(args.pattern_id),
            rating=str(args.rating or ""),
            review_text=str(args.review or ""),
            mock=bool(args.mock),
            notify_telegram=not bool(args.no_telegram),
        )
        console.print(res)
        return 0 if res.get("status") == "RECORDED" else 1

    if args.command == "record-music-rating":
        from insta_agent.music_feedback import process_music_feedback

        acct = str(args.account)
        m_db_path = base_settings.for_account(acct).db_path  # type: ignore[arg-type]
        m_db = Database(m_db_path)
        res = process_music_feedback(
            base_settings,
            m_db,
            feedback_id=int(args.feedback_id),
            rating=str(args.rating or ""),
            review_text=str(args.review or ""),
            suggested_song=str(args.suggested_song or ""),
            mock=bool(args.mock),
            notify_telegram=not bool(args.no_telegram),
        )
        console.print(res)
        return 0 if res.get("status") == "RECORDED" else 1

    if args.command == "daemon":
        accounts = ("en", "hi") if args.account == "both" else (args.account,)
        start_daemon(base_settings, accounts=accounts, dry_run=bool(args.dry_run))
        return 0

    if args.command == "sync-state":
        storage = R2Storage(base_settings)
        acct = str(args.account)
        if acct in {"machines", "stories", "youtube"}:
            local_db = base_settings.destination_db_path(acct)  # type: ignore[arg-type]
        else:
            local_db = base_settings.for_account(acct).db_path  # type: ignore[arg-type]
        if args.direction == "pull":
            found = storage.download_state_db(acct, local_db)
            if found:
                console.print(f"[bold green]Pulled R2 state -> {local_db}[/bold green]")
            else:
                console.print(f"[yellow]No existing R2 state for '{acct}'; starting fresh DB.[/yellow]")
        else:
            key = storage.upload_state_db(acct, local_db)
            console.print(f"[bold green]Pushed {local_db} -> R2 ({key})[/bold green]")
        return 0

    if args.command == "auto-edit-publish":
        dest = str(args.account)
        dest_db_path = base_settings.destination_db_path(dest)  # type: ignore[arg-type]
        dest_db = Database(dest_db_path)
        job = choose_next_auto_drive_job(
            base_settings,
            dest_db,
            account_dest=dest,  # type: ignore[arg-type]
            category_override=str(args.category or "").strip(),
            folder_id_override=str(args.folder_id or "").strip(),
            style_override=str(args.style or "").strip(),
        )
        if job is None:
            console.print(f"[bold red]No ready Drive subject folders found for '{dest}'.[/bold red]")
            return 1
        effective_style = str(args.style or "").strip() or "auto_best"
        console.print(
            f"[bold cyan]Auto-selected for {dest.upper()}:[/bold cyan] "
            f"{job.category_name} / {job.folder_name} · style=[bold]{effective_style}[/bold]"
        )
        run_cfg = base_settings.model_copy(
            update={"telegram_bot_token": "", "telegram_chat_id": ""}
            if args.no_telegram
            else {}
        )
        result = run_editor_pipeline(
            run_cfg,
            dest_db,
            source_mode="drive",
            drive_category=job.category_name,
            drive_folder_id=job.folder_id,
            drive_folder_name=job.folder_name,
            viral_style=effective_style,  # type: ignore[arg-type]
            destination=("telegram" if args.dry_run else dest),  # type: ignore[arg-type]
            interactive_telegram=False,
            mock=bool(args.mock),
        )
        console.print(result)
        if not args.dry_run and not args.mock:
            up_res = result.get("ig_upload_result") if isinstance(result, dict) else None
            if not isinstance(up_res, dict) or up_res.get("status") not in {"PUBLISHED", "UPLOADED"}:
                console.print(f"[bold red]Live IG publish did not complete for '{dest}'![/bold red]")
                return 1
        console.print(f"[bold green]auto-edit-publish finished for {dest.upper()}![/bold green]")
        return 0

    if args.command == "auto-story-publish":
        stories_db = Database(base_settings.destination_db_path("stories"))
        if not str(args.part_id or "").strip():
            from insta_agent.katha_noir_drive import run_katha_noir_drive_publish

            res = run_katha_noir_drive_publish(
                base_settings,
                stories_db,
                date_str=str(args.date or "").strip(),
                file_name_override=str(args.file or "").strip(),
                dry_run=bool(args.dry_run),
                is_trial=False,
                mock=bool(args.mock),
                notify_telegram=not bool(args.no_telegram),
                force=bool(args.force),
            )
            console.print(res)
            status = str(res.get("status") or "")
            if status in {"PUBLISHED", "DRY_RUN", "ALREADY_PUBLISHED", "NO_DATE_FOLDER"}:
                return 0
            return 1

        import shutil
        from datetime import datetime, timezone
        from insta_agent.comic_story import render_comic_story_part

        item = choose_next_comic_story_item(
            base_settings,
            stories_db,
            part_folder_id_override=str(args.part_id or "").strip(),
        )
        if item is None:
            console.print("[bold yellow]No unedited Comic Story parts left in Drive.[/bold yellow]")
            return 0

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        job_dir = base_settings.output_dir / f"story_auto_{stamp}"
        part_dir = job_dir / "part_data"
        work_dir = job_dir / "_work"
        out_mp4 = job_dir / "comic_story_reel.mp4"
        console.print(
            f"[bold cyan]Auto-selected Comic Story:[/bold cyan] "
            f"{item.story_title} · {item.part_label} ({item.part_index}/{item.total_parts})"
        )
        run_cfg = base_settings.model_copy(
            update={"telegram_bot_token": "", "telegram_chat_id": ""}
            if args.no_telegram
            else {}
        )
        download_comic_story_part_dir(run_cfg, item.part_folder_id, part_dir)
        render_res = render_comic_story_part(
            run_cfg,
            part_dir=part_dir,
            output_mp4=out_mp4,
            work_dir=work_dir,
            sync_subtitles=not bool(args.no_sync),
        )
        shutil.rmtree(work_dir, ignore_errors=True)
        if args.dry_run:
            console.print(f"[bold green]Comic Story dry-run finished -> {out_mp4}[/bold green]")
            console.print(render_res)
            return 0

        target_cfg = run_cfg.for_edit_destination("stories")
        part_hint = (
            f"Part {item.part_index}/{item.total_parts} — Follow @katha.noir79 for Part {item.part_index + 1}!"
            if item.is_series and item.part_index < item.total_parts
            else ("Finale — What a twist!" if item.is_series and item.total_parts > 1 else "Complete story in one Reel.")
        )
        up_res = run_upload_reel_pipeline(
            target_cfg,
            stories_db,
            video_path=out_mp4,
            user_note=f"Katha Noir | {item.story_title} ({item.part_label}) | {part_hint} | Hindi motion comic story",
            interactive_telegram=False,
            is_trial=False,
            dry_run=False,
            mock=False,
        )
        console.print(up_res)
        if up_res.get("status") not in {"PUBLISHED", "UPLOADED"}:
            console.print("[bold red]Live IG publish did not complete for Katha Noir![/bold red]")
            return 1
        stories_db.record_drive_edit(
            folder_id=item.part_folder_id,
            folder_name=f"{item.story_title} - {item.part_label}",
            category_name="Comic Stories",
            edit_style="comic_story",
            destination="stories",
            music_title=item.story_title,
            video_path=str(out_mp4),
        )
        console.print("[bold green]auto-story-publish finished for KATHA NOIR![/bold green]")
        return 0

    if args.command == "auto-drive-reel":
        from insta_agent.realsarcastic_drive import run_realsarcastic_drive_publish

        acct_cfg = base_settings.for_account(args.account)
        acct_db = Database(acct_cfg.db_path)
        res = run_realsarcastic_drive_publish(
            acct_cfg,
            acct_db,
            date_str=str(args.date or "").strip(),
            slot_index=args.slot,
            file_name_override=str(args.file or "").strip(),
            dry_run=bool(args.dry_run),
            is_trial=False if args.no_trial else acct_cfg.enable_trial_reels,
            mock=bool(args.mock),
            notify_telegram=not bool(args.no_telegram),
            force=bool(args.force),
        )
        console.print(res)
        status = str(res.get("status") or "")
        if status in {"PUBLISHED", "DRY_RUN", "ALREADY_PUBLISHED", "NO_DATE_FOLDER"}:
            return 0
        return 1

    if args.command == "auto-2d-drive-reel":
        from insta_agent.realsarcastic_drive import run_realsarcastic_2d_drive_publish

        acct_cfg = base_settings.for_account(args.account)
        acct_db = Database(acct_cfg.db_path)
        res = run_realsarcastic_2d_drive_publish(
            acct_cfg,
            acct_db,
            bucket=str(args.bucket),
            folder_name_override=str(args.folder or "").strip(),
            dry_run=bool(args.dry_run),
            is_trial=False if args.no_trial else acct_cfg.enable_trial_reels,
            mock=bool(args.mock),
            notify_telegram=not bool(args.no_telegram),
            force=bool(args.force),
            fallback_to_quote=bool(args.fallback_quote),
        )
        console.print(res)
        status = str(res.get("status") or "")
        return 0 if status in {"PUBLISHED", "DRY_RUN", "ALL_UPLOADED", "ALREADY_PUBLISHED", "NO_DATE_FOLDER"} else 1

    if args.command == "auto-edu-drive-reel":
        from insta_agent.education_drive import run_education_drive_publish

        dest_key = str(args.account or "machines").strip().lower()
        edu_db = Database(base_settings.destination_db_path(dest_key))
        res = run_education_drive_publish(
            base_settings,
            edu_db,
            category_override=str(args.category or "").strip(),
            folder_override=str(args.folder or "").strip(),
            dry_run=bool(args.dry_run),
            is_trial=False if args.no_trial else base_settings.enable_trial_reels,
            mock=bool(args.mock),
            notify_telegram=not bool(args.no_telegram),
            force=bool(args.force),
        )
        console.print(res)
        status = str(res.get("status") or "")
        return 0 if status in {"PUBLISHED", "DRY_RUN", "ALL_UPLOADED", "ALREADY_PUBLISHED", "NO_EDU_FOLDER"} else 1

    if args.command == "auto-katha-bio-reel":
        from insta_agent.katha_noir_bio import run_katha_noir_biography_publish

        stories_db = Database(base_settings.destination_db_path("stories"))
        res = run_katha_noir_biography_publish(
            base_settings,
            stories_db,
            content_type=str(args.type or "biography"),
            folder_override=str(args.folder or "").strip(),
            dry_run=bool(args.dry_run),
            is_trial=False if args.no_trial else base_settings.enable_trial_reels,
            mock=bool(args.mock),
            notify_telegram=not bool(args.no_telegram),
            force=bool(args.force),
        )
        console.print(res)
        status = str(res.get("status") or "")
        return 0 if status in {"PUBLISHED", "DRY_RUN", "ALL_UPLOADED", "ALREADY_PUBLISHED", "NO_STORIES_FOLDER"} else 1

    if args.command == "youtube-auth":
        from insta_agent.youtube import run_interactive_youtube_oauth

        cid = (str(args.client_id or "").strip() or base_settings.youtube_client_id.strip())
        csec = (str(args.client_secret or "").strip() or base_settings.youtube_client_secret.strip())
        if not (cid and csec):
            console.print("[bold red]Missing YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET.[/bold red] Pass --client-id/--client-secret or set them in .env.")
            return 1
        info = run_interactive_youtube_oauth(cid, csec, open_browser=not bool(args.no_browser))
        console.print(f"[bold green]Connected YouTube channel:[/bold green] {info['channel_title']} ({info['channel_id']})")
        console.print("\nAdd this to your local .env AND GitHub Secret YOUTUBE_REFRESH_TOKEN:")
        console.print(f"YOUTUBE_REFRESH_TOKEN={info['refresh_token']}")
        return 0

    if args.command == "auto-youtube-upload":
        from insta_agent.youtube_drive import run_youtube_drive_publish

        yt_db = Database(base_settings.destination_db_path("youtube"))
        res = run_youtube_drive_publish(
            base_settings,
            yt_db,
            date_str=str(args.date or "").strip(),
            slot_index=args.slot,
            file_name_override=str(args.file or "").strip(),
            privacy_override=str(args.privacy or "").strip(),
            dry_run=bool(args.dry_run),
            force=bool(args.force),
            notify_telegram=not bool(args.no_telegram),
        )
        console.print(res)
        st_val = str(res.get("status") or "")
        return 0 if st_val in {"PUBLISHED", "DRY_RUN", "ALREADY_PUBLISHED", "NO_DATE_FOLDER"} else 1

    if args.command == "build-biopic":
        from insta_agent.biopic_builder import run_biopic_pipeline

        yt_db = Database(base_settings.destination_db_path("youtube"))
        res = run_biopic_pipeline(
            base_settings,
            yt_db,
            person_name=str(args.person or "").strip(),
            category=str(args.category or "").strip(),
            publish=bool(args.publish),
            privacy_override=str(args.privacy or "").strip(),
            force=bool(args.force),
            notify_telegram=not bool(args.no_telegram),
        )
        console.print(res)
        st_val = str(res.get("status") or "")
        return 0 if st_val in {"RENDERED_PREVIEW", "PUBLISHED", "ALREADY_PUBLISHED", "NO_BIOPICS_FOUND"} else 1

    if args.command == "story-2d":
        from insta_agent.story2d import run_story2d_pipeline

        raw_script = str(args.script or "").strip()
        if not raw_script and args.script_file:
            sf = Path(args.script_file)
            if not sf.exists():
                console.print(f"[bold red]Script file not found:[/bold red] {sf}")
                return 1
            raw_script = sf.read_text(encoding="utf-8-sig", errors="replace").strip()
        if not raw_script:
            console.print("[bold red]Provide --script or --script-file.[/bold red]")
            return 1

        res = run_story2d_pipeline(
            base_settings,
            raw_script,
            handle=str(args.handle or "@realsarcastic3151"),
            language=str(args.language),
            voice_gender=str(args.voice_gender),
            voice_engine=str(args.voice_engine),
            bgm_mood=str(args.bgm),
            art_mode=str(args.art_mode),
            narration_mode=str(args.narration_mode),
            target_duration_sec=int(args.duration),
            fps=int(args.fps),
            output_dir=Path(args.output_dir) if args.output_dir else None,
            publish=bool(args.publish),
            account=str(args.account),
            mock=bool(args.mock),
        )
        console.print(res)
        return 0 if res.get("status") in {"RENDERED", "PUBLISHED"} else 1

    if args.command == "story-2d-telegram":
        from insta_agent.story2d import run_story2d_telegram_session

        res = run_story2d_telegram_session(
            base_settings,
            mode=str(args.mode),
            category=str(args.category),
            duration_sec=int(args.duration),
            language=str(args.language),
            art_mode=str(args.art_mode),
            voice_engine=str(args.voice_engine),
            timeout_sec=int(args.timeout),
            mock=bool(args.mock),
        )
        console.print(res)
        return 0 if res.get("status") in {"RENDERED", "PUBLISHED", "CANCELLED", "TIMEOUT"} else 1

    if args.command == "studio":
        from insta_agent.notifier import send_studio_progress, send_studio_result
        from insta_agent.studio.knowledge import KnowledgeBase
        from insta_agent.studio.orchestrator import MasterOrchestrator
        from insta_agent.studio.project_store import ProjectStore
        from insta_agent.studio.schemas import (
            OutputSettings,
            ProjectStage,
            UserInstructions,
            resolve_dimensions_for_aspect,
        )

        store = ProjectStore(workspace_root=base_settings.output_dir / "studio_projects", db_path=base_settings.db_path)
        if args.studio_command == "kb-validate":
            summary = KnowledgeBase().validate_all()
            console.print(summary)
            return 0 if summary["valid"] else 1

        if args.studio_command == "kb-report":
            import json as _json

            kb = KnowledgeBase()
            report = kb.validate_all()
            report["research_provenance"] = kb.research_provenance
            report["reviewed_skill_aliases"] = dict(sorted(__import__("insta_agent.studio.knowledge", fromlist=["REVIEWED_SKILL_ALIASES"]).REVIEWED_SKILL_ALIASES.items()))
            console.print(_json.dumps(report, indent=2))
            return 0 if report["valid"] else 1

        if args.studio_command == "import-research":
            res = KnowledgeBase().import_research_pack(Path(args.pack_dir))
            console.print(res)
            return 0 if res.get("errors", []) == [] and res.get("kb_valid", False) else 1

        if args.studio_command == "status":
            st = store.load_state(args.project_id)
            console.print(
                {
                    "project_id": st.project_id,
                    "stage": st.stage.value,
                    "style": st.creative_strategy.direction.editing_style if st.creative_strategy else "",
                    "recipe": st.editing_recipe.recipe_id if st.editing_recipe else "",
                    "skills": [s.skill_id for s in st.editing_recipe.selected_skills] if st.editing_recipe else [],
                    "output_video": st.render_status.output_path if st.render_status else "",
                    "qa_score": st.qa_report.overall_quality_score if st.qa_report else None,
                    "qa_approved": st.qa_report.approved if st.qa_report else None,
                    "revisions": len(st.revision_history),
                    "total_cost_usd": st.total_cost_usd,
                    "error": st.error_message,
                }
            )
            return 0

        if args.studio_command == "variation":
            parent = store.load_state(args.project_id)
            oset = parent.output_settings.model_copy()
            if args.duration and args.duration >= 2.0:
                oset.target_duration_sec = float(args.duration)
            orch = MasterOrchestrator(
                offline=bool(args.offline),
                store=store,
                on_progress=lambda st, lbl, det: console.print(f"[cyan]• {lbl}[/cyan]{(' — ' + det) if det else ''}"),
            )
            st = orch.run_variation(
                args.project_id,
                new_instructions=UserInstructions(
                    prompt=str(args.instructions or ""),
                    preferred_style=str(args.style or ""),
                    title_text=str(args.title or ""),
                    requested_skills=[s.strip() for s in str(args.skills or "").split(",") if s.strip()],
                    enable_taught_skills=not bool(args.no_taught_skills),
                ),
                output_settings=oset,
            )
            console.print(
                {
                    "project_id": st.project_id,
                    "parent_project_id": st.parent_project_id,
                    "stage": st.stage.value,
                    "output_video": st.render_status.output_path if st.render_status else "",
                    "qa_score": st.qa_report.overall_quality_score if st.qa_report else None,
                }
            )
            return 0 if st.stage == ProjectStage.COMPLETED else 1

        if args.studio_command == "run":
            from insta_agent.notifier import send_telegram_edit_rating_prompt

            acct_settings = base_settings.for_account(args.account)
            studio_db = Database(acct_settings.db_path)
            store = ProjectStore(workspace_root=acct_settings.output_dir / "studio_projects", db_path=acct_settings.db_path)
            w, h = resolve_dimensions_for_aspect(args.aspect, fast=bool(args.fast))
            notify_tg = bool(args.notify_telegram and acct_settings.has_telegram)

            def _progress(stage: ProjectStage, label: str, detail: str) -> None:
                console.print(f"[cyan]• {label}[/cyan]{(' — ' + detail) if detail else ''}")
                if notify_tg and stage in {
                    ProjectStage.MEDIA_ANALYSIS,
                    ProjectStage.EDITING_STRATEGY,
                    ProjectStage.RENDERING,
                    ProjectStage.QUALITY_REVIEW,
                    ProjectStage.REFINEMENT,
                }:
                    send_studio_progress(acct_settings, project_id="active", stage_label=label, detail=detail)

            orch = MasterOrchestrator(offline=bool(args.offline), store=store, on_progress=_progress)
            st = orch.run_project(
                media_paths=[Path(p) for p in args.media],
                music_paths=[Path(p) for p in (args.music or [])],
                voiceover_paths=[Path(p) for p in (args.voiceover or [])],
                user_instructions=UserInstructions(
                    prompt=str(args.instructions or ""),
                    preferred_style=str(args.style or ""),
                    title_text=str(args.title or ""),
                    requested_skills=[s.strip() for s in str(args.skills or "").split(",") if s.strip()],
                    enable_taught_skills=not bool(args.no_taught_skills),
                    auto_fetch_music=bool(args.auto_music and not args.music),
                    music_search_hint=str(args.music_hint or ""),
                ),
                output_settings=OutputSettings(
                    target_duration_sec=float(args.duration),
                    aspect_ratio=args.aspect,
                    width=w,
                    height=h,
                    fps=float(args.fps),
                    max_refinements=int(args.max_refinements),
                ),
            )
            pat_id = 0
            if st.stage == ProjectStage.COMPLETED and st.render_status and st.render_status.success:
                ed_style = st.creative_strategy.direction.editing_style if st.creative_strategy else ""
                sel_skills = [s.skill_id for s in st.editing_recipe.selected_skills] if st.editing_recipe else []
                taught_app = list(st.render_status.taught_skills_applied or [])
                hero_sk = taught_app[0] if taught_app else (sel_skills[0] if sel_skills else "")
                polish_sk = taught_app[1] if len(taught_app) > 1 else (sel_skills[1] if len(sel_skills) > 1 else "")
                pcv = float((st.qa_report.creative_checks or {}).get("pacing_cv", 0.0)) if st.qa_report else 0.0
                tl_pat = f"4act_cv_{pcv:.2f}"
                pat_id = studio_db.record_edit_pattern(
                    category_name="cli_studio",
                    subject_name=str(args.title or (st.creative_brief.subject[:50] if st.creative_brief else "Studio Edit")),
                    base_engine="multi_agent_studio",
                    base_style=ed_style,
                    timeline_pattern=tl_pat,
                    hero_skill=hero_sk,
                    polish_skill=polish_sk,
                    skills=sel_skills,
                    video_path=st.render_status.output_path,
                )
                if notify_tg:
                    send_studio_result(
                        acct_settings,
                        project_id=st.project_id,
                        stage=st.stage.value,
                        style=ed_style,
                        skills_used=taught_app or sel_skills[:6],
                        qa_score=st.qa_report.overall_quality_score if st.qa_report else None,
                        approved=bool(st.qa_report and st.qa_report.approved),
                        output_path=st.render_status.output_path,
                        error_message=st.error_message,
                    )
                    send_telegram_edit_rating_prompt(
                        acct_settings,
                        account=args.account,
                        pattern_id=pat_id,
                        subject_label=str(args.title or (st.creative_brief.subject[:40] if st.creative_brief else "Studio Edit")),
                        base_style=ed_style,
                        timeline_pattern=tl_pat,
                        hero_skill=hero_sk,
                        polish_skill=polish_sk,
                    )
            elif notify_tg:
                send_studio_result(
                    acct_settings,
                    project_id=st.project_id,
                    stage=st.stage.value,
                    error_message=st.error_message,
                )
            console.print(
                {
                    "project_id": st.project_id,
                    "pattern_id": pat_id,
                    "stage": st.stage.value,
                    "style": st.creative_strategy.direction.editing_style if st.creative_strategy else "",
                    "skills": [s.skill_id for s in st.editing_recipe.selected_skills] if st.editing_recipe else [],
                    "output_video": st.render_status.output_path if st.render_status else "",
                    "qa_score": st.qa_report.overall_quality_score if st.qa_report else None,
                    "qa_approved": st.qa_report.approved if st.qa_report else None,
                    "total_cost_usd": st.total_cost_usd,
                    "error": st.error_message,
                }
            )
            return 0 if st.stage == ProjectStage.COMPLETED else 1

    settings = base_settings.for_account(args.account)
    db = Database(settings.db_path)

    if args.command == "dry-run":
        result = run_reel_pipeline(
            settings,
            db,
            pillar=args.pillar,
            style_preset=args.style,
            template=args.template,
            dry_run=True,
            mock=bool(args.mock),
            visual_provider=args.visual,
            music_query=args.music,
            duration_sec=args.duration,
            quote_language=args.language,
            lyrics_mood=args.lyrics_mood,
            interactive_telegram=_resolve_telegram_pick(args),
            approval_timeout_sec=args.pick_timeout,
            no_music=(True if getattr(args, "no_music", False) else None),
            bg_mode=args.bg_mode,
            bg_count=args.bg_count,
        )
        if result.get("status") == "CANCELLED":
            console.print("[bold yellow]Reel creation cancelled by user.[/bold yellow]")
            console.print(result)
            return 0
        console.print("[bold green]Dry-run complete![/bold green]")
        console.print(result)
        return 0

    if args.command == "publish":
        result = run_reel_pipeline(
            settings,
            db,
            pillar=args.pillar,
            style_preset=args.style,
            template=args.template,
            dry_run=False,
            mock=False,
            is_trial=not args.no_trial,
            visual_provider=args.visual,
            music_query=args.music,
            quote_language=args.language,
            lyrics_mood=args.lyrics_mood,
            duration_sec=args.duration,
            interactive_telegram=_resolve_telegram_pick(args),
            approval_timeout_sec=args.pick_timeout,
            bg_mode=args.bg_mode,
            bg_count=args.bg_count,
        )
        if result.get("status") == "CANCELLED":
            console.print("[bold yellow]Reel creation cancelled by user.[/bold yellow]")
            console.print(result)
            return 0
        console.print("[bold green]Published to Instagram![/bold green]")
        console.print(result)
        return 0

    if args.command == "publish-reel":
        tag_list = (
            [t.strip().lstrip("#") for t in args.hashtags.split(",") if t.strip()]
            if args.hashtags is not None
            else None
        )
        result = publish_existing_reel(
            settings,
            db,
            reel_id=args.reel_id,
            caption_body=args.caption,
            hashtags=tag_list,
            is_trial=not args.no_trial,
            force=bool(args.force),
        )
        console.print("[bold green]Published existing Reel to Instagram![/bold green]")
        console.print(result)
        return 0

    if args.command == "trends":
        brief_id, brief = build_daily_trend_brief(settings, db, mock=bool(args.mock))
        console.print(f"[bold cyan]Saved TrendBrief #{brief_id}[/bold cyan]")
        console.print(brief.model_dump())
        return 0

    if args.command == "insights":
        summary = run_insights_sync(settings, db)
        console.print("[bold cyan]Insights synced[/bold cyan]")
        console.print(summary)
        if args.notify:
            weights_map = summary.get("weights") or {}
            weight_str = ", ".join(
                f"{p} {round(float(w) * 100)}%"
                for p, w in sorted(weights_map.items(), key=lambda kv: float(kv[1]), reverse=True)
            )
            lines = [
                f"📊 [{settings.account_key.upper()}] Weekly Insights synced ({summary['processed']} reels).",
                f"Category Mix: {weight_str}",
            ]
            winners = summary.get("winners") or []
            if winners:
                top = winners[0]
                hook_short = str(top.get("hook") or "").replace("\n", " ")[:75]
                lines.append(
                    f"🏆 Top Reel [{top.get('pillar')}]: \"{hook_short}\" "
                    f"(views={top.get('views', 0)}, likes={top.get('likes', 0)}, "
                    f"shares={top.get('shares', 0)}, saved={top.get('saved', 0)})"
                )
            top_songs = summary.get("top_songs") or []
            if top_songs:
                s0 = top_songs[0]
                lines.append(
                    f"🎵 Top Song: {s0.get('audio_title')} "
                    f"(views={s0.get('views', 0)}, likes={s0.get('likes', 0)}, shares={s0.get('shares', 0)})"
                )
            send_telegram_message(settings, "\n".join(lines))
        return 0

    if args.command == "refresh-token":
        ig_client = InstagramClient(settings, db=db)
        try:
            res = ig_client.check_or_refresh_token()
            console.print(res)
            if args.notify:
                days_left = res.get("days_left")
                if res.get("is_valid") is False:
                    send_telegram_message(
                        settings,
                        f"[ALERT][{settings.account_key.upper()}] Meta access token is INVALID! Update HI_META_ACCESS_TOKEN / META_ACCESS_TOKEN.",
                    )
                elif isinstance(days_left, (int, float)) and days_left < 10:
                    send_telegram_message(
                        settings,
                        f"[WARNING][{settings.account_key.upper()}] Meta access token expires in {days_left} days. Please renew soon.",
                    )
        finally:
            ig_client.close()
        return 0

    if args.command == "run-slot":
        chosen_pillar = db.pick_weighted_pillar(allowed_pillars=SLOT_PILLARS[args.slot])
        result = run_reel_pipeline(
            settings,
            db,
            pillar=chosen_pillar,
            dry_run=bool(args.dry_run),
            mock=False,
            is_trial=not args.no_trial,
            quote_language=args.language,
            interactive_telegram=_resolve_telegram_pick(args),
            approval_timeout_sec=args.pick_timeout,
        )
        if result.get("status") == "CANCELLED":
            console.print("[bold yellow]Reel creation cancelled by user.[/bold yellow]")
            console.print(result)
            return 0
        label = "Dry-run" if args.dry_run else "Published"
        console.print(f"[bold green]Slot '{args.slot}' ({chosen_pillar}) -> {label}![/bold green]")
        console.print(result)
        return 0

    if args.command == "test-telegram":
        if not settings.has_telegram:
            console.print(
                "[bold red]Telegram is not configured.[/bold red] "
                "Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env (or GitHub Secrets)."
            )
            return 1
        ok = send_telegram_message(
            settings,
            f"✅ [{settings.account_key.upper()}] Insta Reel Agent Telegram alerts are active!",
        )
        if ok:
            console.print("[bold green]Test Telegram message sent successfully![/bold green]")
            return 0
        console.print("[bold red]Telegram sendMessage failed. Check bot token, chat_id, and make sure you sent /start to your bot.[/bold red]")
        return 1

    if args.command == "setup-telegram-webhook":
        if not settings.has_telegram:
            console.print("[bold red]Telegram is not configured.[/bold red] Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.")
            return 1
        if args.status:
            console.print(get_telegram_webhook_info(settings))
            return 0
        if args.delete:
            ok = delete_telegram_webhook(settings, drop_pending_updates=False)
            console.print("[bold green]Deleted Telegram webhook.[/bold green]" if ok else "[bold red]Failed to delete webhook.[/bold red]")
            return 0 if ok else 1
        raw_url = (args.url or settings.telegram_webhook_url).strip()
        if raw_url and "/telegram-webhook" not in raw_url:
            raw_url = f"{raw_url.rstrip('/')}/telegram-webhook"
        secret_tok = (args.secret or settings.telegram_webhook_secret).strip()
        if not raw_url:
            console.print("[bold red]Provide --url or set TELEGRAM_WEBHOOK_URL in .env.[/bold red]")
            return 1
        ok = set_telegram_webhook(settings, url=raw_url, secret_token=secret_tok)
        if ok:
            console.print(f"[bold green]Registered Telegram webhook -> {raw_url}[/bold green]")
            return 0
        console.print("[bold red]Failed to register Telegram webhook.[/bold red]")
        return 1

    if args.command == "restore-webhook":
        raw_url = settings.telegram_webhook_url.strip()
        if not raw_url:
            return 0
        if "/telegram-webhook" not in raw_url:
            raw_url = f"{raw_url.rstrip('/')}/telegram-webhook"
        ok = set_telegram_webhook(
            settings,
            url=raw_url,
            secret_token=settings.telegram_webhook_secret.strip(),
        )
        console.print(f"[bold green]Restored Telegram webhook -> {raw_url}[/bold green]" if ok else "[yellow]Could not restore Telegram webhook.[/yellow]")
        return 0

    if args.command == "edit":
        requested_engine = (args.engine or settings.editor_engine or "invideo").lower()
        has_edit_url = bool(str(args.edit_url or "").strip())
        explicit_invideo = (args.engine or "").lower() == "invideo" or has_edit_url
        has_drive_or_viral = (
            bool(args.viral_style)
            or args.source == "drive"
            or bool(str(args.drive_category or "").strip())
            or bool(str(args.drive_folder or "").strip())
        )
        if has_drive_or_viral:
            engine = "ffmpeg"
        elif args.mock and not explicit_invideo:
            engine = "ffmpeg"
        elif requested_engine in {"invideo", "auto"}:
            if explicit_invideo:
                engine = "invideo"
            elif not args.media and settings.has_telegram and not args.no_telegram:
                # Route interactive Telegram `edit` through the Drive / Manual Studio picker!
                engine = "ffmpeg"
            else:
                ready, reason = is_invideo_ready(settings)
                if ready:
                    engine = "invideo"
                else:
                    console.print(f"[yellow]invideo CLI unavailable ({reason}) — falling back to local FFmpeg editor.[/yellow]")
                    engine = "ffmpeg"
        else:
            engine = "ffmpeg"
        if engine == "invideo":
            if str(args.edit_url or "").strip():
                result = run_invideo_post_edit(
                    settings,
                    edit_url=str(args.edit_url).strip(),
                    custom_music_paths=[Path(p) for p in args.music_file] if args.music_file else None,
                    song_query=str(args.song or "").strip(),
                    music_clip_duration_sec=args.music_duration,
                    add_captions=bool(args.captions),
                    captions_mode=args.captions_mode,
                    captions_language=settings.account_key,
                    resync_cuts=(not bool(args.no_resync)),
                    text_instructions=([args.prompt] if str(args.prompt or "").strip() else None),
                    target_duration_sec=float(args.target_duration or 20.0),
                    notify_telegram=(False if args.no_telegram else None),
                )
            else:
                media_paths = [Path(p) for p in args.media] if args.media else []
                music_paths = [Path(p) for p in args.music_file] if args.music_file else []
                voice_paths = [Path(p) for p in args.voice] if args.voice else []
                notes = [args.prompt] if str(args.prompt or "").strip() else []
                song_query = str(args.song or "").strip()
                add_captions = bool(args.captions)

                # If no local --media was passed and Telegram is enabled, collect videos + user's OWN music + voice/text via Telegram!
                if not media_paths and settings.has_telegram and not args.no_telegram:
                    intake_dir = settings.output_dir / "_invideo_telegram_intake"
                    with telegram_polling_session(settings):
                        act, bundle = request_telegram_editor_intake(
                            settings, work_dir=intake_dir, timeout_sec=int(args.timeout or 600),
                        )
                    if act == "cancel":
                        console.print("[bold yellow]Editor session cancelled by user.[/bold yellow]")
                        return 0
                    media_paths = [Path(p) for _k, p in (bundle.get("media_files") or [])]  # type: ignore[misc]
                    voice_paths = [*voice_paths, *(Path(p) for p in (bundle.get("voice_files") or []))]  # type: ignore[misc]
                    music_paths = [*music_paths, *(Path(p) for p in (bundle.get("custom_music_files") or []))]  # type: ignore[misc]
                    notes = [*notes, *(str(n) for n in (bundle.get("text_notes") or []))]  # type: ignore[misc]
                    if voice_paths or notes:
                        brief = VoiceInstructionAgent.analyze(
                            settings, voice_files=voice_paths, text_notes=notes,
                            work_dir=intake_dir / "_brief", mock=bool(args.mock),
                        )
                        if brief.normalized_instructions:
                            notes.append(brief.normalized_instructions)
                        if not song_query and not music_paths and brief.requested_song_query:
                            song_query = brief.requested_song_query
                        if brief.auto_subtitles or brief.wants_lyrics_overlay:
                            add_captions = True

                result = run_invideo_editor_pipeline(
                    settings,
                    media_paths=media_paths,
                    custom_music_paths=music_paths or None,
                    song_query=song_query,
                    sfx_paths=[Path(p) for p in args.sfx_file] if args.sfx_file else None,
                    text_instructions=notes or None,
                    target_duration_sec=float(args.target_duration or 20.0),
                    music_clip_duration_sec=args.music_duration,
                    add_captions=add_captions,
                    captions_mode=args.captions_mode,
                    captions_language=settings.account_key,
                    project_title=str(args.title or "").strip(),
                    notify_telegram=(False if args.no_telegram else None),
                )
            if result.get("status") != "EDITED":
                console.print(f"[bold red]invideo AI Editor stopped: {result.get('status')}[/bold red]")
                console.print(result)
                return 1
            console.print("[bold green]invideo AI Editor finished![/bold green]")
            console.print(result)
            return 0
        result = run_editor_pipeline(
            settings,
            db,
            media_paths=[Path(p) for p in args.media] if args.media else None,
            voice_paths=[Path(p) for p in args.voice] if args.voice else None,
            custom_music_paths=[Path(p) for p in args.music_file] if args.music_file else None,
            text_instructions=([args.prompt] if str(args.prompt or "").strip() else None),
            viral_style=args.viral_style,
            source_mode=args.source,
            drive_category=str(args.drive_category or "").strip(),
            drive_folder_id=str(args.drive_folder or "").strip(),
            destination=args.destination,
            interactive_telegram=(False if args.no_telegram else None),
            intake_timeout_sec=int(args.timeout or 600),
            mock=bool(args.mock),
        )
        if result.get("status") == "CANCELLED":
            console.print("[bold yellow]Editor session cancelled by user.[/bold yellow]")
            console.print(result)
            return 0
        console.print("[bold green]AI Editor finished![/bold green]")
        console.print(result)
        return 0

    if args.command == "upload-reel":
        result = run_upload_reel_pipeline(
            settings,
            db,
            video_path=Path(args.video) if args.video else None,
            user_note=str(args.note or ""),
            interactive_telegram=(False if args.no_telegram else None),
            intake_timeout_sec=int(args.timeout or 600),
            is_trial=False if args.no_trial else None,
            dry_run=bool(args.dry_run),
            mock=bool(args.mock),
        )
        if result.get("status") in {"CANCELLED", "TIMEOUT"}:
            console.print(f"[bold yellow]Upload Reel ended: {result.get('status')}[/bold yellow]")
            console.print(result)
            return 0
        console.print("[bold green]Upload Reel finished![/bold green]")
        console.print(result)
        return 0

    if args.command == "skill-edit":
        from datetime import datetime, timezone
        from insta_agent.editing_skills import SkillRegistry, execute_skill_plan, plan_edit_with_gemini
        from insta_agent.upload_reel import _probe_video_streams

        src = Path(args.input)
        if not src.exists():
            console.print(f"[bold red]Input video not found:[/bold red] {src}")
            return 1
        out_dir = Path(args.output_dir) if args.output_dir else (
            base_settings.output_dir / f"skill_edit_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
        )
        req_slugs = [s.strip() for s in str(args.skills or "").split(",") if s.strip()]
        ff = resolve_ffmpeg_exe(base_settings)
        v_meta = _probe_video_streams(ff, src)
        reg = SkillRegistry()
        plan_res = plan_edit_with_gemini(
            base_settings,
            reg,
            user_prompt=str(args.prompt),
            video_meta=v_meta,
            requested_slugs=req_slugs,
            target_duration_sec=float(args.duration or 8.0),
            title_text=str(args.title or ""),
            caption_text=str(args.caption or ""),
            mock=bool(args.mock),
        )
        exec_res = execute_skill_plan(
            base_settings,
            input_video=src,
            plan=plan_res.plan,
            output_dir=out_dir,
            plan_result=plan_res,
        )
        console.print(
            {
                "passed": exec_res.passed,
                "output_mp4": str(exec_res.output_mp4),
                "repair_attempted": exec_res.repair_attempted,
                "repaired": exec_res.repaired,
                "elapsed_sec": exec_res.elapsed_sec,
                "planner_tokens": (plan_res.input_tokens, plan_res.output_tokens),
                "estimated_cost_usd": plan_res.estimated_cost_usd,
                "checks": [(c.name, c.passed, c.detail) for c in exec_res.validation.checks],
            }
        )
        return 0 if exec_res.passed else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
