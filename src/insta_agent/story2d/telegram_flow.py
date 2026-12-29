"""Interactive Telegram workflow for creating, reviewing, rendering & publishing 2D Story Reels."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import httpx

from insta_agent.config import Settings
from insta_agent.notifier import (
    send_telegram_message,
    send_telegram_video,
    telegram_polling_session,
)
from insta_agent.story2d.director import (
    STORY2D_CATEGORIES,
    generate_story2d_script,
    looks_like_topic_prompt,
)
from insta_agent.story2d.pipeline import (
    publish_story2d_result_to_instagram,
    run_story2d_pipeline,
)

logger = logging.getLogger(__name__)


def _drain_pending_updates(client: httpx.Client, base_url: str) -> int:
    try:
        resp = client.get(f"{base_url}/getUpdates", params={"timeout": 0, "limit": 50})
        if resp.status_code == 200:
            items = resp.json().get("result") or []
            if items:
                return int(items[-1]["update_id"]) + 1
    except Exception as exc:
        logger.debug("Drain updates skipped: %s", exc)
    return 0


def _send_interactive_message(
    client: httpx.Client,
    base_url: str,
    chat_id: str,
    text: str,
    buttons: list[list[dict[str, str]]] | None = None,
) -> int | None:
    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "text": str(text or "")[:4000],
        "disable_web_page_preview": True,
    }
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": buttons}
    try:
        resp = client.post(f"{base_url}/sendMessage", json=payload)
        if resp.status_code == 200:
            return int((resp.json().get("result") or {}).get("message_id") or 0) or None
        logger.warning("Telegram sendMessage returned %s: %s", resp.status_code, resp.text[:200])
    except Exception as exc:
        logger.warning("Telegram sendMessage error: %s", exc)
    return None


def _answer_cb(client: httpx.Client, base_url: str, cb_id: str, text: str = "") -> None:
    try:
        client.post(f"{base_url}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": text})
    except Exception:
        pass


def _clear_kb(client: httpx.Client, base_url: str, chat_id: str, message_id: int | None) -> None:
    if not message_id:
        return
    try:
        client.post(
            f"{base_url}/editMessageReplyMarkup",
            json={"chat_id": chat_id, "message_id": message_id, "reply_markup": {"inline_keyboard": []}},
        )
    except Exception:
        pass


def _poll_next_input(
    client: httpx.Client,
    base_url: str,
    owner_chat_id: str,
    offset: int,
    *,
    allowed_cb_prefixes: tuple[str, ...] = (),
    accept_text: bool = False,
    timeout_sec: int = 600,
) -> tuple[str, str, int | None, int]:
    """Wait for the owner's next matching callback button click or text message."""
    deadline = time.monotonic() + max(10, int(timeout_sec))
    cur_offset = offset
    while time.monotonic() < deadline:
        remaining = max(1, min(25, int(deadline - time.monotonic())))
        try:
            resp = client.get(
                f"{base_url}/getUpdates",
                params={"timeout": remaining, "offset": cur_offset, "allowed_updates": '["message","callback_query"]'},
                timeout=float(remaining + 10),
            )
            if resp.status_code != 200:
                time.sleep(1.5)
                continue
            updates = resp.json().get("result") or []
        except Exception as exc:
            logger.debug("Telegram poll error: %s", exc)
            time.sleep(1.5)
            continue

        for upd in updates:
            cur_offset = int(upd.get("update_id", cur_offset - 1)) + 1
            cb = upd.get("callback_query")
            if cb:
                cb_chat = str(((cb.get("message") or {}).get("chat") or {}).get("id") or (cb.get("from") or {}).get("id") or "").strip()
                if cb_chat != owner_chat_id:
                    continue
                cb_data = str(cb.get("data") or "")
                cb_msg_id = int((cb.get("message") or {}).get("message_id") or 0) or None
                if any(cb_data.startswith(pref) for pref in allowed_cb_prefixes):
                    _answer_cb(client, base_url, str(cb.get("id") or ""), "")
                    return "callback", cb_data, cb_msg_id, cur_offset
                _answer_cb(client, base_url, str(cb.get("id") or ""), "Please use the buttons below.")
                continue

            msg = upd.get("message")
            if accept_text and msg:
                m_chat = str((msg.get("chat") or {}).get("id") or "").strip()
                if m_chat != owner_chat_id:
                    continue
                txt = str(msg.get("text") or "").strip()
                if txt:
                    return "text", txt, int(msg.get("message_id") or 0) or None, cur_offset

    return "timeout", "", None, cur_offset


def _format_script_preview(title: str, script: str, duration_sec: int, *, is_ai: bool) -> str:
    source_tag = "🤖 AI-Generated Script" if is_ai else "✍️ Your Script"
    return (
        f"{source_tag} (~{duration_sec}s)\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 {title}\n\n"
        f"{script.strip()}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"Tap a button below to approve, regenerate, or edit!"
    )


def run_story2d_telegram_session(
    settings: Settings,
    *,
    mode: str = "auto",
    category: str = "relatable_funny",
    duration_sec: int = 45,
    language: str = "hi",
    art_mode: str = "pro",
    voice_engine: str = "auto",
    timeout_sec: int = 600,
    mock: bool = False,
) -> dict[str, Any]:
    """Run the full interactive Telegram flow for creating, approving, rendering & publishing a 2D Story Reel."""
    if not settings.has_telegram:
        raise RuntimeError("Telegram credentials (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID) are required.")

    base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    owner_chat_id = str(settings.telegram_chat_id).strip()
    eff_mode = "custom" if str(mode).strip().lower() == "custom" else "auto"
    cat_key = category if category in STORY2D_CATEGORIES else "relatable_funny"
    cat_label = STORY2D_CATEGORIES[cat_key]["label"]
    eff_dur = max(20, min(90, int(duration_sec or 45)))

    with telegram_polling_session(settings):
        with httpx.Client(timeout=30.0) as client:
            offset = _drain_pending_updates(client, base_url)
            current_script = ""
            current_title = "2D Story Reel"
            preferred_bgm = "auto"

            if eff_mode == "auto":
                _send_interactive_message(
                    client,
                    base_url,
                    owner_chat_id,
                    f"✨ Auto-generating a fresh ~{eff_dur}s {cat_label} 2D Animated Story script...",
                )
                gen = generate_story2d_script(
                    settings,
                    mode="auto",
                    category=cat_key,
                    target_duration_sec=eff_dur,
                    language=language,
                    mock=mock,
                )
                current_title = gen["title"]
                current_script = gen["script"]
                preferred_bgm = gen.get("bgm_mood") or "auto"
                _send_interactive_message(
                    client,
                    base_url,
                    owner_chat_id,
                    f"📜 Script ({cat_label} · ~{eff_dur}s)\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n"
                    f"📌 {current_title}\n\n{current_script}\n\n"
                    f"🎬 Rendering your 2D Animated Story Reel now (~1–3 min)...",
                )
            else:
                approved = False
                last_prompt = ""
                previous_scripts: list[str] = []
                is_ai_generated = False

                for _round in range(8):
                    _send_interactive_message(
                        client,
                        base_url,
                        owner_chat_id,
                        f"✍️ Send your FULL SCRIPT or just a TOPIC/IDEA PROMPT for your ~{eff_dur}s 2D Animated Story Reel!\n\n"
                        f"Examples:\n"
                        f"• Topic prompt: \"Indian dad when relatives visit home\"\n"
                        f"• Or paste your complete Hindi/English script directly.\n\n"
                        f"(Send 'cancel' anytime to stop)",
                    )
                    kind, val, _mid, offset = _poll_next_input(
                        client,
                        base_url,
                        owner_chat_id,
                        offset,
                        accept_text=True,
                        timeout_sec=timeout_sec,
                    )
                    if kind == "timeout":
                        _send_interactive_message(client, base_url, owner_chat_id, "⏰ Timed out waiting for your script/prompt. Session cancelled.")
                        return {"status": "TIMEOUT"}
                    if val.strip().lower() in {"cancel", "/cancel", "stop", "/stop"}:
                        _send_interactive_message(client, base_url, owner_chat_id, "🛑 2D Story Reel creation cancelled.")
                        return {"status": "CANCELLED"}

                    if looks_like_topic_prompt(val):
                        last_prompt = val.strip()
                        _send_interactive_message(
                            client,
                            base_url,
                            owner_chat_id,
                            f"✨ Writing a ~{eff_dur}s storytelling script based on your idea...",
                        )
                        gen = generate_story2d_script(
                            settings,
                            mode="prompt",
                            topic_prompt=last_prompt,
                            target_duration_sec=eff_dur,
                            language=language,
                            previous_scripts=previous_scripts,
                            mock=mock,
                        )
                        current_title = gen["title"]
                        current_script = gen["script"]
                        preferred_bgm = gen.get("bgm_mood") or "auto"
                        is_ai_generated = True
                    else:
                        last_prompt = ""
                        current_title = "Custom 2D Story"
                        current_script = val.strip()
                        preferred_bgm = "auto"
                        is_ai_generated = False

                    while True:
                        review_msg_id = _send_interactive_message(
                            client,
                            base_url,
                            owner_chat_id,
                            _format_script_preview(current_title, current_script, eff_dur, is_ai=is_ai_generated),
                            buttons=[
                                [{"text": "✅ Approve & Generate Reel", "callback_data": "s2d_flow:approve"}],
                                [{"text": "🔄 Regenerate Script", "callback_data": "s2d_flow:regen"}],
                                [{"text": "✍️ Type Own / New Prompt", "callback_data": "s2d_flow:retype"}],
                                [{"text": "❌ Cancel", "callback_data": "s2d_flow:cancel"}],
                            ],
                        )
                        r_kind, r_val, r_mid, offset = _poll_next_input(
                            client,
                            base_url,
                            owner_chat_id,
                            offset,
                            allowed_cb_prefixes=("s2d_flow:",),
                            accept_text=True,
                            timeout_sec=timeout_sec,
                        )
                        _clear_kb(client, base_url, owner_chat_id, r_mid or review_msg_id)
                        if r_kind == "timeout":
                            _send_interactive_message(client, base_url, owner_chat_id, "⏰ Timed out waiting for script approval. Session cancelled.")
                            return {"status": "TIMEOUT"}

                        if r_kind == "text":
                            low = r_val.strip().lower()
                            if low in {"cancel", "/cancel", "stop", "/stop"}:
                                _send_interactive_message(client, base_url, owner_chat_id, "🛑 2D Story Reel creation cancelled.")
                                return {"status": "CANCELLED"}
                            if low in {"approve", "ok", "yes", "go", "generate"}:
                                approved = True
                                break
                            # User directly typed a new script or topic prompt
                            if looks_like_topic_prompt(r_val):
                                last_prompt = r_val.strip()
                                previous_scripts.append(current_script)
                                _send_interactive_message(client, base_url, owner_chat_id, f"✨ Writing a fresh ~{eff_dur}s script for your new idea...")
                                gen = generate_story2d_script(
                                    settings,
                                    mode="prompt",
                                    topic_prompt=last_prompt,
                                    target_duration_sec=eff_dur,
                                    language=language,
                                    previous_scripts=previous_scripts,
                                    mock=mock,
                                )
                                current_title = gen["title"]
                                current_script = gen["script"]
                                preferred_bgm = gen.get("bgm_mood") or "auto"
                                is_ai_generated = True
                            else:
                                last_prompt = ""
                                current_title = "Custom 2D Story"
                                current_script = r_val.strip()
                                preferred_bgm = "auto"
                                is_ai_generated = False
                            continue

                        if r_val == "s2d_flow:approve":
                            approved = True
                            break
                        if r_val == "s2d_flow:cancel":
                            _send_interactive_message(client, base_url, owner_chat_id, "🛑 2D Story Reel creation cancelled.")
                            return {"status": "CANCELLED"}
                        if r_val == "s2d_flow:retype":
                            break
                        if r_val == "s2d_flow:regen":
                            previous_scripts.append(current_script)
                            _send_interactive_message(client, base_url, owner_chat_id, "🔄 Regenerating a fresher version of the script...")
                            gen = generate_story2d_script(
                                settings,
                                mode="prompt",
                                topic_prompt=last_prompt or current_script[:300],
                                target_duration_sec=eff_dur,
                                language=language,
                                previous_scripts=previous_scripts,
                                mock=mock,
                            )
                            current_title = gen["title"]
                            current_script = gen["script"]
                            preferred_bgm = gen.get("bgm_mood") or "auto"
                            is_ai_generated = True

                    if approved:
                        break

                if not approved:
                    _send_interactive_message(client, base_url, owner_chat_id, "🛑 Too many revisions — please trigger a new Reel anytime.")
                    return {"status": "CANCELLED"}

                _send_interactive_message(
                    client,
                    base_url,
                    owner_chat_id,
                    f"✅ Script approved! Rendering your ~{eff_dur}s 2D Animated Story Reel now (~1–3 min)...",
                )

            # Render the 2D Animated Story Reel
            res = run_story2d_pipeline(
                settings,
                current_script,
                handle="@realsarcastic3151",
                language=language,
                voice_gender="male",
                voice_engine=voice_engine,
                bgm_mood=preferred_bgm,
                art_mode=art_mode,
                narration_mode="narrator",
                target_duration_sec=eff_dur,
                fps=30,
                publish=False,
                mock=mock,
            )

            video_path = Path(str(res["video_path"]))
            tags = " ".join(f"#{str(t).lstrip('#')}" for t in (res.get("hashtags") or [])[:5])
            preview_caption = (
                f"🎨 {res.get('title', '2D Story Reel')} ({res.get('duration_sec', 0):.1f}s)\n\n"
                f"{res.get('caption', '')}\n{tags}"
            ).strip()
            send_telegram_video(settings, video_path, caption=preview_caption)

            deliv_msg_id = _send_interactive_message(
                client,
                base_url,
                owner_chat_id,
                "🎉 Your 2D Animated Story Reel is ready!\n\nWhere should I deliver / publish it?",
                buttons=[
                    [{"text": "✅ Keep in Telegram Only", "callback_data": "s2d_deliv:telegram_only"}],
                    [{"text": "😏 Upload to RealSarcastic IG", "callback_data": "s2d_deliv:realsarcastic"}],
                    [{"text": "👻 Upload to Katha Noir IG", "callback_data": "s2d_deliv:katha"}],
                    [{"text": "🏎️ Upload to Apex Editss IG", "callback_data": "s2d_deliv:apex"}],
                ],
            )
            d_kind, d_val, d_mid, offset = _poll_next_input(
                client,
                base_url,
                owner_chat_id,
                offset,
                allowed_cb_prefixes=("s2d_deliv:",),
                timeout_sec=timeout_sec,
            )
            _clear_kb(client, base_url, owner_chat_id, d_mid or deliv_msg_id)

            if d_kind != "callback" or d_val == "s2d_deliv:telegram_only":
                send_telegram_message(settings, "✅ Done! Your 2D Story Reel stays saved right here in Telegram.")
                return res

            chosen_channel = d_val.split(":", 1)[1]
            _send_interactive_message(
                client,
                base_url,
                owner_chat_id,
                f"📤 Uploading your 2D Story Reel to {chosen_channel.title()} Instagram now...",
            )
            pub_res = publish_story2d_result_to_instagram(
                settings,
                res,
                channel=chosen_channel,
                notify_telegram=True,
            )
            if pub_res.get("status") != "PUBLISHED":
                send_telegram_message(
                    settings,
                    f"⚠️ Upload failed: {pub_res.get('error', 'unknown error')}. Your video is still safe right above in Telegram!",
                )
            res.update(pub_res)
            return res
