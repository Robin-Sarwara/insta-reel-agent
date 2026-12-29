"""Optional Telegram Bot notifications for alerts, token warnings, and Reel previews."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
import hashlib
import hmac
import json
import logging
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Callable, Literal, Sequence, TypeVar
from urllib.parse import quote_plus

import httpx

from insta_agent.audio import extract_ig_audio_id_from_text
from insta_agent.config import Settings
from insta_agent.models import AudioLyricAnalysis, AudioTrack, CriticScore, Language, Pillar, QuoteCandidate

logger = logging.getLogger(__name__)


def get_telegram_webhook_info(settings: Settings) -> dict:
    """Fetch current Telegram Bot webhook configuration via getWebhookInfo."""
    if not settings.has_telegram:
        return {}
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/getWebhookInfo"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                return dict(resp.json().get("result") or {})
    except Exception as exc:
        logger.debug("Telegram getWebhookInfo failed: %s", exc)
    return {}


def delete_telegram_webhook(settings: Settings, *, drop_pending_updates: bool = False) -> bool:
    """Remove any active Telegram webhook so long-polling getUpdates can run without 409 conflicts."""
    if not settings.has_telegram:
        return False
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/deleteWebhook"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, json={"drop_pending_updates": drop_pending_updates})
            return resp.status_code == 200 and bool(resp.json().get("ok"))
    except Exception as exc:
        logger.warning("Telegram deleteWebhook failed: %s", exc)
        return False


def set_telegram_webhook(
    settings: Settings,
    *,
    url: str = "",
    secret_token: str = "",
) -> bool:
    """Register Telegram Bot webhook URL for on-demand triggers."""
    target_url = (url or settings.telegram_webhook_url).strip()
    target_secret = (secret_token or settings.telegram_webhook_secret).strip()
    if not (settings.has_telegram and target_url):
        return False
    api_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/setWebhook"
    payload: dict[str, object] = {
        "url": target_url,
        "allowed_updates": ["message", "callback_query"],
    }
    if target_secret:
        payload["secret_token"] = target_secret
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(api_url, json=payload)
            if resp.status_code == 200 and resp.json().get("ok"):
                return True
            logger.warning("Telegram setWebhook returned %s: %s", resp.status_code, resp.text[:200])
            return False
    except Exception as exc:
        logger.warning("Telegram setWebhook failed: %s", exc)
        return False


@contextmanager
def telegram_polling_session(settings: Settings) -> Iterator[None]:
    """Temporarily pause any active Telegram webhook during getUpdates pickers and restore it on exit."""
    if not settings.has_telegram:
        yield
        return
    info = get_telegram_webhook_info(settings)
    saved_url = str(info.get("url") or "").strip()
    if saved_url:
        if delete_telegram_webhook(settings, drop_pending_updates=False):
            logger.info("Paused Telegram webhook (%s) for interactive polling.", saved_url)
    try:
        yield
    finally:
        restore_url = settings.telegram_webhook_url.strip() or saved_url
        if restore_url:
            if set_telegram_webhook(
                settings,
                url=restore_url,
                secret_token=settings.telegram_webhook_secret.strip(),
            ):
                logger.info("Restored Telegram webhook (%s).", restore_url)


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


def send_telegram_audio(
    settings: Settings,
    audio_path: Path,
    *,
    title: str,
    performer: str = "",
    caption: str = "",
    duration_sec: int = 7,
) -> bool:
    """Upload a playable MP3 audio clip preview to Telegram via sendAudio."""
    if not settings.has_telegram or not audio_path.exists():
        return False
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendAudio"
    data = {
        "chat_id": settings.telegram_chat_id,
        "title": title[:64],
        "duration": str(max(1, int(duration_sec))),
        "caption": caption[:1000],
    }
    if performer.strip():
        data["performer"] = performer.strip()[:64]
    try:
        with httpx.Client(timeout=45.0) as client:
            with audio_path.open("rb") as fh:
                resp = client.post(
                    url,
                    data=data,
                    files={"audio": (audio_path.name, fh, "audio/mpeg")},
                )
                if resp.status_code != 200:
                    logger.warning("Telegram sendAudio returned %s: %s", resp.status_code, resp.text[:200])
                    return False
                return True
    except Exception as exc:
        logger.warning("Telegram audio send failed: %s", exc)
        return False


def build_audio_picker_webapp_url(
    settings: Settings,
    *,
    quote_text: str = "",
    initial_query: str = "",
    ttl_sec: int = 1200,
) -> str | None:
    """Build a short-lived HMAC-signed URL for the Cloudflare IG Song Browser Telegram Mini App."""
    if not settings.has_audio_picker_webapp:
        return None
    exp = str(int(time.time()) + max(60, int(ttl_sec)))
    sig = hmac.new(
        settings.audio_picker_secret.strip().encode("utf-8"),
        exp.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    base = settings.audio_picker_url.strip().rstrip("/")
    return (
        f"{base}/song-picker?exp={exp}&sig={sig}"
        f"&q={quote_plus(initial_query.strip()[:60])}"
        f"&quote={quote_plus(' '.join(quote_text.split())[:140])}"
    )


def _download_telegram_media_file(
    client: httpx.Client,
    base_url: str,
    bot_token: str,
    file_id: str,
    out_path: Path,
) -> tuple[Path | None, str | None]:
    """Download a Telegram media/voice/audio file and return `(saved_path, error_code)`."""
    try:
        meta_resp = client.get(f"{base_url}/getFile", params={"file_id": file_id})
        if meta_resp.status_code != 200:
            desc = ""
            try:
                desc = str((meta_resp.json() or {}).get("description") or "").lower()
            except Exception:
                desc = meta_resp.text.lower()
            if "too big" in desc:
                return None, "too_big"
            return None, f"http_{meta_resp.status_code}"
        file_path = str(((meta_resp.json().get("result") or {}).get("file_path") or "")).strip()
        if not file_path:
            return None, "no_file_path"
        dl_url = f"https://api.telegram.org/file/bot{bot_token}/{file_path.lstrip('/')}"
        dl_resp = client.get(dl_url)
        if dl_resp.status_code == 200 and len(dl_resp.content) > 256:
            ext = Path(file_path).suffix or out_path.suffix
            final_path = out_path.with_suffix(ext) if ext else out_path
            final_path.parent.mkdir(parents=True, exist_ok=True)
            final_path.write_bytes(dl_resp.content)
            return final_path, None
        return None, f"dl_status_{dl_resp.status_code}"
    except Exception as exc:
        logger.warning("Telegram media download failed (%s): %s", file_id, exc)
        return None, "exception"


def _download_telegram_file(
    client: httpx.Client,
    base_url: str,
    bot_token: str,
    file_id: str,
    out_path: Path,
) -> Path | None:
    """Resolve and download a user-uploaded Telegram audio/voice file to `out_path`."""
    saved, _err = _download_telegram_media_file(client, base_url, bot_token, file_id, out_path)
    return saved


def _maybe_compress_for_telegram(video_path: Path, settings: Settings) -> tuple[Path, Path | None]:
    """Compress an oversized (>48 MB) MP4 before Telegram upload; returns (upload_path, temp_path_to_clean)."""
    try:
        if video_path.stat().st_size <= 48 * 1024 * 1024:
            return video_path, None
    except OSError:
        return video_path, None

    ffmpeg_exe: str | None = None
    try:
        from insta_agent.renderer import resolve_ffmpeg_exe

        ffmpeg_exe = resolve_ffmpeg_exe(settings)
    except Exception:
        ffmpeg_exe = shutil.which("ffmpeg")
    if not ffmpeg_exe:
        return video_path, None

    temp_path = video_path.parent / f".tg_compressed_{uuid.uuid4().hex[:6]}_{video_path.name}"
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(video_path),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "26",
        "-maxrate",
        "6M",
        "-bufsize",
        "12M",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(temp_path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if (
            proc.returncode == 0
            and temp_path.exists()
            and temp_path.stat().st_size > 0
            and temp_path.stat().st_size < video_path.stat().st_size
        ):
            return temp_path, temp_path
    except Exception as exc:
        logger.debug("Telegram pre-upload compression skipped: %s", exc)
    temp_path.unlink(missing_ok=True)
    return video_path, None


def send_telegram_video(
    settings: Settings,
    video_path: Path,
    caption: str = "",
    *,
    max_attempts: int = 4,
    retry_delays: Sequence[float] = (2.0, 4.0, 8.0),
    allow_r2_fallback: bool = True,
    notify_on_failure: bool = True,
) -> bool:
    """Upload a rendered MP4 preview to Telegram with retries, sendDocument & R2 fallbacks."""
    if not settings.has_telegram or not video_path.exists():
        return False

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    upload_path, temp_to_clean = _maybe_compress_for_telegram(video_path, settings)
    total_attempts = max(1, max_attempts)
    last_error = "unknown error"
    timeout_cfg = httpx.Timeout(connect=20.0, read=120.0, write=120.0, pool=20.0)

    try:
        for attempt in range(1, total_attempts + 1):
            try:
                with httpx.Client(timeout=timeout_cfg) as client:
                    with upload_path.open("rb") as fh:
                        resp = client.post(
                            f"{base_url}/sendVideo",
                            data={
                                "chat_id": settings.telegram_chat_id,
                                "caption": caption[:1000],
                                "supports_streaming": "true",
                            },
                            files={"video": (upload_path.name, fh, "video/mp4")},
                        )
                if resp.status_code == 200:
                    return True
                last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
                logger.warning(
                    "Telegram sendVideo attempt %d/%d failed (%s)",
                    attempt,
                    total_attempts,
                    last_error,
                )
                if resp.status_code in {400, 401, 403, 413}:
                    break
            except Exception as exc:
                last_error = str(exc)
                logger.warning(
                    "Telegram sendVideo attempt %d/%d failed: %s",
                    attempt,
                    total_attempts,
                    exc,
                )

            if attempt < total_attempts and retry_delays:
                delay = retry_delays[min(attempt - 1, len(retry_delays) - 1)]
                if delay > 0:
                    time.sleep(delay)

        # Fallback 1: sendDocument avoids video transcoding limits/drops on some Telegram edges.
        try:
            with httpx.Client(timeout=timeout_cfg) as client:
                with upload_path.open("rb") as fh:
                    resp = client.post(
                        f"{base_url}/sendDocument",
                        data={
                            "chat_id": settings.telegram_chat_id,
                            "caption": caption[:1000],
                        },
                        files={"document": (upload_path.name, fh, "video/mp4")},
                    )
            if resp.status_code == 200:
                return True
            last_error = f"sendDocument HTTP {resp.status_code}: {resp.text[:200]}"
            logger.warning("Telegram sendDocument fallback failed (%s)", last_error)
        except Exception as exc:
            last_error = f"sendDocument: {exc}"
            logger.warning("Telegram sendDocument fallback failed: %s", exc)

        # Fallback 2: upload to Cloudflare R2 and let Telegram fetch by URL or send a link.
        if allow_r2_fallback and settings.has_r2:
            try:
                from insta_agent.storage import R2Storage

                r2_url = R2Storage(settings).upload_video_file(upload_path)
                with httpx.Client(timeout=timeout_cfg) as client:
                    resp = client.post(
                        f"{base_url}/sendVideo",
                        data={
                            "chat_id": settings.telegram_chat_id,
                            "video": r2_url,
                            "caption": caption[:1000],
                            "supports_streaming": "true",
                        },
                    )
                if resp.status_code == 200:
                    return True
                logger.warning(
                    "Telegram URL sendVideo fallback returned HTTP %s: %s",
                    resp.status_code,
                    resp.text[:200],
                )
                link_msg = (
                    "🎬 Your Reel is ready! (Telegram upload timed out, download directly here):\n"
                    f"{r2_url}"
                )
                if caption.strip():
                    link_msg += f"\n\n{caption[:600]}"
                if send_telegram_message(settings, link_msg):
                    return True
            except Exception as exc:
                last_error = f"R2 fallback: {exc}"
                logger.warning("Telegram R2 fallback failed: %s", exc)

        # Fallback 3: never fail silently — report upload failure to the user.
        if notify_on_failure:
            try:
                size_mb = upload_path.stat().st_size / (1024 * 1024)
            except OSError:
                size_mb = 0.0
            send_telegram_message(
                settings,
                f"⚠️ Your Reel finished rendering ({size_mb:.1f} MB), but Telegram upload failed after "
                f"{total_attempts} attempts ({last_error[:180]}). Please try again.",
            )
        return False
    finally:
        if temp_to_clean is not None:
            temp_to_clean.unlink(missing_ok=True)


def request_telegram_quote_selection(
    settings: Settings,
    pillar: str,
    candidates: list[tuple[QuoteCandidate, CriticScore]],
    *,
    round_num: int = 1,
    max_rounds: int = 3,
    timeout_sec: int = 600,
) -> tuple[Literal["pick", "more", "custom", "cancel", "timeout"], int | str]:
    """Send ranked quotes + 'Write My Own Quote' to Telegram and wait up to `timeout_sec`."""
    if not settings.has_telegram or not candidates:
        return "timeout", 0

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label

    header_label = "Mixed (Peace + Happy + Sad)" if pillar == "mixed" else f"'{pillar}'"
    lines = [
        f"[{settings.account_key.upper()}] Pick a quote ({header_label}, Round {round_num}/{max_rounds}):\n"
    ]
    for idx, (cand, score) in enumerate(candidates, start=1):
        payoff_txt = cand.payoff.strip()
        is_rapid_list = ("|" in payoff_txt) and len([p for p in payoff_txt.split("|") if p.strip()]) >= 2
        is_reveal = bool(payoff_txt) and not payoff_txt.startswith(("—", "-", "~"))
        badge = " [Rapid List]" if is_rapid_list else (" [2-Part Reveal]" if is_reveal else "")
        item = f"{idx}. [{cand.pillar}] ({score.overall_score:.1f}⭐){badge}\n{cand.hook.strip()}"
        if payoff_txt:
            display_payoff = " → ".join(p.strip() for p in payoff_txt.split("|") if p.strip()) if is_rapid_list else payoff_txt
            item += f"\n↳ {display_payoff}"
        lines.append(item + "\n")
    hint = (
        f"Tap 1-{len(candidates)} or reply 1-{len(candidates)}"
        + (" / 'more'" if round_num < max_rounds else "")
        + f", OR tap ✍️ Write My Own Quote (auto-picks #1 in {wait_label})."
    )
    lines.append(hint)
    msg_text = "\n".join(lines)[:4000]

    all_btns = [{"text": str(i + 1), "callback_data": f"pick:{pick_id}:{i}"} for i in range(len(candidates))]
    keyboard: list[list[dict[str, str]]] = [all_btns[i : i + 5] for i in range(0, len(all_btns), 5)]
    if round_num < max_rounds:
        keyboard.append([{"text": f"🔄 {len(candidates)} More Quotes", "callback_data": f"more:{pick_id}"}])
    keyboard.append([{"text": "✍️ Write My Own Quote", "callback_data": f"custom:{pick_id}"}])
    keyboard.append([{"text": "❌ Cancel", "callback_data": f"qcancel:{pick_id}"}])

    with httpx.Client(timeout=35.0) as client:
        # 1. Drain any stale updates so we only react to replies after this prompt
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram drain updates skipped: %s", exc)

        # 2. Post numbered quotes + inline keyboard
        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": msg_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                logger.warning("Telegram picker sendMessage returned %s: %s", send_resp.status_code, send_resp.text[:200])
                return "timeout", 0
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram picker sendMessage failed: %s", exc)
            return "timeout", 0

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        # 3. Long-poll until user picks 1..N, requests more, or timeout expires
        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])
        awaiting_custom_quote = False

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception as exc:
                logger.debug("Telegram poll error: %s", exc)
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data.startswith(f"pick:{pick_id}:"):
                        try:
                            picked_idx = int(data.split(":")[-1])
                        except ValueError:
                            continue
                        if 0 <= picked_idx < len(candidates):
                            try:
                                client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": f"Picked #{picked_idx + 1}!"})
                            except Exception:
                                pass
                            _clear_keyboard()
                            return "pick", picked_idx
                    elif data == f"more:{pick_id}" and round_num < max_rounds:
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": f"Generating {len(candidates)} more..."})
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, f"🔄 Generating {len(candidates)} fresh quotes...")
                        return "more", 0
                    elif data == f"custom:{pick_id}":
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": "Type your quote in chat!"})
                        except Exception:
                            pass
                        _clear_keyboard()
                        awaiting_custom_quote = True
                        send_telegram_message(
                            settings,
                            "✍️ Send your quote now!\n(Tip: use '|' or a blank line for a 2-part reveal, e.g. 'Log poochte hain sukoon kya hai? | Pahadon ki subah.')",
                        )
                    elif data == f"qcancel:{pick_id}":
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": "Cancelled!"})
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", 0

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    raw_text = str(msg.get("text") or "").strip()
                    text = raw_text.lower()
                    if text in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", 0
                    if awaiting_custom_quote:
                        if raw_text and not raw_text.startswith("/"):
                            return "custom", raw_text
                        continue
                    if text.isdigit():
                        choice_num = int(text)
                        if 1 <= choice_num <= len(candidates):
                            _clear_keyboard()
                            return "pick", choice_num - 1
                    elif text in {"more", "5 more", "10 more", "next", "reroll"} and round_num < max_rounds:
                        _clear_keyboard()
                        send_telegram_message(settings, f"🔄 Generating {len(candidates)} fresh quotes...")
                        return "more", 0
                    elif len(raw_text) >= 12 and not raw_text.startswith("/"):
                        _clear_keyboard()
                        return "custom", raw_text

        _clear_keyboard()
        send_telegram_message(settings, f"⏱️ No reply in {wait_label} — auto-picking #1 and creating your Reel now!")
        return "timeout", 0


def request_telegram_song_selection(
    settings: Settings,
    quote_text: str,
    pillar: str,
    options: list[tuple[AudioTrack, AudioLyricAnalysis, Path | None]],
    *,
    round_num: int = 1,
    max_rounds: int = 3,
    timeout_sec: int = 300,
    search_label: str = "",
    clip_duration_sec: float = 7.0,
    download_dir: Path | None = None,
    initial_search_query: str = "",
    header_context: str = "",
) -> tuple[Literal["pick", "more", "search", "audio_id", "local_audio", "cancel", "timeout"], int, str]:
    """Send playable song clips + IG Song Browser WebApp + custom link/MP3 upload to Telegram."""
    if not settings.has_telegram or not options:
        return "timeout", 0, ""

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    quote_preview = " ".join(quote_text.split())[:120]
    dl_dir = download_dir or (settings.output_dir / "_tmp")

    with httpx.Client(timeout=35.0) as client:
        # Drain stale updates BEFORE sending clips so quick replies aren't dropped
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram drain updates skipped: %s", exc)

        # Header summarizing the quote & song round (+ optional IG Song Browser WebApp keyboard button)
        round_desc = (
            f"Search: {search_label!r}"
            if search_label.strip()
            else f"Trending Picks (Round {round_num}/{max_rounds})"
        )
        clip_secs = max(1, int(round(clip_duration_sec)))
        if header_context.strip():
            header_msg = (
                f"🎧 [{settings.account_key.upper()}] Listen & pick 1 of {len(options)} songs ({round_desc})\n"
                f"{header_context.strip()}"
            )
        else:
            header_msg = (
                f"🎧 [{settings.account_key.upper()}] Listen & pick the {clip_secs}s song lines ({round_desc})\n"
                f"Quote [{pillar}]: \"{quote_preview}\""
            )
        webapp_url = build_audio_picker_webapp_url(
            settings,
            quote_text=quote_text,
            initial_query=search_label or initial_search_query,
        )
        if webapp_url:
            try:
                client.post(
                    f"{base_url}/sendMessage",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "text": header_msg,
                        "reply_markup": {
                            "keyboard": [[{"text": "🎧 Open Song Browser (All Music)", "web_app": {"url": webapp_url}}]],
                            "resize_keyboard": True,
                            "one_time_keyboard": True,
                        },
                        "disable_web_page_preview": True,
                    },
                )
            except Exception as exc:
                logger.debug("WebApp header send failed (%s); falling back to plain header.", exc)
                send_telegram_message(settings, header_msg)
        else:
            send_telegram_message(settings, header_msg)

        # Upload playable MP3 preview for each option
        fallback_text_lines: list[str] = []
        for idx, (track, analysis, preview_path) in enumerate(options, start=1):
            start_s = round(track.start_sec, 1)
            end_s = round(start_s + clip_duration_sec, 1)
            if track.source == "ig_audio" and track.start_sec <= 2.5:
                badge = " ✨ Native IG Audio Tag"
            elif track.source == "ig_audio":
                badge = " 🎵 IG Audio"
            elif track.source == "itunes":
                badge = " 🍎 Apple Music"
            elif track.source == "deezer":
                badge = " 🎧 Deezer"
            else:
                badge = ""
            snippet = analysis.lyric_snippet.strip() or track.lyric_snippet.strip()
            snippet_line = f'🎵 "{snippet}"\n' if snippet else ""
            cap = (
                f"Option {idx}: {track.title} ({start_s:.1f}s–{end_s:.1f}s){badge}\n"
                f"{snippet_line}"
                f"Fit {analysis.mood_fit_score:.1f}⭐ | Quality {analysis.audio_quality_score:.1f}⭐\n"
                f"{track.preview_link or ''}"
            ).strip()
            sent_audio = False
            if preview_path is not None and preview_path.exists():
                sent_audio = send_telegram_audio(
                    settings,
                    preview_path,
                    title=f"{idx}. {track.title}",
                    performer=track.artist,
                    caption=cap,
                    duration_sec=clip_secs,
                )
            if not sent_audio:
                fallback_text_lines.append(cap)

        if fallback_text_lines:
            send_telegram_message(settings, "\n\n".join(fallback_text_lines))

        song_btns = [
            {"text": f"🎵 {i + 1}", "callback_data": f"song:{pick_id}:{i}"}
            for i in range(len(options))
        ]
        keyboard: list[list[dict[str, str]]] = [song_btns]
        if round_num < max_rounds:
            keyboard.append([{"text": f"🔄 {len(options)} More Songs", "callback_data": f"songmore:{pick_id}"}])
        keyboard.append([{"text": "❌ Cancel", "callback_data": f"songcancel:{pick_id}"}])

        prompt_msg = (
            f"Tap 1-{len(options)}"
            + (f", 🔄 {len(options)} More Songs" if round_num < max_rounds else "")
            + (", tap 🎧 Open Song Browser (All Music) below," if webapp_url else "")
            + " paste an Instagram audio link, type any song/artist name, OR attach an MP3 "
            + f"within {wait_label} (auto-picks #1 on timeout)."
        )

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": prompt_msg,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                logger.warning("Telegram song picker sendMessage returned %s: %s", send_resp.status_code, send_resp.text[:200])
                return "timeout", 0, ""
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram song picker sendMessage failed: %s", exc)
            return "timeout", 0, ""

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        def _send_confirm(msg_txt: str, remove_kb: bool = False) -> None:
            if remove_kb and webapp_url:
                try:
                    client.post(
                        f"{base_url}/sendMessage",
                        json={
                            "chat_id": settings.telegram_chat_id,
                            "text": msg_txt[:4000],
                            "reply_markup": {"remove_keyboard": True},
                            "disable_web_page_preview": True,
                        },
                    )
                    return
                except Exception:
                    pass
            send_telegram_message(settings, msg_txt)

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception as exc:
                logger.debug("Telegram song poll error: %s", exc)
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data.startswith(f"song:{pick_id}:"):
                        try:
                            picked_idx = int(data.split(":")[-1])
                        except ValueError:
                            continue
                        if 0 <= picked_idx < len(options):
                            try:
                                client.post(
                                    f"{base_url}/answerCallbackQuery",
                                    json={"callback_query_id": cb_id, "text": f"Selected Song #{picked_idx + 1}!"},
                                )
                            except Exception:
                                pass
                            _clear_keyboard()
                            return "pick", picked_idx, ""
                    elif data == f"songmore:{pick_id}" and round_num < max_rounds:
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Finding fresh trending songs..."},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, f"🔄 Searching Instagram for {len(options)} more trending songs...")
                        return "more", 0, ""
                    elif data == f"songcancel:{pick_id}":
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Cancelled!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        _send_confirm("🛑 Reel creation cancelled.", remove_kb=True)
                        return "cancel", 0, ""

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue

                    web_app = msg.get("web_app_data")
                    if web_app and web_app.get("data"):
                        try:
                            wa_payload = json.loads(str(web_app["data"]))
                        except (ValueError, TypeError):
                            wa_payload = {}
                        wa_aid = str(wa_payload.get("audio_id") or "").strip()
                        if wa_aid.isdigit() or wa_aid.startswith(("itunes_", "deezer_")):
                            wa_title = str(wa_payload.get("title") or wa_aid).strip()
                            wa_artist = str(wa_payload.get("artist") or "").strip()
                            wa_preview_url = str(wa_payload.get("preview_url") or "").strip()
                            wa_start = wa_payload.get("start_sec", -1)
                            _clear_keyboard()
                            _send_confirm(
                                f"✅ Selected via Song Browser: {wa_title} — building your Reel!",
                                remove_kb=True,
                            )
                            return (
                                "audio_id",
                                0,
                                json.dumps(
                                    {
                                        "audio_id": wa_aid,
                                        "start_sec": wa_start,
                                        "title": wa_title,
                                        "artist": wa_artist,
                                        "preview_url": wa_preview_url,
                                    }
                                ),
                            )

                    audio_obj = msg.get("audio") or msg.get("voice")
                    doc_obj = msg.get("document")
                    if not audio_obj and doc_obj:
                        doc_mime = str(doc_obj.get("mime_type") or "").lower()
                        doc_name = str(doc_obj.get("file_name") or "").lower()
                        if doc_mime.startswith("audio/") or doc_name.endswith((".mp3", ".m4a", ".wav", ".aac", ".ogg")):
                            audio_obj = doc_obj
                    if audio_obj and audio_obj.get("file_id"):
                        saved_file = _download_telegram_file(
                            client,
                            base_url,
                            settings.telegram_bot_token,
                            str(audio_obj["file_id"]),
                            dl_dir / f"tg_custom_{pick_id}.mp3",
                        )
                        if saved_file:
                            _clear_keyboard()
                            _send_confirm("✅ Custom audio file received! Preparing your Reel...", remove_kb=True)
                            return "local_audio", 0, str(saved_file)

                    raw_text = str(msg.get("text") or "").strip()
                    lower_text = raw_text.lower()
                    if lower_text in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        _send_confirm("🛑 Reel creation cancelled.", remove_kb=True)
                        return "cancel", 0, ""
                    ig_aid = extract_ig_audio_id_from_text(raw_text)
                    if ig_aid:
                        _clear_keyboard()
                        _send_confirm(f"✅ Fetching Instagram audio #{ig_aid}...", remove_kb=True)
                        return "audio_id", 0, json.dumps({"audio_id": ig_aid, "start_sec": -1})
                    if lower_text.isdigit():
                        choice_num = int(lower_text)
                        if 1 <= choice_num <= len(options):
                            _clear_keyboard()
                            return "pick", choice_num - 1, ""
                    elif lower_text in {"more", "more songs", "next", "reroll"} and round_num < max_rounds:
                        _clear_keyboard()
                        send_telegram_message(settings, f"🔄 Searching Instagram for {len(options)} more trending songs...")
                        return "more", 0, ""
                    elif 2 <= len(raw_text) <= 60 and not raw_text.startswith("/"):
                        _clear_keyboard()
                        send_telegram_message(settings, f"🔍 Searching IG + Apple Music + Deezer for '{raw_text}'...")
                        return "search", 0, raw_text

        _clear_keyboard()
        first_title = options[0][0].title
        send_telegram_message(
            settings,
            f"⏱️ No song pick in {wait_label} — auto-picking #1 ({first_title}) and rendering your Reel!",
        )
        return "timeout", 0, ""


_CATEGORY_OPTIONS: tuple[tuple[str, str, str], ...] = (
    ("mixed", "✨ Mixed (Peace + Happy + Sad)", "Mixed (Peace + Happy + Sad)"),
    ("peace", "🌿 Mind Peace & Happy", "Mind Peace & Happy"),
    ("relatable", "🏔️ Relatable / Escape", "Relatable / Escape"),
    ("sarcasm", "😏 Sarcasm / Dark Humor", "Sarcasm / Dark Humor"),
    ("love", "❤️ Love", "Love"),
    ("travel", "✈️ Travel & Peace", "Travel & Peace"),
    ("nostalgia", "🤝 Friends & Memories", "Friends & Memories"),
    ("motivational", "🔥 Motivation", "Motivation"),
    ("emotional", "🌧️ Emotional", "Emotional"),
    ("heartbreak", "💔 Heartbreak", "Heartbreak"),
    ("betrayal", "🗡️ Betrayal", "Betrayal"),
)

_CATEGORY_TEXT_ALIASES: dict[str, Pillar | None] = {
    "mixed": None,
    "mix": None,
    "all": None,
    "peace": "peace",
    "mindpeace": "peace",
    "mind peace": "peace",
    "calm": "peace",
    "happy": "peace",
    "sukoon": "peace",
    "lyrics": "lyrics",
    "lyric": "lyrics",
    "song": "lyrics",
    "songs": "lyrics",
    "song lyrics": "lyrics",
    "music": "lyrics",
    "relatable": "relatable",
    "escape": "relatable",
    "life": "relatable",
    "sarcasm": "sarcasm",
    "sarcastic": "sarcasm",
    "roast": "sarcasm",
    "darkhumor": "sarcasm",
    "humor": "sarcasm",
    "funny": "sarcasm",
    "love": "love",
    "heartbreak": "heartbreak",
    "sad": "heartbreak",
    "betrayal": "betrayal",
    "fake": "betrayal",
    "emotional": "emotional",
    "friends": "nostalgia",
    "friend": "nostalgia",
    "dost": "nostalgia",
    "memories": "nostalgia",
    "nostalgia": "nostalgia",
    "travel": "travel",
    "motivational": "motivational",
    "motivation": "motivational",
}


_LANGUAGE_OPTIONS: tuple[tuple[str, str, Language], ...] = (
    ("hi", "🇮🇳 Hindi / Hinglish", "hi"),
    ("en", "🇬🇧 English", "en"),
)

_LANGUAGE_TEXT_ALIASES: dict[str, Language] = {
    "hi": "hi",
    "hindi": "hi",
    "hinglish": "hi",
    "in": "hi",
    "en": "en",
    "eng": "en",
    "english": "en",
}

_CANCEL_TEXT_ALIASES: frozenset[str] = frozenset({
    "cancel",
    "/cancel",
    "stop",
    "/stop",
    "abort",
    "/abort",
    "exit",
    "quit",
    "cancel reel",
    "stop reel",
})


def request_telegram_language_selection(
    settings: Settings,
    *,
    default_language: Language = "hi",
    timeout_sec: int = 180,
) -> tuple[Literal["pick", "cancel", "timeout"], Language]:
    """Ask the user FIRST in Telegram whether today's Reel should be Hindi/Hinglish or English."""
    if not settings.has_telegram:
        return "timeout", default_language

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    default_lbl = "Hindi / Hinglish" if default_language == "hi" else "English"

    msg_text = (
        f"🌐 [{settings.account_key.upper()}] Which language quotes / lyrics do you want today?\n\n"
        f"Tap a button or reply 'hindi' / 'english' within {wait_label} (defaults to {default_lbl})."
    )
    keyboard = [
        [{"text": label, "callback_data": f"lang:{pick_id}:{key}"} for key, label, _val in _LANGUAGE_OPTIONS],
        [{"text": "❌ Cancel", "callback_data": f"langcancel:{pick_id}"}],
    ]
    label_by_key = {key: label for key, label, _val in _LANGUAGE_OPTIONS}
    val_by_key = {key: val for key, _label, val in _LANGUAGE_OPTIONS}

    with httpx.Client(timeout=35.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram language drain skipped: %s", exc)

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": msg_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                logger.warning("Telegram language sendMessage returned %s: %s", send_resp.status_code, send_resp.text[:200])
                return "timeout", default_language
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram language sendMessage failed: %s", exc)
            return "timeout", default_language

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception as exc:
                logger.debug("Telegram language poll error: %s", exc)
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data.startswith(f"lang:{pick_id}:"):
                        key = data.split(":")[-1]
                        if key in val_by_key:
                            chosen_lang = val_by_key[key]
                            clean_lbl = label_by_key[key]
                            try:
                                client.post(
                                    f"{base_url}/answerCallbackQuery",
                                    json={"callback_query_id": cb_id, "text": f"Language: {clean_lbl}!"},
                                )
                            except Exception:
                                pass
                            _clear_keyboard()
                            send_telegram_message(settings, f"✅ Language: {clean_lbl}!")
                            return "pick", chosen_lang
                    elif data == f"langcancel:{pick_id}":
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Cancelled!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", default_language

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    raw_text = str(msg.get("text") or "").strip().lower()
                    if raw_text in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", default_language
                    if raw_text in _LANGUAGE_TEXT_ALIASES:
                        chosen_lang = _LANGUAGE_TEXT_ALIASES[raw_text]
                        clean_lbl = label_by_key[chosen_lang]
                        _clear_keyboard()
                        send_telegram_message(settings, f"✅ Language: {clean_lbl}!")
                        return "pick", chosen_lang

        _clear_keyboard()
        send_telegram_message(settings, f"⏱️ No language selected in {wait_label} — defaulting to {default_lbl}!")
        return "timeout", default_language


ReelMode = Literal["lyrics", "quotes", "story"]

_REEL_TYPE_OPTIONS: tuple[tuple[ReelMode, str], ...] = (
    ("lyrics", "🎵 Music Lyrics Reel"),
    ("quotes", "✍️ Quotes Reel"),
    ("story", "📖 Comic Story (Drive)"),
)

_REEL_TYPE_TEXT_ALIASES: dict[str, ReelMode] = {
    "lyrics": "lyrics",
    "lyric": "lyrics",
    "music": "lyrics",
    "song": "lyrics",
    "songs": "lyrics",
    "music lyrics": "lyrics",
    "song lyrics": "lyrics",
    "lyrical": "lyrics",
    "1": "lyrics",
    "quotes": "quotes",
    "quote": "quotes",
    "text": "quotes",
    "shayari": "quotes",
    "2": "quotes",
    "story": "story",
    "stories": "story",
    "comic": "story",
    "comics": "story",
    "comic story": "story",
    "comic stories": "story",
    "series": "story",
    "3": "story",
}

_LYRICS_CATEGORY_OPTIONS: tuple[tuple[str, str, str], ...] = (
    ("mixed", "✨ Mixed / Top Iconic", "Mixed / Top Iconic"),
    ("heartbreak", "💔 Sad / Heartbreak", "Sad / Heartbreak"),
    ("love", "❤️ Love / Romantic", "Love / Romantic"),
    ("peace", "🌿 Peace / Calm", "Peace / Calm"),
    ("motivational", "🔥 Motivation", "Motivation"),
    ("emotional", "🌧️ Emotional / Deep", "Emotional / Deep"),
    ("travel", "✈️ Travel / Escape", "Travel / Escape"),
    ("nostalgia", "🤝 Nostalgia / Memories", "Nostalgia / Memories"),
)

_LYRICS_CATEGORY_TEXT_ALIASES: dict[str, Pillar | None] = {
    "mixed": None,
    "mix": None,
    "all": None,
    "iconic": None,
    "top": None,
    "sad": "heartbreak",
    "heartbreak": "heartbreak",
    "breakup": "heartbreak",
    "love": "love",
    "romantic": "love",
    "romance": "love",
    "peace": "peace",
    "calm": "peace",
    "happy": "peace",
    "sukoon": "peace",
    "mind peace": "peace",
    "motivation": "motivational",
    "motivational": "motivational",
    "gym": "motivational",
    "emotional": "emotional",
    "deep": "emotional",
    "travel": "travel",
    "escape": "travel",
    "road": "travel",
    "nostalgia": "nostalgia",
    "memories": "nostalgia",
    "friends": "nostalgia",
}


def request_telegram_reel_type_selection(
    settings: Settings,
    *,
    language: Language | None = None,
    default_type: ReelMode = "quotes",
    timeout_sec: int = 180,
) -> tuple[Literal["pick", "cancel", "timeout"], ReelMode]:
    """Ask the user in Telegram whether to generate a Music Lyrics Reel or a Quotes Reel."""
    if not settings.has_telegram:
        return "timeout", default_type

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    lang_tag = (
        f" · {'English' if language == 'en' else 'Hindi'}"
        if language is not None
        else ""
    )
    default_lbl = (
        "Comic Story (Drive)"
        if default_type == "story"
        else ("Music Lyrics Reel" if default_type == "lyrics" else "Quotes Reel")
    )

    msg_text = (
        f"🎬 [{settings.account_key.upper()}{lang_tag}] What type of Reel do you want to create?\n\n"
        f"Tap a button or reply 'lyrics' / 'quotes' / 'story' within {wait_label} (defaults to {default_lbl})."
    )
    keyboard = [
        [{"text": label, "callback_data": f"rtype:{pick_id}:{key}"} for key, label in _REEL_TYPE_OPTIONS[:2]],
        [{"text": label, "callback_data": f"rtype:{pick_id}:{key}"} for key, label in _REEL_TYPE_OPTIONS[2:]],
        [{"text": "❌ Cancel", "callback_data": f"rtypecancel:{pick_id}"}],
    ]
    label_by_key = {key: label for key, label in _REEL_TYPE_OPTIONS}

    with httpx.Client(timeout=35.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram reel type drain skipped: %s", exc)

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": msg_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                logger.warning("Telegram reel type sendMessage returned %s: %s", send_resp.status_code, send_resp.text[:200])
                return "timeout", default_type
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram reel type sendMessage failed: %s", exc)
            return "timeout", default_type

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception as exc:
                logger.debug("Telegram reel type poll error: %s", exc)
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data.startswith(f"rtype:{pick_id}:"):
                        key = data.split(":")[-1]
                        if key in label_by_key:
                            chosen_type: ReelMode = key  # type: ignore[assignment]
                            clean_lbl = label_by_key[key]
                            try:
                                client.post(
                                    f"{base_url}/answerCallbackQuery",
                                    json={"callback_query_id": cb_id, "text": f"Reel Type: {clean_lbl}!"},
                                )
                            except Exception:
                                pass
                            _clear_keyboard()
                            send_telegram_message(settings, f"✅ Reel Type: {clean_lbl}!")
                            return "pick", chosen_type
                    elif data == f"rtypecancel:{pick_id}":
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Cancelled!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", default_type

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    raw_text = str(msg.get("text") or "").strip().lower()
                    if raw_text in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", default_type
                    if raw_text in _REEL_TYPE_TEXT_ALIASES:
                        chosen_type = _REEL_TYPE_TEXT_ALIASES[raw_text]
                        clean_lbl = label_by_key[chosen_type]
                        _clear_keyboard()
                        send_telegram_message(settings, f"✅ Reel Type: {clean_lbl}!")
                        return "pick", chosen_type

        _clear_keyboard()
        send_telegram_message(settings, f"⏱️ No Reel type selected in {wait_label} — defaulting to {default_lbl}!")
        return "timeout", default_type


MusicChoice = Literal["none", "add"]

_MUSIC_MODE_OPTIONS: tuple[tuple[MusicChoice, str], ...] = (
    ("none", "🔇 No Music (Add in IG App)"),
    ("add", "🎵 Add Music (Pick Song)"),
)

_MUSIC_MODE_TEXT_ALIASES: dict[str, MusicChoice] = {
    "no": "none",
    "none": "none",
    "no music": "none",
    "nomusic": "none",
    "silent": "none",
    "mute": "none",
    "muted": "none",
    "skip": "none",
    "without music": "none",
    "1": "none",
    "yes": "add",
    "add": "add",
    "music": "add",
    "song": "add",
    "songs": "add",
    "add music": "add",
    "with music": "add",
    "2": "add",
}


def request_telegram_music_mode_selection(
    settings: Settings,
    *,
    default_choice: MusicChoice = "none",
    timeout_sec: int = 180,
) -> tuple[Literal["pick", "cancel", "timeout"], MusicChoice]:
    """Ask the user in Telegram Chat Only mode whether to add music or keep the Reel silent."""
    if not settings.has_telegram:
        return "timeout", default_choice

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    default_lbl = "No Music (Silent)" if default_choice == "none" else "Add Music"

    msg_text = (
        f"🔇 [{settings.account_key.upper()}] Telegram Chat Only — do you want music added to this Reel?\n\n"
        f"Tap 🔇 No Music (Silent — add any official song inside the Instagram app) or 🎵 Add Music, "
        f"or reply 'no' / 'music' within {wait_label} (defaults to {default_lbl})."
    )
    keyboard = [
        [{"text": label, "callback_data": f"musmode:{pick_id}:{key}"}]
        for key, label in _MUSIC_MODE_OPTIONS
    ] + [[{"text": "❌ Cancel", "callback_data": f"muscancel:{pick_id}"}]]

    def _confirm_msg(choice: MusicChoice) -> str:
        if choice == "none":
            return (
                "🔇 No Music selected — rendering your silent Reel for Telegram now! "
                "(You can add any official IG song directly in the Instagram app.)"
            )
        return "🎧 Music requested! Searching trending IG + Apple Music + Deezer songs & slicing previews..."

    with httpx.Client(timeout=35.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram music mode drain skipped: %s", exc)

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": msg_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                logger.warning("Telegram music mode sendMessage returned %s: %s", send_resp.status_code, send_resp.text[:200])
                return "timeout", default_choice
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram music mode sendMessage failed: %s", exc)
            return "timeout", default_choice

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception as exc:
                logger.debug("Telegram music mode poll error: %s", exc)
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data.startswith(f"musmode:{pick_id}:"):
                        key = data.split(":")[-1]
                        if key in ("none", "add"):
                            chosen_choice: MusicChoice = "none" if key == "none" else "add"
                            toast = "No Music (Silent)!" if chosen_choice == "none" else "Add Music!"
                            try:
                                client.post(
                                    f"{base_url}/answerCallbackQuery",
                                    json={"callback_query_id": cb_id, "text": toast},
                                )
                            except Exception:
                                pass
                            _clear_keyboard()
                            send_telegram_message(settings, _confirm_msg(chosen_choice))
                            return "pick", chosen_choice
                    elif data == f"muscancel:{pick_id}":
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Cancelled!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", default_choice

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    raw_text = str(msg.get("text") or "").strip().lower()
                    if raw_text in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", default_choice
                    if raw_text in _MUSIC_MODE_TEXT_ALIASES:
                        chosen_choice = _MUSIC_MODE_TEXT_ALIASES[raw_text]
                        _clear_keyboard()
                        send_telegram_message(settings, _confirm_msg(chosen_choice))
                        return "pick", chosen_choice

        _clear_keyboard()
        send_telegram_message(settings, f"⏱️ No music option chosen in {wait_label} — defaulting to {default_lbl}!")
        return "timeout", default_choice


_ChoiceT = TypeVar("_ChoiceT")


def _run_telegram_choice_picker(
    settings: Settings,
    *,
    pick_id: str,
    msg_text: str,
    keyboard: list[list[dict[str, str]]],
    cancel_callback_data: str,
    default_value: _ChoiceT,
    timeout_msg: str,
    on_callback: Callable[[str], tuple[_ChoiceT, str, str] | None],
    on_text: Callable[[str], tuple[_ChoiceT, str] | None],
    timeout_sec: int = 120,
) -> tuple[Literal["pick", "cancel", "timeout"], _ChoiceT]:
    """Shared inline-keyboard + text polling helper for simple Telegram selection steps."""
    if not settings.has_telegram:
        return "timeout", default_value

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    with httpx.Client(timeout=35.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram picker drain skipped: %s", exc)

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": msg_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                logger.warning("Telegram picker sendMessage returned %s: %s", send_resp.status_code, send_resp.text[:200])
                return "timeout", default_value
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram picker sendMessage failed: %s", exc)
            return "timeout", default_value

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception as exc:
                logger.debug("Telegram picker poll error: %s", exc)
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data == cancel_callback_data:
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": "Cancelled!"})
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", default_value
                    parsed_cb = on_callback(data)
                    if parsed_cb is not None:
                        chosen_val, toast, confirm_txt = parsed_cb
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": toast})
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, confirm_txt)
                        return "pick", chosen_val

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    raw_text = str(msg.get("text") or "").strip().lower()
                    if raw_text in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", default_value
                    parsed_txt = on_text(raw_text)
                    if parsed_txt is not None:
                        chosen_val, confirm_txt = parsed_txt
                        _clear_keyboard()
                        send_telegram_message(settings, confirm_txt)
                        return "pick", chosen_val

        _clear_keyboard()
        send_telegram_message(settings, timeout_msg)
        return "timeout", default_value


BgMediaMode = Literal["video", "image", "mix"]

_BG_TYPE_LABELS: dict[BgMediaMode, str] = {
    "video": "🎬 Videos",
    "image": "🖼️ Images",
    "mix": "✨ Mix (Video + Image)",
}

_BG_TYPE_TEXT_ALIASES: dict[str, BgMediaMode] = {
    "video": "video",
    "videos": "video",
    "vid": "video",
    "v": "video",
    "1": "video",
    "image": "image",
    "images": "image",
    "img": "image",
    "photo": "image",
    "photos": "image",
    "pic": "image",
    "2": "image",
    "mix": "mix",
    "mixed": "mix",
    "both": "mix",
    "3": "mix",
}


def request_telegram_bg_type_selection(
    settings: Settings,
    *,
    default_mode: BgMediaMode = "video",
    timeout_sec: int = 120,
) -> tuple[Literal["pick", "cancel", "timeout"], BgMediaMode]:
    """Ask the user whether they want Videos, Images, or Mix as the Reel background."""
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    default_lbl = _BG_TYPE_LABELS[default_mode]

    msg_text = (
        f"🎨 [{settings.account_key.upper()}] Choose Background Type for your Reel:\n\n"
        f"Tap 🎬 Videos, 🖼️ Images, or ✨ Mix (Video + Image), or reply 'video' / 'image' / 'mix' "
        f"within {wait_label} (defaults to {default_lbl})."
    )
    keyboard = [
        [
            {"text": "🎬 Videos", "callback_data": f"bgtype:{pick_id}:video"},
            {"text": "🖼️ Images", "callback_data": f"bgtype:{pick_id}:image"},
        ],
        [{"text": "✨ Mix (Video + Image)", "callback_data": f"bgtype:{pick_id}:mix"}],
        [{"text": "❌ Cancel", "callback_data": f"bgtypecancel:{pick_id}"}],
    ]

    def _on_cb(data: str) -> tuple[BgMediaMode, str, str] | None:
        if not data.startswith(f"bgtype:{pick_id}:"):
            return None
        key = data.split(":")[-1]
        if key in _BG_TYPE_LABELS:
            mode: BgMediaMode = key  # type: ignore[assignment]
            lbl = _BG_TYPE_LABELS[mode]
            return mode, f"Background: {lbl}!", f"✅ Background Type: {lbl}!"
        return None

    def _on_txt(raw_text: str) -> tuple[BgMediaMode, str] | None:
        mode = _BG_TYPE_TEXT_ALIASES.get(raw_text)
        if mode is None:
            return None
        lbl = _BG_TYPE_LABELS[mode]
        return mode, f"✅ Background Type: {lbl}!"

    return _run_telegram_choice_picker(
        settings,
        pick_id=pick_id,
        msg_text=msg_text,
        keyboard=keyboard,
        cancel_callback_data=f"bgtypecancel:{pick_id}",
        default_value=default_mode,
        timeout_msg=f"⏱️ No background type selected in {wait_label} — defaulting to {default_lbl}!",
        on_callback=_on_cb,
        on_text=_on_txt,
        timeout_sec=timeout_sec,
    )


def request_telegram_bg_count_selection(
    settings: Settings,
    *,
    bg_mode: BgMediaMode = "video",
    default_count: int = 3,
    timeout_sec: int = 120,
) -> tuple[Literal["pick", "cancel", "timeout"], int]:
    """Ask the user whether they want 1 background or multiple (2–6) backgrounds."""
    safe_default = max(1, min(6, int(default_count)))
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    mode_lbl = _BG_TYPE_LABELS[bg_mode]

    if bg_mode == "image":
        keyboard = [
            [
                {"text": "🖼️ 1 Image", "callback_data": f"bgcnt:{pick_id}:1"},
                {"text": "🖼️🖼️ Multiple Images (3)", "callback_data": f"bgcnt:{pick_id}:3"},
            ],
            [
                {"text": "2 Images", "callback_data": f"bgcnt:{pick_id}:2"},
                {"text": "4 Images", "callback_data": f"bgcnt:{pick_id}:4"},
            ],
            [{"text": "❌ Cancel", "callback_data": f"bgcntcancel:{pick_id}"}],
        ]
    elif bg_mode == "mix":
        keyboard = [
            [
                {"text": "✨ 2 Mixed (1 Vid + 1 Img)", "callback_data": f"bgcnt:{pick_id}:2"},
                {"text": "✨ 3 Mixed (2 Vid + 1 Img)", "callback_data": f"bgcnt:{pick_id}:3"},
            ],
            [
                {"text": "✨ 4 Mixed (2 Vid + 2 Img)", "callback_data": f"bgcnt:{pick_id}:4"},
                {"text": "1 Single Scene", "callback_data": f"bgcnt:{pick_id}:1"},
            ],
            [{"text": "❌ Cancel", "callback_data": f"bgcntcancel:{pick_id}"}],
        ]
    else:
        keyboard = [
            [
                {"text": "🎬 1 Video", "callback_data": f"bgcnt:{pick_id}:1"},
                {"text": "🎬🎬 Multiple Videos (3)", "callback_data": f"bgcnt:{pick_id}:3"},
            ],
            [
                {"text": "2 Videos", "callback_data": f"bgcnt:{pick_id}:2"},
                {"text": "4 Videos", "callback_data": f"bgcnt:{pick_id}:4"},
            ],
            [{"text": "❌ Cancel", "callback_data": f"bgcntcancel:{pick_id}"}],
        ]

    msg_text = (
        f"🎞️ [{settings.account_key.upper()} · {mode_lbl}] Single background or multiple?\n\n"
        f"Tap a button or type a count from 1 to 6 (e.g. '1', '3', '5') within {wait_label} "
        f"(defaults to {safe_default})."
    )

    def _fmt_confirm(cnt: int) -> str:
        noun = "clip" if bg_mode == "video" else ("image" if bg_mode == "image" else "mixed scene")
        return f"✅ Background Count: {cnt} {noun}{'s' if cnt > 1 else ''}!"

    def _on_cb(data: str) -> tuple[int, str, str] | None:
        if not data.startswith(f"bgcnt:{pick_id}:"):
            return None
        try:
            cnt = int(data.split(":")[-1])
        except ValueError:
            return None
        if 1 <= cnt <= 6:
            return cnt, f"{cnt} background{'s' if cnt > 1 else ''}!", _fmt_confirm(cnt)
        return None

    def _on_txt(raw_text: str) -> tuple[int, str] | None:
        if raw_text in {"single", "one"}:
            return 1, _fmt_confirm(1)
        if raw_text in {"multiple", "multi", "many"}:
            cnt = max(3, safe_default)
            return cnt, _fmt_confirm(cnt)
        if raw_text in {"auto", "default"}:
            return safe_default, _fmt_confirm(safe_default)
        m = re.match(r"^\s*([1-6])\s*(?:videos?|vids?|images?|imgs?|photos?|clips?|scenes?|mixed|mix)?\s*$", raw_text)
        if m:
            cnt = int(m.group(1))
            return cnt, _fmt_confirm(cnt)
        return None

    return _run_telegram_choice_picker(
        settings,
        pick_id=pick_id,
        msg_text=msg_text,
        keyboard=keyboard,
        cancel_callback_data=f"bgcntcancel:{pick_id}",
        default_value=safe_default,
        timeout_msg=f"⏱️ No background count selected in {wait_label} — defaulting to {safe_default}!",
        on_callback=_on_cb,
        on_text=_on_txt,
        timeout_sec=timeout_sec,
    )


def request_telegram_duration_selection(
    settings: Settings,
    *,
    default_sec: float = 7.5,
    timeout_sec: int = 120,
) -> tuple[Literal["pick", "cancel", "timeout"], float | None]:
    """Ask the user to pick a preset Reel duration or type a custom length (4–60s)."""
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    auto_rounded = max(4, round(default_sec))

    msg_text = (
        f"⏱️ [{settings.account_key.upper()}] How long should this Reel be?\n\n"
        f"Tap a length below OR type custom seconds between 4 and 60 (e.g. '8', '12', '18s', '25') "
        f"within {wait_label} (defaults to Auto ~{default_sec:.1f}s)."
    )
    keyboard = [
        [
            {"text": f"⚡ Auto (~{auto_rounded}s)", "callback_data": f"rdur:{pick_id}:auto"},
            {"text": "⏱️ 6s", "callback_data": f"rdur:{pick_id}:6"},
            {"text": "⏱️ 8s", "callback_data": f"rdur:{pick_id}:8"},
        ],
        [
            {"text": "⏱️ 10s", "callback_data": f"rdur:{pick_id}:10"},
            {"text": "⏱️ 14s", "callback_data": f"rdur:{pick_id}:14"},
            {"text": "⏱️ 20s", "callback_data": f"rdur:{pick_id}:20"},
        ],
        [{"text": "❌ Cancel", "callback_data": f"rdurcancel:{pick_id}"}],
    ]

    def _on_cb(data: str) -> tuple[float | None, str, str] | None:
        if not data.startswith(f"rdur:{pick_id}:"):
            return None
        val_str = data.split(":")[-1]
        if val_str == "auto":
            return None, f"Auto (~{default_sec:.1f}s)", f"⚡ Reel Length: Auto (~{default_sec:.1f}s)!"
        try:
            dur = round(min(60.0, max(4.0, float(val_str))), 1)
        except ValueError:
            return None
        return dur, f"Length: {dur:.1f}s", f"⏱️ Reel Length set to {dur:.1f}s!"

    def _on_txt(raw_text: str) -> tuple[float | None, str] | None:
        if raw_text in {"auto", "default"}:
            return None, f"⚡ Reel Length: Auto (~{default_sec:.1f}s)!"
        m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:s|sec|secs|second|seconds)?\s*$", raw_text)
        if not m:
            return None
        raw_val = float(m.group(1))
        if raw_val <= 0:
            return None
        dur = round(min(60.0, max(4.0, raw_val)), 1)
        return dur, f"⏱️ Reel Length set to {dur:.1f}s!"

    return _run_telegram_choice_picker(
        settings,
        pick_id=pick_id,
        msg_text=msg_text,
        keyboard=keyboard,
        cancel_callback_data=f"rdurcancel:{pick_id}",
        default_value=None,
        timeout_msg=f"⏱️ No Reel length selected in {wait_label} — defaulting to Auto (~{default_sec:.1f}s)!",
        on_callback=_on_cb,
        on_text=_on_txt,
        timeout_sec=timeout_sec,
    )


def request_telegram_lyrics_category_selection(
    settings: Settings,
    *,
    language: Language | None = None,
    timeout_sec: int = 180,
) -> tuple[Literal["pick", "search", "cancel", "timeout"], Pillar | str | None]:
    """Ask the user which mood category of songs to fetch, OR let them search a song name directly."""
    if not settings.has_telegram:
        return "timeout", None

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    lang_name = "English" if language == "en" else "Hindi"
    lang_tag = f" · {lang_name}" if language is not None else ""

    msg_text = (
        f"🎵 [{settings.account_key.upper()}{lang_tag} · Music Lyrics] Which song category/mood do you want?\n\n"
        f"Tap a category below, tap 🔍 Search / Type Song Name, or reply with a mood (e.g. sad, love, peace) within {wait_label}.\n"
        f"Tap ❌ Cancel (or reply 'cancel') anytime to stop. On timeout, I'll pick Mixed / Top Iconic."
    )

    keyboard: list[list[dict[str, str]]] = [
        [{"text": _LYRICS_CATEGORY_OPTIONS[0][1], "callback_data": f"lcat:{pick_id}:{_LYRICS_CATEGORY_OPTIONS[0][0]}"}],
    ]
    rest = _LYRICS_CATEGORY_OPTIONS[1:]
    for i in range(0, len(rest), 2):
        row = [{"text": label, "callback_data": f"lcat:{pick_id}:{key}"} for key, label, _clean in rest[i : i + 2]]
        keyboard.append(row)
    keyboard.append([{"text": "🔍 Search / Type Song Name", "callback_data": f"lcatsearch:{pick_id}"}])
    keyboard.append([{"text": "❌ Cancel", "callback_data": f"lcatcancel:{pick_id}"}])

    label_by_key = {key: clean for key, _btn, clean in _LYRICS_CATEGORY_OPTIONS}

    with httpx.Client(timeout=35.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram lyrics category drain skipped: %s", exc)

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": msg_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                logger.warning("Telegram lyrics category sendMessage returned %s: %s", send_resp.status_code, send_resp.text[:200])
                return "timeout", None
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram lyrics category sendMessage failed: %s", exc)
            return "timeout", None

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])
        awaiting_song_query = False

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception as exc:
                logger.debug("Telegram lyrics category poll error: %s", exc)
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data.startswith(f"lcat:{pick_id}:"):
                        key = data.split(":")[-1]
                        if key in label_by_key:
                            chosen_mood: Pillar | None = None if key == "mixed" else key  # type: ignore[assignment]
                            clean_lbl = label_by_key[key]
                            try:
                                client.post(
                                    f"{base_url}/answerCallbackQuery",
                                    json={"callback_query_id": cb_id, "text": f"Lyrics Category: {clean_lbl}!"},
                                )
                            except Exception:
                                pass
                            _clear_keyboard()
                            send_telegram_message(
                                settings,
                                f"🎵 Lyrics Category: {clean_lbl}! Searching Top 5 {lang_name} songs & slicing previews for you to listen...",
                            )
                            return "pick", chosen_mood
                    elif data == f"lcatsearch:{pick_id}":
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Type song name in chat!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        awaiting_song_query = True
                        send_telegram_message(
                            settings,
                            "🔍 Type the song / artist name (or paste an Instagram audio link) now!\n(Send 'cancel' anytime to stop.)",
                        )
                    elif data == f"lcatcancel:{pick_id}":
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Cancelled!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", None

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    text_raw = str(msg.get("text") or "").strip()
                    raw_text = text_raw.lower()
                    if raw_text in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", None
                    if awaiting_song_query:
                        if text_raw and not text_raw.startswith("/"):
                            send_telegram_message(settings, f"🔍 Searching Instagram audio for '{text_raw}'...")
                            return "search", text_raw
                        continue
                    if raw_text in _LYRICS_CATEGORY_TEXT_ALIASES:
                        chosen_mood = _LYRICS_CATEGORY_TEXT_ALIASES[raw_text]
                        clean_lbl = label_by_key.get(chosen_mood or "mixed", raw_text.title())
                        _clear_keyboard()
                        send_telegram_message(
                            settings,
                            f"🎵 Lyrics Category: {clean_lbl}! Searching Top 5 {lang_name} songs & slicing previews for you to listen...",
                        )
                        return "pick", chosen_mood

        _clear_keyboard()
        send_telegram_message(
            settings,
            f"⏱️ No lyrics category selected in {wait_label} — searching Top 5 Mixed / Iconic songs automatically!",
        )
        return "timeout", None


def request_telegram_category_selection(
    settings: Settings,
    *,
    language: Language | None = None,
    timeout_sec: int = 180,
) -> tuple[Literal["pick", "custom", "cancel", "timeout"], Pillar | str | None]:
    """Ask the user which Reel category (or custom quote) they want in Telegram."""
    if not settings.has_telegram:
        return "timeout", None

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    lang_tag = (
        f" · {'English' if language == 'en' else 'Hindi'}"
        if language is not None
        else ""
    )

    msg_text = (
        f"📂 [{settings.account_key.upper()}{lang_tag} · Quotes] Which quote category do you want today?\n\n"
        f"Tap a category below, tap ✍️ Write My Own Quote, or reply with a category name within {wait_label}.\n"
        f"On timeout, I'll automatically generate Mixed (Peace + Happy + Sad)."
    )

    keyboard: list[list[dict[str, str]]] = [
        [{"text": _CATEGORY_OPTIONS[0][1], "callback_data": f"cat:{pick_id}:{_CATEGORY_OPTIONS[0][0]}"}],
    ]
    rest = _CATEGORY_OPTIONS[1:]
    for i in range(0, len(rest), 2):
        row = [{"text": label, "callback_data": f"cat:{pick_id}:{key}"} for key, label, _clean in rest[i : i + 2]]
        keyboard.append(row)
    keyboard.append([{"text": "✍️ Write My Own Quote", "callback_data": f"catcustom:{pick_id}"}])
    keyboard.append([{"text": "❌ Cancel", "callback_data": f"catcancel:{pick_id}"}])

    label_by_key = {key: clean for key, _btn, clean in _CATEGORY_OPTIONS}

    with httpx.Client(timeout=35.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram drain updates skipped: %s", exc)

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": msg_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                logger.warning("Telegram category sendMessage returned %s: %s", send_resp.status_code, send_resp.text[:200])
                return "timeout", None
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram category sendMessage failed: %s", exc)
            return "timeout", None

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])
        awaiting_custom_quote = False

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception as exc:
                logger.debug("Telegram category poll error: %s", exc)
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data.startswith(f"cat:{pick_id}:"):
                        key = data.split(":")[-1]
                        if key in label_by_key:
                            chosen_pillar: Pillar | None = None if key == "mixed" else key  # type: ignore[assignment]
                            clean_lbl = label_by_key[key]
                            try:
                                client.post(
                                    f"{base_url}/answerCallbackQuery",
                                    json={"callback_query_id": cb_id, "text": f"Category: {clean_lbl}!"},
                                )
                            except Exception:
                                pass
                            _clear_keyboard()
                            if chosen_pillar == "lyrics":
                                send_telegram_message(settings, "🎵 Category: Song Lyrics! Searching soulful songs & slicing previews for you to listen...")
                            else:
                                send_telegram_message(settings, f"✅ Category: {clean_lbl}! Generating 10 fresh quotes...")
                            return "pick", chosen_pillar
                    elif data == f"catcustom:{pick_id}":
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Type your quote in chat!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        awaiting_custom_quote = True
                        send_telegram_message(
                            settings,
                            "✍️ Send your quote now!\n(Tip: use '|' or a blank line for a 2-part reveal, e.g. 'Log poochte hain sukoon kya hai? | Pahadon ki subah.')",
                        )
                    elif data == f"catcancel:{pick_id}":
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Cancelled!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", None

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    text_raw = str(msg.get("text") or "").strip()
                    raw_text = text_raw.lower()
                    if raw_text in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel creation cancelled.")
                        return "cancel", None
                    if awaiting_custom_quote:
                        if text_raw and not text_raw.startswith("/"):
                            return "custom", text_raw
                        continue
                    if raw_text in _CATEGORY_TEXT_ALIASES:
                        chosen_pillar = _CATEGORY_TEXT_ALIASES[raw_text]
                        clean_lbl = label_by_key.get(chosen_pillar or "mixed", raw_text.title())
                        _clear_keyboard()
                        if chosen_pillar == "lyrics":
                            send_telegram_message(settings, "🎵 Category: Song Lyrics! Searching soulful songs & slicing previews for you to listen...")
                        else:
                            send_telegram_message(settings, f"✅ Category: {clean_lbl}! Generating 10 fresh quotes...")
                        return "pick", chosen_pillar

        _clear_keyboard()
        send_telegram_message(
            settings,
            f"⏱️ No category selected in {wait_label} — using Mixed (Peace + Happy + Sad) automatically!",
        )
        return "timeout", None


_EDITOR_START_ALIASES: frozenset[str] = frozenset({
    "start",
    "done",
    "go",
    "render",
    "edit now",
    "start editing",
    "finish",
})


def request_telegram_editor_intake(
    settings: Settings,
    *,
    work_dir: Path,
    timeout_sec: int = 600,
) -> tuple[Literal["ready", "cancel", "timeout"], dict[str, object]]:
    """Collect user-uploaded videos/images + Hindi/English voice notes or text edit instructions."""
    bundle: dict[str, object] = {
        "media_files": [],
        "voice_files": [],
        "custom_music_files": [],
        "text_notes": [],
    }
    if not settings.has_telegram:
        return "timeout", bundle

    work_dir.mkdir(parents=True, exist_ok=True)
    media_files: list[tuple[Literal["video", "image"], Path]] = []
    voice_files: list[Path] = []
    custom_music_files: list[Path] = []
    text_notes: list[str] = []

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label

    intro_text = (
        f"✂️ [{settings.account_key.upper()}] AI Multi-Agent Reel Editor Ready!\n\n"
        "Send everything you want in your Reel (within " + wait_label + "):\n"
        "1️⃣ Upload 1 or more **Videos** and/or **Photos** (up to 20MB per file)\n"
        "2️⃣ Record a **Voice Note** (in Hindi, Hinglish, or English) explaining how to edit, trim, color-grade, add subtitles, text overlays, or music\n"
        "3️⃣ And/or **Type your edit instructions** in text\n\n"
        "When you're ready, tap **🎬 Start Editing** (or reply `done` / `start`)."
    )
    keyboard = [
        [{"text": "🎬 Start Editing", "callback_data": f"edstart:{pick_id}"}],
        [{"text": "❌ Cancel", "callback_data": f"edcancel:{pick_id}"}],
    ]

    with httpx.Client(timeout=90.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram editor drain skipped: %s", exc)

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": intro_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                logger.warning("Telegram editor intake sendMessage failed: %s", send_resp.text[:200])
                return "timeout", bundle
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram editor intake error: %s", exc)
            return "timeout", bundle

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])

        def _handle_download_err(err_code: str | None) -> None:
            if err_code == "too_big":
                send_telegram_message(
                    settings,
                    "⚠️ That file exceeds Telegram's 20MB bot download limit. Please compress or trim it under 20MB and resend.",
                )
            else:
                send_telegram_message(settings, "⚠️ Couldn't download that file from Telegram. Please resend it.")

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception as exc:
                logger.debug("Telegram editor intake poll error: %s", exc)
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data == f"edstart:{pick_id}":
                        if not media_files:
                            try:
                                client.post(
                                    f"{base_url}/answerCallbackQuery",
                                    json={"callback_query_id": cb_id, "text": "Upload at least 1 video or photo first!"},
                                )
                            except Exception:
                                pass
                            continue
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Starting multi-agent Reel editing!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(
                            settings,
                            f"🚀 Received {len(media_files)} media file(s), {len(voice_files)} voice note(s), {len(text_notes)} note(s) — launching subagents!",
                        )
                        bundle["media_files"] = media_files
                        bundle["voice_files"] = voice_files
                        bundle["custom_music_files"] = custom_music_files
                        bundle["text_notes"] = text_notes
                        return "ready", bundle
                    if data == f"edcancel:{pick_id}":
                        try:
                            client.post(
                                f"{base_url}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Cancelled!"},
                            )
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Editor session cancelled.")
                        return "cancel", bundle

                msg = upd.get("message")
                if not msg:
                    continue
                msg_chat = str((msg.get("chat") or {}).get("id") or "")
                if msg_chat != target_chat:
                    continue

                caption = str(msg.get("caption") or "").strip()
                if caption:
                    text_notes.append(caption)

                video_obj = msg.get("video") or msg.get("video_note")
                if video_obj and video_obj.get("file_id"):
                    idx = sum(1 for k, _ in media_files if k == "video") + 1
                    saved, err = _download_telegram_media_file(
                        client,
                        base_url,
                        settings.telegram_bot_token,
                        str(video_obj["file_id"]),
                        work_dir / f"user_video_{idx}.mp4",
                    )
                    if saved:
                        media_files.append(("video", saved))
                        send_telegram_message(
                            settings,
                            f"✅ Video #{idx} received! Send more media, voice/text instructions, or tap 🎬 Start Editing.",
                        )
                    else:
                        _handle_download_err(err)
                    continue

                photos = msg.get("photo")
                if isinstance(photos, list) and photos:
                    best_photo = photos[-1]
                    if best_photo.get("file_id"):
                        idx = sum(1 for k, _ in media_files if k == "image") + 1
                        saved, err = _download_telegram_media_file(
                            client,
                            base_url,
                            settings.telegram_bot_token,
                            str(best_photo["file_id"]),
                            work_dir / f"user_photo_{idx}.jpg",
                        )
                        if saved:
                            media_files.append(("image", saved))
                            send_telegram_message(
                                settings,
                                f"✅ Photo #{idx} received! Send more media, voice/text instructions, or tap 🎬 Start Editing.",
                            )
                        else:
                            _handle_download_err(err)
                        continue

                voice_obj = msg.get("voice")
                if voice_obj and voice_obj.get("file_id"):
                    idx = len(voice_files) + 1
                    saved, err = _download_telegram_media_file(
                        client,
                        base_url,
                        settings.telegram_bot_token,
                        str(voice_obj["file_id"]),
                        work_dir / f"voice_note_{idx}.ogg",
                    )
                    if saved:
                        voice_files.append(saved)
                        send_telegram_message(
                            settings,
                            f"🎙️ Voice instruction #{idx} received! Upload more media/notes or tap 🎬 Start Editing.",
                        )
                    else:
                        _handle_download_err(err)
                    continue

                audio_obj = msg.get("audio")
                if audio_obj and audio_obj.get("file_id"):
                    idx = len(custom_music_files) + 1
                    saved, err = _download_telegram_media_file(
                        client,
                        base_url,
                        settings.telegram_bot_token,
                        str(audio_obj["file_id"]),
                        work_dir / f"user_audio_{idx}.mp3",
                    )
                    if saved:
                        custom_music_files.append(saved)
                        send_telegram_message(
                            settings,
                            f"🎵 Audio track #{idx} received! Tap 🎬 Start Editing when ready.",
                        )
                    else:
                        _handle_download_err(err)
                    continue

                doc_obj = msg.get("document")
                if doc_obj and doc_obj.get("file_id"):
                    doc_mime = str(doc_obj.get("mime_type") or "").lower()
                    doc_name = str(doc_obj.get("file_name") or "").lower()
                    if doc_mime.startswith("video/") or doc_name.endswith((".mp4", ".mov", ".m4v", ".webm")):
                        idx = sum(1 for k, _ in media_files if k == "video") + 1
                        saved, err = _download_telegram_media_file(
                            client,
                            base_url,
                            settings.telegram_bot_token,
                            str(doc_obj["file_id"]),
                            work_dir / f"user_doc_video_{idx}.mp4",
                        )
                        if saved:
                            media_files.append(("video", saved))
                            send_telegram_message(settings, f"✅ Video #{idx} received! Tap 🎬 Start Editing when ready.")
                        else:
                            _handle_download_err(err)
                        continue
                    if doc_mime.startswith("image/") or doc_name.endswith((".jpg", ".jpeg", ".png", ".webp")):
                        idx = sum(1 for k, _ in media_files if k == "image") + 1
                        saved, err = _download_telegram_media_file(
                            client,
                            base_url,
                            settings.telegram_bot_token,
                            str(doc_obj["file_id"]),
                            work_dir / f"user_doc_photo_{idx}.png",
                        )
                        if saved:
                            media_files.append(("image", saved))
                            send_telegram_message(settings, f"✅ Photo #{idx} received! Tap 🎬 Start Editing when ready.")
                        else:
                            _handle_download_err(err)
                        continue
                    if doc_mime.startswith("audio/") or doc_name.endswith((".mp3", ".ogg", ".oga", ".m4a", ".wav", ".aac")):
                        if "voice" in caption.lower() or "voice" in doc_name:
                            idx = len(voice_files) + 1
                            saved, err = _download_telegram_media_file(
                                client,
                                base_url,
                                settings.telegram_bot_token,
                                str(doc_obj["file_id"]),
                                work_dir / f"voice_doc_{idx}.ogg",
                            )
                            if saved:
                                voice_files.append(saved)
                                send_telegram_message(settings, f"🎙️ Voice instruction #{idx} received!")
                            else:
                                _handle_download_err(err)
                        else:
                            idx = len(custom_music_files) + 1
                            saved, err = _download_telegram_media_file(
                                client,
                                base_url,
                                settings.telegram_bot_token,
                                str(doc_obj["file_id"]),
                                work_dir / f"user_audio_{idx}.mp3",
                            )
                            if saved:
                                custom_music_files.append(saved)
                                send_telegram_message(settings, f"🎵 Audio file #{idx} received!")
                            else:
                                _handle_download_err(err)
                        continue

                raw_text = str(msg.get("text") or "").strip()
                lower_text = raw_text.lower()
                if lower_text in _CANCEL_TEXT_ALIASES:
                    _clear_keyboard()
                    send_telegram_message(settings, "🛑 Editor session cancelled.")
                    return "cancel", bundle
                if lower_text in _EDITOR_START_ALIASES:
                    if not media_files:
                        send_telegram_message(settings, "⚠️ Please upload at least 1 video or photo first!")
                        continue
                    _clear_keyboard()
                    send_telegram_message(
                        settings,
                        f"🚀 Received {len(media_files)} media file(s), {len(voice_files)} voice note(s), {len(text_notes)} note(s) — launching subagents!",
                    )
                    bundle["media_files"] = media_files
                    bundle["voice_files"] = voice_files
                    bundle["custom_music_files"] = custom_music_files
                    bundle["text_notes"] = text_notes
                    return "ready", bundle
                if raw_text and not raw_text.startswith("/"):
                    text_notes.append(raw_text)
                    send_telegram_message(
                        settings,
                        "📝 Edit instruction noted! Send more media/voice or tap 🎬 Start Editing.",
                    )

        _clear_keyboard()
        bundle["media_files"] = media_files
        bundle["voice_files"] = voice_files
        bundle["custom_music_files"] = custom_music_files
        bundle["text_notes"] = text_notes
        if media_files:
            send_telegram_message(
                settings,
                f"⏱️ Intake timer finished — starting edit with {len(media_files)} uploaded file(s)!",
            )
            return "ready", bundle
        send_telegram_message(settings, "⏱️ No media uploaded before timeout — editor session ended.")
        return "timeout", bundle


def request_telegram_creative_choice(
    settings: Settings,
    question: str,
    options: Sequence[str],
    *,
    default_index: int = 0,
    timeout_sec: int = 120,
) -> tuple[Literal["pick", "custom", "cancel", "timeout"], int | str]:
    """Ask a quality-enhancing question with clickable choices or free-text reply."""
    clean_opts = [str(o).strip() for o in options if str(o).strip()]
    if not clean_opts or not settings.has_telegram:
        return "timeout", max(0, default_index)

    safe_default = max(0, min(default_index, len(clean_opts) - 1))
    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label

    msg_text = (
        f"✨ [{settings.account_key.upper()}] Quick Quality Check:\n\n"
        f"{question.strip()}\n\n"
        f"Tap an option below, reply 1–{len(clean_opts)}, or type your own preference "
        f"within {wait_label} (defaults to '{clean_opts[safe_default]}')."
    )
    keyboard = [[{"text": opt, "callback_data": f"cc:{pick_id}:{idx}"}] for idx, opt in enumerate(clean_opts)]
    keyboard.append([{"text": "❌ Cancel", "callback_data": f"cccancel:{pick_id}"}])

    with httpx.Client(timeout=35.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception as exc:
            logger.debug("Telegram creative choice drain skipped: %s", exc)

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": msg_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                return "timeout", safe_default
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception:
            return "timeout", safe_default

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception:
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data.startswith(f"cc:{pick_id}:"):
                        try:
                            picked_idx = int(data.split(":")[-1])
                        except ValueError:
                            continue
                        if 0 <= picked_idx < len(clean_opts):
                            try:
                                client.post(
                                    f"{base_url}/answerCallbackQuery",
                                    json={"callback_query_id": cb_id, "text": clean_opts[picked_idx][:40]},
                                )
                            except Exception:
                                pass
                            _clear_keyboard()
                            send_telegram_message(settings, f"✅ Selected: {clean_opts[picked_idx]}")
                            return "pick", picked_idx
                    elif data == f"cccancel:{pick_id}":
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": "Cancelled!"})
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Editor session cancelled.")
                        return "cancel", safe_default

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    raw_text = str(msg.get("text") or "").strip()
                    lower_text = raw_text.lower()
                    if lower_text in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Editor session cancelled.")
                        return "cancel", safe_default
                    if lower_text.isdigit():
                        num = int(lower_text)
                        if 1 <= num <= len(clean_opts):
                            _clear_keyboard()
                            send_telegram_message(settings, f"✅ Selected: {clean_opts[num - 1]}")
                            return "pick", num - 1
                    if len(raw_text) >= 2 and not raw_text.startswith("/"):
                        _clear_keyboard()
                        send_telegram_message(settings, f"✅ Using your custom preference: {raw_text[:80]}")
                        return "custom", raw_text

        _clear_keyboard()
        send_telegram_message(settings, f"⏱️ No selection in {wait_label} — using '{clean_opts[safe_default]}'!")
        return "timeout", safe_default


def request_telegram_upload_reel_intake(
    settings: Settings,
    *,
    work_dir: Path,
    timeout_sec: int = 600,
) -> tuple[Literal["ready", "cancel", "timeout"], dict[str, object]]:
    """Ask the user to upload a ready Reel video in Telegram for caption/tag generation & IG publish."""
    bundle: dict[str, object] = {"video_path": None, "user_note": ""}
    if not settings.has_telegram:
        return "timeout", bundle

    work_dir.mkdir(parents=True, exist_ok=True)
    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label

    intro_text = (
        f"⬆️ [{settings.account_key.upper()}] Direct Reel Upload Agent Ready!\n\n"
        f"Send your finished Reel video (MP4/MOV up to 20MB within {wait_label}).\n"
        "• Optional: add a caption or reply with a quick note about the topic/vibe\n"
        "• I'll watch the Reel, write the best Instagram caption + hashtags for your review, and publish it straight to Instagram!"
    )
    keyboard = [[{"text": "❌ Cancel", "callback_data": f"upcancel:{pick_id}"}]]
    text_notes: list[str] = []

    with httpx.Client(timeout=90.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception:
            pass

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": intro_text,
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                return "timeout", bundle
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram upload intake error: %s", exc)
            return "timeout", bundle

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception:
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data == f"upcancel:{pick_id}":
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": "Cancelled!"})
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🛑 Reel upload cancelled.")
                        return "cancel", bundle

                msg = upd.get("message")
                if not msg:
                    continue
                msg_chat = str((msg.get("chat") or {}).get("id") or "")
                if msg_chat != target_chat:
                    continue

                raw_text = str(msg.get("text") or "").strip()
                if raw_text.lower() in _CANCEL_TEXT_ALIASES:
                    _clear_keyboard()
                    send_telegram_message(settings, "🛑 Reel upload cancelled.")
                    return "cancel", bundle

                cap_txt = str(msg.get("caption") or "").strip()
                if cap_txt:
                    text_notes.append(cap_txt)
                if raw_text and not raw_text.startswith("/"):
                    text_notes.append(raw_text)

                file_id: str | None = None
                ext = ".mp4"
                video_obj = msg.get("video") or msg.get("video_note")
                if video_obj and video_obj.get("file_id"):
                    file_id = str(video_obj["file_id"])
                else:
                    doc_obj = msg.get("document")
                    if doc_obj and doc_obj.get("file_id"):
                        doc_mime = str(doc_obj.get("mime_type") or "").lower()
                        doc_name = str(doc_obj.get("file_name") or "").lower()
                        if doc_mime.startswith("video/") or doc_name.endswith((".mp4", ".mov", ".m4v", ".webm")):
                            file_id = str(doc_obj["file_id"])
                            if doc_name.endswith(".mov"):
                                ext = ".mov"

                if file_id:
                    saved, err = _download_telegram_media_file(
                        client,
                        base_url,
                        settings.telegram_bot_token,
                        file_id,
                        work_dir / f"uploaded_reel{ext}",
                    )
                    if saved:
                        _clear_keyboard()
                        send_telegram_message(
                            settings,
                            "✅ Reel received! Watching your video & writing the best caption + hashtags...",
                        )
                        bundle["video_path"] = saved
                        bundle["user_note"] = " | ".join(text_notes).strip()
                        return "ready", bundle
                    if err == "too_big":
                        send_telegram_message(
                            settings,
                            "⚠️ That video exceeds Telegram's 20MB bot download limit. Please compress it under 20MB and resend.",
                        )
                    else:
                        send_telegram_message(settings, "⚠️ Couldn't download that video from Telegram. Please resend it.")

        _clear_keyboard()
        send_telegram_message(settings, f"⏱️ No Reel video uploaded in {wait_label} — cancelling upload.")
        return "timeout", bundle


def request_telegram_upload_caption_approval(
    settings: Settings,
    *,
    caption: str,
    hashtags: Sequence[str],
    visual_summary: str = "",
    timeout_sec: int = 180,
) -> tuple[Literal["publish", "reroll", "custom", "cancel", "timeout"], str]:
    """Show AI-generated caption + hashtags in Telegram and ask whether to publish, regenerate, customize, or cancel."""
    if not settings.has_telegram:
        return "timeout", ""

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    tags_line = " ".join(f"#{str(t).strip().lstrip('#')}" for t in hashtags if str(t).strip())
    secs_label = f"{max(1, round(timeout_sec / 60))} min" if timeout_sec >= 60 else f"{timeout_sec}s"

    parts = [f"✍️ [{settings.account_key.upper()}] AI Caption & Tags Ready!\n"]
    if visual_summary.strip():
        parts.append(f"🎥 What AI saw: {visual_summary.strip()}\n")
    parts.append(f"📝 Caption:\n{caption.strip()}\n")
    if tags_line:
        parts.append(f"🏷️ Hashtags:\n{tags_line}\n")
    parts.append(
        f"Tap 🚀 Publish to Instagram, tap 🔄 Regenerate, or reply with your own custom caption text (auto-publishes in {secs_label})."
    )
    msg_text = "\n".join(parts).strip()

    keyboard = [
        [{"text": "🚀 Publish to Instagram", "callback_data": f"uppub:{pick_id}"}],
        [{"text": "🔄 Regenerate Caption & Tags", "callback_data": f"upreroll:{pick_id}"}],
        [{"text": "❌ Cancel", "callback_data": f"upcapcancel:{pick_id}"}],
    ]

    with httpx.Client(timeout=45.0) as client:
        offset = 0
        try:
            drain = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 100})
            if drain.status_code == 200:
                results = drain.json().get("result") or []
                if results:
                    offset = int(results[-1]["update_id"]) + 1
        except Exception:
            pass

        sent_msg_id: int | None = None
        try:
            send_resp = client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": msg_text[:4000],
                    "reply_markup": {"inline_keyboard": keyboard},
                    "disable_web_page_preview": True,
                },
            )
            if send_resp.status_code != 200:
                return "timeout", ""
            sent_msg_id = (send_resp.json().get("result") or {}).get("message_id")
        except Exception as exc:
            logger.warning("Telegram upload approval sendMessage failed: %s", exc)
            return "timeout", ""

        def _clear_keyboard() -> None:
            if sent_msg_id is None:
                return
            try:
                client.post(
                    f"{base_url}/editMessageReplyMarkup",
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "message_id": sent_msg_id,
                        "reply_markup": {"inline_keyboard": []},
                    },
                )
            except Exception:
                pass

        deadline = time.monotonic() + max(timeout_sec, 1)
        target_chat = str(settings.telegram_chat_id).strip()
        allowed = json.dumps(["message", "callback_query"])

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            poll_sec = min(20, max(1, int(remaining)))
            try:
                upd_resp = client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": poll_sec, "allowed_updates": allowed},
                )
                if upd_resp.status_code != 200:
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                    continue
                updates = upd_resp.json().get("result") or []
            except Exception:
                time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                continue

            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                cb = upd.get("callback_query")
                if cb:
                    cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "")
                    if cb_chat != target_chat:
                        continue
                    data = str(cb.get("data") or "")
                    cb_id = str(cb.get("id") or "")
                    if data == f"uppub:{pick_id}":
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": "Publishing to Instagram!"})
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🚀 Publishing your Reel to Instagram now...")
                        return "publish", ""
                    if data == f"upreroll:{pick_id}":
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": "Writing a fresh caption..."})
                        except Exception:
                            pass
                        _clear_keyboard()
                        send_telegram_message(settings, "🔄 Generating a fresh caption & hashtag set...")
                        return "reroll", ""
                    if data == f"upcapcancel:{pick_id}":
                        try:
                            client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": "Cancelled!"})
                        except Exception:
                            pass
                        _clear_keyboard()
                        return "cancel", ""

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    raw_text = str(msg.get("text") or "").strip()
                    low = raw_text.lower()
                    if low in _CANCEL_TEXT_ALIASES:
                        _clear_keyboard()
                        return "cancel", ""
                    if low in {"publish", "ok", "yes", "go", "upload", "approve"}:
                        _clear_keyboard()
                        send_telegram_message(settings, "🚀 Publishing your Reel to Instagram now...")
                        return "publish", ""
                    if low in {"reroll", "retry", "regenerate", "more", "change"}:
                        _clear_keyboard()
                        send_telegram_message(settings, "🔄 Generating a fresh caption & hashtag set...")
                        return "reroll", ""
                    if len(raw_text) >= 2 and not raw_text.startswith("/"):
                        _clear_keyboard()
                        send_telegram_message(settings, "✏️ Using your custom caption & publishing to Instagram...")
                        return "custom", raw_text

        _clear_keyboard()
        send_telegram_message(settings, f"⏱️ No reply in {secs_label} — auto-publishing your Reel to Instagram now!")
        return "timeout", ""


def send_telegram_edit_rating_prompt(
    settings: Settings,
    *,
    account: str,
    pattern_id: int,
    subject_label: str,
    base_style: str,
    timeline_pattern: str,
    hero_skill: str,
    polish_skill: str,
    permalink: str = "",
) -> bool:
    """Send an always-on Telegram inline rating card (handled 24/7 by Cloudflare Worker)."""
    if not settings.has_telegram or pattern_id <= 0:
        return False
    acct = (account or "machines").strip().lower()
    link_line = f"\nLink: {permalink}" if permalink else ""
    text = (
        f"Rate Edit #{pattern_id} — {subject_label or 'Vehicle Edit'}\n"
        f"• Style: {base_style} ({timeline_pattern})\n"
        f"• Skills: {hero_skill or 'base'} + {polish_skill or 'none'}"
        f"{link_line}\n\n"
        "Tap a rating below (or tap Write Review to tell me what to fix — Smart Vision learns from every rating!):"
    )
    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "🌟 Excellent", "callback_data": f"editrate:{acct}:{pattern_id}:excellent"},
                {"text": "👍 Good", "callback_data": f"editrate:{acct}:{pattern_id}:good"},
            ],
            [
                {"text": "😐 Average", "callback_data": f"editrate:{acct}:{pattern_id}:average"},
                {"text": "👎 Worst (Block)", "callback_data": f"editrate:{acct}:{pattern_id}:worst"},
            ],
            [
                {"text": "✍️ Write Review", "callback_data": f"editrate:{acct}:{pattern_id}:review"},
            ],
        ]
    }
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                url,
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": text[:3900],
                    "disable_web_page_preview": True,
                    "reply_markup": reply_markup,
                },
            )
            if resp.status_code != 200:
                logger.warning("Telegram edit rating prompt failed (%s): %s", resp.status_code, resp.text[:200])
                return False
            return True
    except Exception as exc:
        logger.warning("Telegram edit rating prompt error: %s", exc)
        return False


def send_telegram_music_rating_prompt(
    settings: Settings,
    *,
    account: str,
    feedback_id: int,
    file_name: str,
    pillar: str,
    mood_hint: str,
    quote: str,
    song_title: str,
    song_artist: str = "",
    permalink: str = "",
) -> bool:
    """Send an always-on 24/7 Telegram BG music feedback card for RealSarcastic Reels."""
    if not settings.has_telegram or feedback_id <= 0:
        return False
    acct = (account or "hi").strip().lower()
    artist_part = f" — {song_artist}" if song_artist else ""
    quote_short = (quote or "").replace("\n", " ").strip()[:140]
    link_line = f"\nLink: {permalink}" if permalink else ""
    text = (
        f"🎵 Rate BG Music #{feedback_id} — RealSarcastic ({file_name})\n"
        f"• Song: {song_title}{artist_part}\n"
        f"• Mood: {pillar}" + (f" ({mood_hint})" if mood_hint else "") + "\n"
        f"• Quote: \"{quote_short}\""
        f"{link_line}\n\n"
        "How well did this song fit the Reel? (Your feedback trains the agent!)"
    )
    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "🌟 Excellent", "callback_data": f"musicrate:{acct}:{feedback_id}:excellent"},
                {"text": "👍 Good", "callback_data": f"musicrate:{acct}:{feedback_id}:good"},
            ],
            [
                {"text": "😐 Average", "callback_data": f"musicrate:{acct}:{feedback_id}:average"},
                {"text": "👎 Worst (This Mood)", "callback_data": f"musicrate:{acct}:{feedback_id}:worst"},
            ],
            [
                {"text": "🚫 Block Song (All Reels)", "callback_data": f"musicrate:{acct}:{feedback_id}:block_all"},
            ],
            [
                {"text": "🎵 Suggest Better Song", "callback_data": f"musicrate:{acct}:{feedback_id}:suggest"},
                {"text": "✍️ Write Review", "callback_data": f"musicrate:{acct}:{feedback_id}:review"},
            ],
        ]
    }
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                url,
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": text[:3900],
                    "disable_web_page_preview": True,
                    "reply_markup": reply_markup,
                },
            )
            if resp.status_code != 200:
                logger.warning("Telegram music rating prompt failed (%s): %s", resp.status_code, resp.text[:200])
                return False
            return True
    except Exception as exc:
        logger.warning("Telegram music rating prompt error: %s", exc)
        return False


def send_studio_progress(
    settings: Settings,
    *,
    project_id: str,
    stage_label: str,
    detail: str = "",
) -> bool:
    """Send a concise multi-agent studio stage update to Telegram (no chain-of-thought)."""
    if not settings.has_telegram:
        return False
    msg = f"[Studio {project_id}] {stage_label}" + (f" — {detail}" if detail else "")
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(
                url,
                json={"chat_id": settings.telegram_chat_id, "text": msg[:3900], "disable_web_page_preview": True},
            )
            return resp.status_code == 200
    except Exception as exc:
        logger.debug("Telegram studio progress failed: %s", exc)
        return False


def send_studio_result(
    settings: Settings,
    *,
    project_id: str,
    stage: str,
    style: str = "",
    skills_used: list[str] | None = None,
    qa_score: float | None = None,
    approved: bool = False,
    output_path: str = "",
    error_message: str = "",
) -> bool:
    """Send final multi-agent studio summary (and rendered MP4 when available) to Telegram."""
    if not settings.has_telegram:
        return False
    lines = [f"Studio Project: {project_id}", f"• Status: {stage}"]
    if style:
        lines.append(f"• Style: {style}")
    if skills_used:
        lines.append(f"• Techniques: {', '.join(skills_used[:8])}")
    if qa_score is not None:
        lines.append(f"• QA Score: {qa_score:.1f}/100 ({'Approved' if approved else 'Needs Review'})")
    if error_message:
        lines.append(f"• Error: {error_message[:300]}")
    caption = "\n".join(lines)[:1020]

    out_file = Path(output_path) if output_path else None
    if out_file and out_file.exists() and out_file.stat().st_size <= 49 * 1024 * 1024:
        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendVideo"
        try:
            with out_file.open("rb") as fh, httpx.Client(timeout=90.0) as client:
                resp = client.post(
                    url,
                    data={"chat_id": settings.telegram_chat_id, "caption": caption, "supports_streaming": "true"},
                    files={"video": (out_file.name, fh, "video/mp4")},
                )
                return resp.status_code == 200
        except Exception as exc:
            logger.warning("Telegram studio video send failed: %s", exc)

    return send_studio_progress(settings, project_id=project_id, stage_label=caption)


