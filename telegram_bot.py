"""Telegram bot transport for Jaanch and Madad (standard library only, long polling)."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections import deque
from typing import Any

import madad
from jaanch_engine import JaanchEngine, red_flags

MAX_TEXT_LENGTH = 2000
_DEFAULT_SEEN_IDS: deque[int] = deque(maxlen=2048)

BOT_MESSAGES = {
    "en": {
        "start": "Welcome to Jaanch & Madad.\nForward any suspicious SMS/WhatsApp message to check it, or tap /help if you already shared an OTP, sent money, or installed an app.",
        "help": "Tell me what happened (for example: 'I already sent it' or 'I shared my OTP'), or pick an option below:",
        "unsupported_media": "I can only check text messages right now. Please forward or paste the text of the message.",
        "too_long": "That message is too long (limit: 2000 characters). Please send a shorter excerpt.",
        "get_help_btn": "I already sent it / Get help",
    }
}

HELP_BUTTON_IDS = [
    "otp_shared",
    "money_sent",
    "apk_installed",
    "upi_collect",
    "sim_suspension",
]

POST_INCIDENT_PHRASES = (
    "i already sent it",
    "already sent it",
    "i shared my otp",
    "i gave otp",
    "maine otp de diya",
    "paise bhej diye",
)


def _is_group(chat: dict[str, Any]) -> bool:
    return chat.get("type") in ("group", "supergroup")


def _is_forwarded(message: dict[str, Any]) -> bool:
    return any(
        key in message
        for key in ("forward_origin", "forward_from", "forward_from_chat", "forward_sender_name")
    )


def _help_keyboard(language: str = "en") -> dict[str, Any]:
    rows = []
    for incident_id in HELP_BUTTON_IDS:
        payload = madad.respond_for_incident(incident_id, language=language)
        rows.append([{"text": payload["incident_name"], "callback_data": f"madad:{incident_id}"}])
    return {"inline_keyboard": rows}


def _format_jaanch_reply(result: dict[str, Any]) -> str:
    lines = [f"Verdict: {result['verdict']}", result["message"]]
    if result.get("claimed_service"):
        lines.append(f"Claimed service: {result['claimed_service']}")
    if result.get("official_domain"):
        lines.append(f"Official domain: {result['official_domain']}")
    if result.get("official_channel"):
        lines.append(f"Official channel: {result['official_channel']}")
    if result.get("red_flags"):
        lines.append(f"Red flags: {', '.join(result['red_flags'])}")
    if result.get("source_url"):
        lines.append(f"Source: {result['source_url']}")
    return "\n".join(lines)


def _format_madad_reply(result: dict[str, Any]) -> str:
    if result["status"] == "matched":
        lines = [f"{result['incident_name']}", result["message"]]
        for idx, step in enumerate(result["steps"], start=1):
            lines.append(f"{idx}. {step}")
        lines.append(result["what_next"])
        lines.append(f"Helpline: {result['helpline']} | {result['portal']}")
        if result.get("source_urls"):
            lines.append(f"Sources: {', '.join(result['source_urls'])}")
        return "\n".join(lines)
    return f"{result['message']}\n{result.get('question', '')}".strip()


def _madad_options_keyboard(result: dict[str, Any]) -> dict[str, Any] | None:
    options = result.get("options") or []
    if not options:
        return None
    return {
        "inline_keyboard": [
            [{"text": opt["label"], "callback_data": f"madad:{opt['id']}"}]
            for opt in options
        ]
    }


def handle_update(
    update: dict[str, Any],
    engine: JaanchEngine | None = None,
    client: Any = None,
    seen_updates: set[int] | deque[int] | None = None,
    language: str = "en",
) -> list[dict[str, Any]]:
    """Pure update handler returning Telegram Bot API actions without network calls."""
    seen = _DEFAULT_SEEN_IDS if seen_updates is None else seen_updates
    update_id = update.get("update_id")
    if isinstance(update_id, int):
        if update_id in seen:
            return []
        seen.append(update_id) if isinstance(seen, deque) else seen.add(update_id)

    actions: list[dict[str, Any]] = []

    if "callback_query" in update:
        cq = update["callback_query"]
        cq_id = cq.get("id", "")
        data = cq.get("data", "")
        chat_id = (cq.get("message") or {}).get("chat", {}).get("id")
        actions.append({"method": "answerCallbackQuery", "payload": {"callback_query_id": cq_id}})
        if chat_id is not None:
            if data == "jaanch:madad_menu":
                actions.append({
                    "method": "sendMessage",
                    "payload": {
                        "chat_id": chat_id,
                        "text": BOT_MESSAGES["en"]["help"],
                        "reply_markup": _help_keyboard(language),
                    },
                })
            elif data.startswith("madad:"):
                incident_id = data.split(":", 1)[1]
                if incident_id in madad.INCIDENTS_BY_ID:
                    res = madad.respond_for_incident(incident_id, language=language)
                    actions.append({
                        "method": "sendMessage",
                        "payload": {"chat_id": chat_id, "text": _format_madad_reply(res)},
                    })
        return actions

    message = update.get("message")
    if not isinstance(message, dict):
        return actions

    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if chat_id is None:
        return actions
    is_group = _is_group(chat)

    text = message.get("text") or message.get("caption")
    if not isinstance(text, str) or not text.strip():
        # Stickers, photos without caption, voice notes, etc.: no model call, no crash.
        if not is_group:
            actions.append({
                "method": "sendMessage",
                "payload": {"chat_id": chat_id, "text": BOT_MESSAGES["en"]["unsupported_media"]},
            })
        return actions

    if len(text) > MAX_TEXT_LENGTH:
        if not is_group:
            actions.append({
                "method": "sendMessage",
                "payload": {"chat_id": chat_id, "text": BOT_MESSAGES["en"]["too_long"]},
            })
        return actions

    stripped = text.strip()
    lowered = stripped.lower()

    if lowered.startswith("/start"):
        if not is_group:
            actions.append({
                "method": "sendMessage",
                "payload": {
                    "chat_id": chat_id,
                    "text": BOT_MESSAGES["en"]["start"],
                    "reply_markup": _help_keyboard(language),
                },
            })
        return actions

    if lowered.startswith("/help"):
        if not is_group:
            actions.append({
                "method": "sendMessage",
                "payload": {
                    "chat_id": chat_id,
                    "text": BOT_MESSAGES["en"]["help"],
                    "reply_markup": _help_keyboard(language),
                },
            })
        return actions

    if not is_group and any(phrase in lowered for phrase in POST_INCIDENT_PHRASES):
        res = madad.respond(stripped, language=language, client=client)
        payload: dict[str, Any] = {"chat_id": chat_id, "text": _format_madad_reply(res)}
        keyboard = _madad_options_keyboard(res) or _help_keyboard(language)
        payload["reply_markup"] = keyboard
        actions.append({"method": "sendMessage", "payload": payload})
        return actions

    # Group privacy: run the local rules first, so ordinary group chat is never sent to the API.
    if is_group and not red_flags(stripped)[0]:
        return []

    active_engine = engine or JaanchEngine(client=client)
    result = active_engine.check(stripped, language=language)

    # Group guard: reply only when a hard red flag is present.
    if is_group and not result.get("red_flags"):
        return []

    reply_payload: dict[str, Any] = {
        "chat_id": chat_id,
        "text": _format_jaanch_reply(result),
    }
    if result.get("verdict") == "red flags found" and not is_group:
        reply_payload["reply_markup"] = {
            "inline_keyboard": [[{"text": BOT_MESSAGES["en"]["get_help_btn"], "callback_data": "jaanch:madad_menu"}]]
        }
    actions.append({"method": "sendMessage", "payload": reply_payload})
    return actions


def _telegram_api(token: str, method: str, payload: dict[str, Any], timeout: float = 35.0) -> dict[str, Any]:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def run_polling(poll_timeout: int = 30) -> None:
    """Run long-polling loop using TELEGRAM_BOT_TOKEN from the environment."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN must be set in the environment.")

    engine = JaanchEngine()
    seen: deque[int] = deque(maxlen=2048)
    offset = 0

    while True:
        try:
            updates_resp = _telegram_api(
                token,
                "getUpdates",
                {"offset": offset, "timeout": poll_timeout},
                timeout=poll_timeout + 10,
            )
            for update in updates_resp.get("result", []):
                if isinstance(update.get("update_id"), int):
                    offset = max(offset, update["update_id"] + 1)
                # One failing update (e.g. a Param API error) must not stop the bot.
                try:
                    for action in handle_update(update, engine=engine, seen_updates=seen):
                        _telegram_api(token, action["method"], action["payload"])
                except Exception as error:
                    print(f"update failed: {type(error).__name__}", flush=True)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            time.sleep(2)


if __name__ == "__main__":
    run_polling()
