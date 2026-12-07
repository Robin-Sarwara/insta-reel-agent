"""Optional Telegram Bot notifications for alerts, token warnings, and Reel previews."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
import uuid
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

import httpx

from insta_agent.audio import extract_ig_audio_id_from_text
from insta_agent.config import Settings
from insta_agent.models import AudioLyricAnalysis, AudioTrack, CriticScore, Pillar, QuoteCandidate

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


def _download_telegram_file(
    client: httpx.Client,
    base_url: str,
    bot_token: str,
    file_id: str,
    out_path: Path,
) -> Path | None:
    """Resolve and download a user-uploaded Telegram audio/voice file to `out_path`."""
    try:
        meta_resp = client.get(f"{base_url}/getFile", params={"file_id": file_id})
        if meta_resp.status_code != 200:
            return None
        file_path = str(((meta_resp.json().get("result") or {}).get("file_path") or "")).strip()
        if not file_path:
            return None
        dl_url = f"https://api.telegram.org/file/bot{bot_token}/{file_path.lstrip('/')}"
        dl_resp = client.get(dl_url)
        if dl_resp.status_code == 200 and len(dl_resp.content) > 2000:
            ext = Path(file_path).suffix or out_path.suffix or ".mp3"
            final_path = out_path.with_suffix(ext)
            final_path.parent.mkdir(parents=True, exist_ok=True)
            final_path.write_bytes(dl_resp.content)
            return final_path
    except Exception as exc:
        logger.warning("Telegram file download failed (%s): %s", file_id, exc)
    return None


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
) -> tuple[Literal["pick", "more", "custom", "timeout"], int | str]:
    """Send ranked quotes + 'Write My Own Quote' to Telegram and wait up to `timeout_sec`."""
    if not settings.has_telegram or not candidates:
        return "timeout", 0

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label

    header_label = "Mixed (5 Relatable + 5 Mix)" if pillar == "mixed" else f"'{pillar}'"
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
        + f", OR tap ✍️ Write My Own Quote (auto-picks #1 in {wait_label})."
    )
    lines.append(hint)
    msg_text = "\n".join(lines)[:4000]

    all_btns = [{"text": str(i + 1), "callback_data": f"pick:{pick_id}:{i}"} for i in range(len(candidates))]
    keyboard: list[list[dict[str, str]]] = [all_btns[i : i + 5] for i in range(0, len(all_btns), 5)]
    if round_num < max_rounds:
        keyboard.append([{"text": f"🔄 {len(candidates)} More Quotes", "callback_data": f"more:{pick_id}"}])
    keyboard.append([{"text": "✍️ Write My Own Quote", "callback_data": f"custom:{pick_id}"}])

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

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    raw_text = str(msg.get("text") or "").strip()
                    text = raw_text.lower()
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
) -> tuple[Literal["pick", "more", "search", "audio_id", "local_audio", "timeout"], int, str]:
    """Send 3 playable song clips + IG Song Browser WebApp + custom link/MP3 upload to Telegram."""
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
                            "keyboard": [[{"text": "🎧 Open IG Song Browser", "web_app": {"url": webapp_url}}]],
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
            + (", tap 🎧 Open IG Song Browser below," if webapp_url else "")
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
                        send_telegram_message(settings, "🔄 Searching Instagram for 3 more trending songs...")
                        return "more", 0, ""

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
                        if wa_aid.isdigit():
                            wa_title = str(wa_payload.get("title") or wa_aid).strip()
                            wa_start = wa_payload.get("start_sec", -1)
                            _clear_keyboard()
                            _send_confirm(
                                f"✅ Selected via IG Song Browser: {wa_title} — building your Reel!",
                                remove_kb=True,
                            )
                            return (
                                "audio_id",
                                0,
                                json.dumps({"audio_id": wa_aid, "start_sec": wa_start, "title": wa_title}),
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


_CATEGORY_OPTIONS: tuple[tuple[str, str, str], ...] = (
    ("mixed", "✨ Mixed (5 Relatable + 5 Mix)", "Mixed (5 Relatable + 5 Mix)"),
    ("relatable", "🏔️ Relatable / Escape", "Relatable / Escape"),
    ("love", "❤️ Love", "Love"),
    ("heartbreak", "💔 Heartbreak", "Heartbreak"),
    ("betrayal", "🗡️ Betrayal", "Betrayal"),
    ("emotional", "🌧️ Emotional", "Emotional"),
    ("nostalgia", "🤝 Friends & Memories", "Friends & Memories"),
    ("travel", "✈️ Travel & Peace", "Travel & Peace"),
    ("motivational", "🔥 Motivation", "Motivation"),
)

_CATEGORY_TEXT_ALIASES: dict[str, Pillar | None] = {
    "mixed": None,
    "mix": None,
    "all": None,
    "relatable": "relatable",
    "escape": "relatable",
    "life": "relatable",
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
    "peace": "travel",
    "motivational": "motivational",
    "motivation": "motivational",
}


def request_telegram_category_selection(
    settings: Settings,
    *,
    timeout_sec: int = 180,
) -> tuple[Literal["pick", "custom", "timeout"], Pillar | str | None]:
    """Ask the user which Reel category (or custom quote) they want FIRST in Telegram."""
    if not settings.has_telegram:
        return "timeout", None

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    pick_id = uuid.uuid4().hex[:8]
    mins_label = max(1, round(timeout_sec / 60)) if timeout_sec >= 60 else f"{timeout_sec}s"
    wait_label = f"{mins_label} min" if isinstance(mins_label, int) else mins_label

    msg_text = (
        f"📂 [{settings.account_key.upper()}] Which Reel category do you want today?\n\n"
        f"Tap a category below, tap ✍️ Write My Own Quote, or reply with a category name within {wait_label}.\n"
        f"On timeout, I'll automatically generate Mixed (5 Relatable + 5 Mix)."
    )

    keyboard: list[list[dict[str, str]]] = [
        [{"text": _CATEGORY_OPTIONS[0][1], "callback_data": f"cat:{pick_id}:{_CATEGORY_OPTIONS[0][0]}"}],
    ]
    rest = _CATEGORY_OPTIONS[1:]
    for i in range(0, len(rest), 2):
        row = [{"text": label, "callback_data": f"cat:{pick_id}:{key}"} for key, label, _clean in rest[i : i + 2]]
        keyboard.append(row)
    keyboard.append([{"text": "✍️ Write My Own Quote", "callback_data": f"catcustom:{pick_id}"}])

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

                msg = upd.get("message")
                if msg:
                    msg_chat = str((msg.get("chat") or {}).get("id") or "")
                    if msg_chat != target_chat:
                        continue
                    text_raw = str(msg.get("text") or "").strip()
                    raw_text = text_raw.lower()
                    if awaiting_custom_quote:
                        if text_raw and not text_raw.startswith("/"):
                            return "custom", text_raw
                        continue
                    if raw_text in _CATEGORY_TEXT_ALIASES:
                        chosen_pillar = _CATEGORY_TEXT_ALIASES[raw_text]
                        clean_lbl = label_by_key.get(chosen_pillar or "mixed", raw_text.title())
                        _clear_keyboard()
                        send_telegram_message(settings, f"✅ Category: {clean_lbl}! Generating 10 fresh quotes...")
                        return "pick", chosen_pillar

        _clear_keyboard()
        send_telegram_message(
            settings,
            f"⏱️ No category selected in {wait_label} — using Mixed (5 Relatable + 5 Mix) automatically!",
        )
        return "timeout", None
