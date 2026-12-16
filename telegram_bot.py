"""Telegram bot transport for Ruko, Sambhalo and Batao (standard library only, long polling)."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from collections import deque
from pathlib import Path
from typing import Any

import madad
import nazar
from embedding_client import _load_env
from jaanch_engine import MESSAGES as ENGINE_MESSAGES, JaanchEngine, red_flags

MAX_TEXT_LENGTH = 2000
_DEFAULT_SEEN_IDS: deque[int] = deque(maxlen=2048)

BOT_MESSAGES = {
    "en": {
        "start": "Hi, this is Ruko.\n\nForward me any message that feels off and I'll tell you what's wrong with it, before you tap or pay.\n\nAlready paid or shared something? Send /help\nChange language: /language",
        "help": "Sambhalo. If money has left your account, call 1930 now.\n\nThen type what happened, like: I sent money to a fake seller\nOr tap the closest option below.",
        "unsupported_media": "I can only read text messages right now. Please forward or paste the text.",
        "too_long": "That message is too long (limit: 2000 characters). Please send a shorter part of it.",
        "get_help_btn": "Sambhalo: what do I do now?",
        "report_btn": "Batao: warn others, anonymously",
        "reported": "Added to the scam radar, without your name. Reports of this scam so far: {n}",
        "report_expired": "I don't have that message any more. Forward it again and then tap the button.",
        "careful": "Be careful with this one",
        "official_site": "Official website",
        "failed": "I couldn't check that just now. Try again in a minute. If money is at risk, call 1930.",
    },
    "hi": {
        "start": "नमस्ते, मैं रुको हूँ।\n\nजो मैसेज अजीब लगे, मुझे फ़ॉरवर्ड करें। टैप या पेमेंट से पहले बताऊँगा कि उसमें क्या गड़बड़ है।\n\nपैसे भेज दिए या कुछ बता दिया? /help भेजें\nभाषा बदलें: /language",
        "help": "संभालो। पैसे कट गए हैं तो अभी 1930 पर कॉल करें।\n\nफिर लिखिए क्या हुआ, जैसे: मैंने नकली दुकानदार को पैसे भेज दिए\nया नीचे से सबसे करीब वाला चुनें।",
        "unsupported_media": "अभी मैं सिर्फ़ लिखे हुए मैसेज पढ़ सकता हूँ। टेक्स्ट फ़ॉरवर्ड या पेस्ट करें।",
        "too_long": "मैसेज बहुत लंबा है (सीमा: 2000 अक्षर)। इसका छोटा हिस्सा भेजें।",
        "get_help_btn": "संभालो: अब मैं क्या करूँ?",
        "report_btn": "बताओ: दूसरों को सावधान करें",
        "reported": "स्कैम रडार में जुड़ गया, आपके नाम के बिना। इस स्कैम की अब तक रिपोर्ट: {n}",
        "report_expired": "वह मैसेज अब मेरे पास नहीं है। उसे दोबारा फ़ॉरवर्ड करें, फिर बटन दबाएँ।",
        "careful": "इससे सावधान रहें",
        "official_site": "आधिकारिक वेबसाइट",
        "failed": "अभी जाँच नहीं हो पाई। एक मिनट बाद फिर भेजें। पैसों का ख़तरा है तो 1930 पर कॉल करें।",
    },
    "ta": {
        "start": "வணக்கம், நான் Ruko.\n\nசரியில்லை என்று தோன்றும் செய்தியை எனக்கு அனுப்புங்கள். தட்டும் அல்லது பணம் கட்டும் முன் அதில் என்ன தவறு என்று சொல்கிறேன்.\n\nபணம் அனுப்பிவிட்டீர்களா? /help\nமொழி மாற்ற: /language",
        "help": "Sambhalo. பணம் போயிருந்தால் உடனே 1930 ஐ அழையுங்கள்.\n\nபிறகு என்ன நடந்தது என்று எழுதுங்கள், உதாரணம்: போலி விற்பனையாளருக்கு பணம் அனுப்பிவிட்டேன்\nஅல்லது கீழே ஒன்றைத் தட்டுங்கள்.",
        "unsupported_media": "இப்போது எழுத்துச் செய்திகளை மட்டுமே படிக்க முடியும். உரையை அனுப்புங்கள்.",
        "too_long": "செய்தி மிக நீளமானது (வரம்பு: 2000 எழுத்துகள்). ஒரு பகுதியை அனுப்புங்கள்.",
        "get_help_btn": "Sambhalo: நான் என்ன செய்ய?",
        "report_btn": "Batao: மற்றவர்களை எச்சரிக்கவும்",
        "reported": "பெயரின்றி ரேடாரில் சேர்க்கப்பட்டது. இந்த மோசடிக்கு இதுவரை புகார்கள்: {n}",
        "report_expired": "அந்தச் செய்தி இப்போது என்னிடம் இல்லை. மீண்டும் அனுப்பிவிட்டு பொத்தானைத் தட்டுங்கள்.",
        "careful": "இதில் கவனமாக இருங்கள்",
        "official_site": "அதிகாரப்பூர்வ இணையதளம்",
        "failed": "இப்போது சரிபார்க்க முடியவில்லை. ஒரு நிமிடம் கழித்து முயலுங்கள். பணம் ஆபத்தில் இருந்தால் 1930.",
    },
    "hinglish": {
        "start": "Hi, main Ruko hoon.\n\nJo message ajeeb lage, mujhe forward karo. Tap ya pay karne se pehle bata dunga isme kya gadbad hai.\n\nPaise bhej diye ya kuch bata diya? /help bhejo\nLanguage badlo: /language",
        "help": "Sambhalo. Paise kat gaye hain to abhi 1930 call karo.\n\nPhir likho kya hua, jaise: maine fake seller ko paise bhej diye\nYa neeche se sabse close wala tap karo.",
        "unsupported_media": "Abhi main sirf text padh sakta hoon. Message ka text forward ya paste karo.",
        "too_long": "Message bahut lamba hai (limit: 2000 characters). Chhota part bhejo.",
        "get_help_btn": "Sambhalo: ab main kya karun?",
        "report_btn": "Batao: dusron ko warn karo",
        "reported": "Scam radar mein add ho gaya, tumhare naam ke bina. Is scam ki ab tak reports: {n}",
        "report_expired": "Woh message ab mere paas nahi hai. Dobara forward karo, phir button dabao.",
        "careful": "Isse savdhaan raho",
        "official_site": "Official website",
        "failed": "Abhi check nahi ho paya. Ek minute baad try karo. Paison ka risk hai to 1930 call karo.",
    },
}

LABELS = json.loads((Path(__file__).resolve().parent / "data" / "bot_labels.json").read_text())
LANGUAGE_NAMES = {"en": "English", "hi": "हिन्दी", "ta": "தமிழ்", "hinglish": "Hinglish"}
# Per-chat state, in memory only: language, whether /help is waiting for a description,
# and the last checked message (for the "warn others" button).
_DEFAULT_CHATS: dict[int, dict[str, Any]] = {}
MAX_CHATS = 5000


def _chat_state(chats: dict[int, dict[str, Any]], chat_id: int) -> dict[str, Any]:
    if chat_id not in chats and len(chats) >= MAX_CHATS:
        chats.pop(next(iter(chats)))
    return chats.setdefault(chat_id, {})


def _script_language(text: str) -> str | None:
    if re.search(r"[\u0b80-\u0bff]", text):
        return "ta"
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    return None


def _send(chat_id: int, text: str, markup: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"chat_id": chat_id, "text": text,
                               "link_preview_options": {"is_disabled": True}}
    if markup:
        payload["reply_markup"] = markup
    return {"method": "sendMessage", "payload": payload}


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


def _format_jaanch_reply(result: dict[str, Any], language: str) -> str:
    m, labels = BOT_MESSAGES[language], LABELS[language]
    if result["verdict"] == "red flags found":
        head = "🔴 " + labels["headlines"]["red"]
    elif result["verdict"] == "matches official channels":
        head = "🟢 " + labels["headlines"]["official"]
    elif result["message"] == ENGINE_MESSAGES[language]["caution"]:
        head = "🟠 " + m["careful"]
    else:
        head = "⚪ " + labels["headlines"]["unknown"]
    parts = [head, result["message"]]
    flags = [labels["flags"][f] for f in result.get("red_flags") or [] if f in labels["flags"]]
    if flags:
        parts.append("\n".join("• " + f for f in dict.fromkeys(flags)))
    if result["verdict"] != "can't verify" and result.get("official_domain"):
        parts.append(f"{m['official_site']}: {result['official_domain']}")
    return "\n\n".join(parts)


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
    chats: dict[int, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Turn one Telegram update into Bot API actions. Never talks to Telegram itself."""
    seen = _DEFAULT_SEEN_IDS if seen_updates is None else seen_updates
    chats = _DEFAULT_CHATS if chats is None else chats
    update_id = update.get("update_id")
    if isinstance(update_id, int):
        if update_id in seen:
            return []
        seen.append(update_id) if isinstance(seen, deque) else seen.add(update_id)

    if "callback_query" in update:
        cq = update["callback_query"]
        actions = [{"method": "answerCallbackQuery", "payload": {"callback_query_id": cq.get("id", "")}}]
        data = cq.get("data", "")
        chat_id = (cq.get("message") or {}).get("chat", {}).get("id")
        if chat_id is None:
            return actions
        state = _chat_state(chats, chat_id)
        lang = state.get("lang", language)
        if data == "jaanch:madad_menu":
            state["awaiting_help"] = True
            actions.append(_send(chat_id, BOT_MESSAGES[lang]["help"], _help_keyboard(lang)))
        elif data.startswith("madad:"):
            incident_id = data.split(":", 1)[1]
            if incident_id in madad.INCIDENTS_BY_ID:
                state["awaiting_help"] = False
                actions.append(_send(chat_id, _format_madad_reply(madad.respond_for_incident(incident_id, language=lang))))
        elif data.startswith("lang:") and data[5:] in BOT_MESSAGES:
            state["lang"], state["lang_chosen"] = data[5:], True
            actions.append(_send(chat_id, BOT_MESSAGES[data[5:]]["start"]))
        elif data == "batao":
            checked = state.pop("last_text", None)
            if checked is None:
                actions.append(_send(chat_id, BOT_MESSAGES[lang]["report_expired"]))
            else:
                campaign = nazar.add_report(checked, client=client or (engine.client if engine else None))
                actions.append(_send(chat_id, BOT_MESSAGES[lang]["reported"].format(n=campaign.get("count", 1))))
        return actions

    message = update.get("message")
    if not isinstance(message, dict):
        return []
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if chat_id is None:
        return []
    is_group = _is_group(chat)
    state = {} if is_group else _chat_state(chats, chat_id)

    text = message.get("text") or message.get("caption")
    lang = state.get("lang", language)
    if isinstance(text, str) and text.strip() and not text.startswith("/") and not state.get("lang_chosen"):
        lang = state["lang"] = _script_language(text) or language
    m = BOT_MESSAGES[lang]

    if not isinstance(text, str) or not text.strip():
        # Stickers, photos without caption, voice notes, etc.: no model call.
        return [] if is_group else [_send(chat_id, m["unsupported_media"])]
    if len(text) > MAX_TEXT_LENGTH:
        return [] if is_group else [_send(chat_id, m["too_long"])]

    stripped = text.strip()
    lowered = stripped.lower()
    forwarded = _is_forwarded(message)

    if lowered.startswith("/") and not forwarded:
        if is_group:
            return []
        command = lowered.split()[0].split("@")[0]
        state["awaiting_help"] = command == "/help"
        if command == "/help":
            return [_send(chat_id, m["help"], _help_keyboard(lang))]
        if command == "/language":
            rows = [[{"text": name, "callback_data": f"lang:{code}"}] for code, name in LANGUAGE_NAMES.items()]
            return [_send(chat_id, "Language / भाषा / மொழி", {"inline_keyboard": rows})]
        return [_send(chat_id, m["start"], _help_keyboard(lang))]

    described = state.get("awaiting_help") and not forwarded
    if not is_group and (described or any(phrase in lowered for phrase in POST_INCIDENT_PHRASES)):
        res = madad.respond(stripped, language=lang, client=client)
        state["awaiting_help"] = False  # one message only, so the next forward is checked as usual
        return [_send(chat_id, _format_madad_reply(res), _madad_options_keyboard(res) or _help_keyboard(lang))]

    # Group privacy: run the local rules first, so ordinary group chat is never sent to the API.
    if is_group and not red_flags(stripped)[0]:
        return []

    active_engine = engine or JaanchEngine(client=client)
    result = active_engine.check(stripped, language=lang)
    if is_group:
        return [_send(chat_id, _format_jaanch_reply(result, lang))] if result.get("red_flags") else []

    markup = None
    if result["verdict"] != "matches official channels":
        state["last_text"] = stripped
        markup = {"inline_keyboard": [
            [{"text": m["get_help_btn"], "callback_data": "jaanch:madad_menu"}],
            [{"text": m["report_btn"], "callback_data": "batao"}],
        ]}
    return [_send(chat_id, _format_jaanch_reply(result, lang), markup)]


def _telegram_api(token: str, method: str, payload: dict[str, Any], timeout: float = 35.0) -> dict[str, Any]:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def run_polling(poll_timeout: int = 30) -> None:
    """Run long-polling loop using TELEGRAM_BOT_TOKEN from the environment."""
    _load_env()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN must be set in the environment.")

    engine = JaanchEngine()
    seen: deque[int] = deque(maxlen=2048)
    offset = 0
    me = _telegram_api(token, "getMe", {})["result"]
    _telegram_api(token, "setMyCommands", {"commands": [
        {"command": "start", "description": "How Ruko works"},
        {"command": "help", "description": "I already paid or shared something"},
        {"command": "language", "description": "English, हिन्दी, தமிழ், Hinglish"},
    ]})
    print(f"Ruko bot running: https://t.me/{me['username']}", flush=True)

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
