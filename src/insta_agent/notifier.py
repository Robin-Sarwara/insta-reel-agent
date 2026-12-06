"""Optional Telegram Bot notifications for alerts, token warnings, and Reel previews."""

from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path
from typing import Literal

import httpx

from insta_agent.config import Settings
from insta_agent.models import AudioLyricAnalysis, AudioTrack, CriticScore, QuoteCandidate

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


def request_telegram_quote_selection(
    settings: Settings,
    pillar: str,
    candidates: list[tuple[QuoteCandidate, CriticScore]],
    *,
    round_num: int = 1,
    max_rounds: int = 3,
    timeout_sec: int = 600,
) -> tuple[Literal["pick", "more", "timeout"], int]:
    """Send 5 ranked quotes with inline buttons to Telegram and wait up to `timeout_sec`."""
    if not settings.has_telegram or not candidates:
        return "timeout", 0

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label

    header_label = "Mixed Categories" if pillar == "mixed" else f"'{pillar}'"
    lines = [
        f"[{settings.account_key.upper()}] Pick a quote ({header_label}, Round {round_num}/{max_rounds}):\n"
    ]
    for idx, (cand, score) in enumerate(candidates, start=1):
        payoff_txt = cand.payoff.strip()
        is_reveal = bool(payoff_txt) and not payoff_txt.startswith(("—", "-", "~"))
        badge = " [2-Part Reveal]" if is_reveal else ""
        item = f"{idx}. [{cand.pillar}] ({score.overall_score:.1f}⭐){badge}\n{cand.hook.strip()}"
        if payoff_txt:
            item += f"\n↳ {payoff_txt}"
        lines.append(item + "\n")
    hint = (
        f"Tap 1-{len(candidates)} or reply 1-{len(candidates)}"
        + (" / 'more'" if round_num < max_rounds else "")
        + f" within {wait_label} (auto-picks #1 on timeout)."
    )
    lines.append(hint)
    msg_text = "\n".join(lines)[:4000]

    all_btns = [{"text": str(i + 1), "callback_data": f"pick:{pick_id}:{i}"} for i in range(len(candidates))]
    keyboard: list[list[dict[str, str]]] = [all_btns[i : i + 5] for i in range(0, len(all_btns), 5)]
    if round_num < max_rounds:
        keyboard.append([{"text": f"🔄 {len(candidates)} More Quotes", "callback_data": f"more:{pick_id}"}])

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

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    text = str(msg.get("text") or "").strip().lower()
                    if text.isdigit():
                        choice_num = int(text)
                        if 1 <= choice_num <= len(candidates):
                            _clear_keyboard()
                            return "pick", choice_num - 1
                    elif text in {"more", "5 more", "10 more", "next", "reroll"} and round_num < max_rounds:
                        _clear_keyboard()
                        send_telegram_message(settings, f"🔄 Generating {len(candidates)} fresh quotes...")
                        return "more", 0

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
) -> tuple[Literal["pick", "more", "search", "timeout"], int, str]:
    """Send up to 3 playable song clips to Telegram and wait for pick, reroll, custom search, or timeout."""
    if not settings.has_telegram or not options:
        return "timeout", 0, ""

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label
    quote_preview = " ".join(quote_text.split())[:120]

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

        # Header summarizing the quote & song round
        round_desc = (
            f"Search: {search_label!r}"
            if search_label.strip()
            else f"Trending Picks (Round {round_num}/{max_rounds})"
        )
        clip_secs = max(1, int(round(clip_duration_sec)))
        header_msg = (
            f"🎧 [{settings.account_key.upper()}] Listen & pick the {clip_secs}s song lines ({round_desc})\n"
            f"Quote [{pillar}]: \"{quote_preview}\""
        )
        send_telegram_message(settings, header_msg)

        # Upload playable MP3 preview for each option
        fallback_text_lines: list[str] = []
        for idx, (track, analysis, preview_path) in enumerate(options, start=1):
            start_s = round(track.start_sec, 1)
            end_s = round(start_s + clip_duration_sec, 1)
            badge = " ✨ Native IG Audio Tag" if track.start_sec <= 2.5 else ""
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
            keyboard.append([{"text": "🔄 More Songs", "callback_data": f"songmore:{pick_id}"}])

        prompt_msg = (
            f"Tap 1-{len(options)}"
            + (", 🔄 More Songs" if round_num < max_rounds else "")
            + ", OR reply with any song/artist name (e.g. 'i met her again', 'alfaaz', 'atif aslam slowed') "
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
                        send_telegram_message(settings, "🔄 Searching Instagram for 3 more trending songs...")
                        return "more", 0, ""

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    raw_text = str(msg.get("text") or "").strip()
                    lower_text = raw_text.lower()
                    if lower_text.isdigit():
                        choice_num = int(lower_text)
                        if 1 <= choice_num <= len(options):
                            _clear_keyboard()
                            return "pick", choice_num - 1, ""
                    elif lower_text in {"more", "more songs", "next", "reroll"} and round_num < max_rounds:
                        _clear_keyboard()
                        send_telegram_message(settings, "🔄 Searching Instagram for 3 more trending songs...")
                        return "more", 0, ""
                    elif 2 <= len(raw_text) <= 60 and not raw_text.startswith("/"):
                        _clear_keyboard()
                        send_telegram_message(settings, f"🔍 Searching Instagram audio for '{raw_text}'...")
                        return "search", 0, raw_text

        _clear_keyboard()
        first_title = options[0][0].title
        send_telegram_message(
            settings,
            f"⏱️ No song pick in {wait_label} — auto-picking #1 ({first_title}) and rendering your Reel!",
        )
        return "timeout", 0, ""
