"""Optional Telegram Bot notifications for alerts, token warnings, and Reel previews."""

from __future__ import annotations

import logging
from pathlib import Path

import httpx

from insta_agent.config import Settings

logger = logging.getLogger(__name__)


def send_telegram_message(settings: Settings, text: str) -> bool:
    """Send a Telegram text notification; returns False silently if unconfigured."""
    if not settings.has_telegram:
        return False
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                url,
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": text[:4000],
                    "disable_web_page_preview": True,
                },
            )
            if resp.status_code != 200:
                logger.warning("Telegram sendMessage returned %s: %s", resp.status_code, resp.text[:200])
                return False
            return True
    except Exception as exc:
        logger.warning("Telegram notification failed: %s", exc)
        return False


def send_telegram_video(settings: Settings, video_path: Path, caption: str = "") -> bool:
    """Upload a rendered MP4 preview to Telegram if configured."""
    if not settings.has_telegram or not video_path.exists():
        return False
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendVideo"
    try:
        with httpx.Client(timeout=60.0) as client:
            with video_path.open("rb") as fh:
                resp = client.post(
                    url,
                    data={
                        "chat_id": settings.telegram_chat_id,
                        "caption": caption[:1000],
                    },
                    files={"video": (video_path.name, fh, "video/mp4")},
                )
                return resp.status_code == 200
    except Exception as exc:
        logger.warning("Telegram video send failed: %s", exc)
        return False
