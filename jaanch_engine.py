"""Deterministic Jaanch checks backed only by Param 2 similarity search."""
from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

from embedding_client import Param2Client

ROOT = Path(__file__).parent
DATA = ROOT / "data"
CORPUS = [json.loads(line) for line in (DATA / "corpus.jsonl").read_text().splitlines() if line]
VECTORS: dict[str, list[float]] = json.loads((DATA / "corpus_vectors.json").read_text())
SERVICES = {entry["id"]: entry for entry in json.loads((DATA / "services.json").read_text())}
OFFICIAL_DOMAINS = {entry["official_domain"].lower() for entry in SERVICES.values()}
SHORTENERS = {"bit.ly", "t.co", "tinyurl.com", "goo.gl", "ow.ly", "rb.gy", "rebrand.ly", "shorturl.at", "is.gd"}
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"']+|(?<![@\w])(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}(?:/[^\s<>\"']*)?", re.I)
MOBILE_RE = re.compile(r"(?<!\d)(?:\+?91[ -]?)?([6-9]\d{9})(?!\d)")
UPI_RE = re.compile(r"\b[a-zA-Z0-9._-]{2,}@[a-zA-Z][a-zA-Z0-9_-]{1,}\b")

FLAG_TEXT = {
    "otp_or_pin_request": ["send your otp", "share the otp", "share your otp", "send otp", "enter otp", "tell me the otp", "asks for your otp", "ask for your otp", "asks for otp", "ask for otp", "share your pin", "send your pin", "tell me your pin", "enter your pin", "otp batao", "otp bhejo", "pin batao", "pin bhejo", "पिन बत", "ओटीपी बत", "ओटीपी भेज", "पिन भेज", "पिन साझा", "otp அனுப்ப", "ஓடிபி பகிர", "பின் சொல்ல", "பின் அனுப்ப", "otp পাঠা", "ওটিপি পাঠা", "পিন বল", "পিন পাঠা", "otp pathav", "pin pathav", "otp सांगा", "पिन सांगा"],
    "apk_install_request": ["apk", "install this app", "install the app", "ऐप इंस्टॉल", "एपीके", "செயலியை நிறுவ", "அப்க்", "अॅप बसवा", "অ্যাপ ইনস্টল"],
}
UPI_MARKERS = ["upi", "यूपीआई", "ইউপিআই", "யூபிஐ"]
TRANSFER_ACTIONS = ["send", "transfer", "pay", "भेज", "भुगतान", "पाठव", "भर", "अनुप्प", "அனுப்ப", "செலுத்த", "টাকা পাঠা", "দাও"]
NEGATION_RE = re.compile(r"\b(?:not|never|don't|doesn't|do not|does not|नहीं|मत|না)\b", re.I)

def _has_active_phrase(text: str, phrase: str) -> bool:
    for match in re.finditer(re.escape(phrase.lower()), text):
        prefix = text[max(0, match.start() - 28):match.start()]
        clause = re.split(r"[.!?;,:]", prefix)[-1]
        negation = NEGATION_RE.search(clause)
        if negation:
            tail = clause[negation.end():]
            if not re.search(r"\b(?:but|however|instead|rather)\b", tail):
                continue
        return True
    return False

MESSAGES = {
  "en": {"title":"Jaanch result", "no_match":"We couldn't verify this message. Check through the official channel shown below.", "red":"Red flags found. Do not use the message's links or numbers; verify through the official channel.", "official":"This matches the selected service's official channel. Review the domain and source below.", "uncertain":"We couldn't verify this message. Similarity alone does not confirm who sent it."},
  "hi": {"title":"जाँच का नतीजा", "no_match":"इस संदेश की पुष्टि नहीं हो सकी। नीचे दिए आधिकारिक माध्यम से जांचें।", "red":"खतरे के संकेत मिले। संदेश के लिंक या नंबर का उपयोग न करें; आधिकारिक माध्यम से जांचें।", "official":"यह चुनी गई सेवा के आधिकारिक माध्यम से मेल खाता है। नीचे डोमेन और स्रोत देखें।", "uncertain":"इस संदेश की पुष्टि नहीं हो सकी। समानता से भेजने वाले की पुष्टि नहीं होती।"},
  "ta": {"title":"சரிபார்ப்பு முடிவு", "no_match":"இந்தச் செய்தியை உறுதிப்படுத்த முடியவில்லை. கீழே உள்ள அதிகாரப்பூர்வ வழியில் சரிபார்க்கவும்.", "red":"ஆபத்து அறிகுறிகள் உள்ளன. செய்தி இணைப்பு அல்லது எண்ணைப் பயன்படுத்த வேண்டாம்; அதிகாரப்பூர்வ வழியில் சரிபார்க்கவும்.", "official":"இது தேர்ந்தெடுத்த சேவையின் அதிகாரப்பூர்வ வழியுடன் பொருந்துகிறது. கீழே உள்ள டொமைன் மற்றும் மூலத்தைப் பார்க்கவும்.", "uncertain":"இந்தச் செய்தியை உறுதிப்படுத்த முடியவில்லை. பொருள் ஒற்றுமை அனுப்புநரை உறுதிப்படுத்தாது."},
  "hinglish": {"title":"Jaanch ka result", "no_match":"Is message ko verify nahi kar paaye. Neeche diye official channel se check karein.", "red":"Red flags mile. Message ke links ya numbers use na karein; official channel se verify karein.", "official":"Yeh selected service ke official channel se match karta hai. Neeche domain aur source dekhein.", "uncertain":"Is message ko verify nahi kar paaye. Similarity se sender confirm nahi hota."}
}

def normalize_digits(text: str) -> str:
    out = []
    for char in text:
        try:
            out.append(str(unicodedata.digit(char)))
        except (TypeError, ValueError):
            out.append(char)
    return "".join(out)

def parse_urls(text: str) -> list[dict[str, str]]:
    found = []
    for match in URL_RE.findall(text):
        candidate = match.rstrip(".,!?;:)]}>")
        raw = candidate if "://" in candidate else "//" + candidate
        try:
            host = (urlsplit(raw).hostname or "").lower().rstrip(".")
            ascii_host = host.encode("idna").decode("ascii").lower()
        except (UnicodeError, ValueError):
            host, ascii_host = "", ""
        if host and not any(x["host"] == host for x in found):
            found.append({"raw": candidate, "host": host, "ascii_host": ascii_host})
    return found

def _is_official(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)

def red_flags(text: str) -> tuple[list[str], list[dict[str, str]], list[str], list[str]]:
    normalized = normalize_digits(text).lower()
    urls = parse_urls(text)
    flags: set[str] = set()
    domains = [url["host"] for url in urls]
    for url in urls:
        host, ascii_host = url["host"], url["ascii_host"]
        if any(label.startswith("xn--") for label in ascii_host.split(".")):
            flags.add("punycode_domain")
        if host in SHORTENERS:
            flags.add("shortened_link")
        if not any(_is_official(host, official) for official in OFFICIAL_DOMAINS):
            flags.add("domain_not_allowlisted")
            if any(domain in host for domain in OFFICIAL_DOMAINS):
                flags.add("lookalike_domain")
    if MOBILE_RE.search(normalized):
        flags.add("personal_mobile_number")
    for code, phrases in FLAG_TEXT.items():
        if any(_has_active_phrase(normalized, phrase) for phrase in phrases):
            flags.add(code)
    if any(marker in normalized for marker in UPI_MARKERS) and any(_has_active_phrase(normalized, action) for action in TRANSFER_ACTIONS):
        flags.add("upi_transfer_request")
    upi_ids = [candidate for candidate in UPI_RE.findall(text) if "." not in candidate.split("@", 1)[1]]
    return sorted(flags), urls, MOBILE_RE.findall(normalized), upi_ids

def cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    denom = math.sqrt(sum(x*x for x in left)) * math.sqrt(sum(x*x for x in right))
    return dot / denom if denom else 0.0

class JaanchEngine:
    def __init__(self, client: Param2Client | None = None, threshold: float = 0.73):
        self.client = client or Param2Client()
        self.threshold = threshold

    def check(self, text: str, language: str = "en") -> dict:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Enter a message to check.")
        if len(text) > 2000:
            raise ValueError("Message is too long. Limit: 2000 characters.")
        if language not in MESSAGES:
            language = "en"
        flags, urls, numbers, upi_ids = red_flags(text)
        vector = self.client.embed([text])[0]
        ranked = sorted(((cosine(vector, VECTORS[row["id"]]), row) for row in CORPUS), key=lambda item: item[0], reverse=True)
        score, best = ranked[0]
        service = SERVICES.get(best.get("claimed_service"))
        official_domain = service["official_domain"] if service else None
        official_match = bool(service and any(_is_official(url["host"], service["official_domain"]) for url in urls))
        if flags:
            verdict, message = "red flags found", MESSAGES[language]["red"]
        elif score < self.threshold:
            verdict, message = "can't verify", MESSAGES[language]["no_match"]
        elif best["label"] == "genuine" and official_match:
            verdict, message = "matches official channels", MESSAGES[language]["official"]
        else:
            verdict, message = "can't verify", MESSAGES[language]["uncertain"]
        top_matches = [{"score": round(s, 4), "label": row["label"], "intent": row["intent"], "example": row["text"]}
                       for s, row in ranked[:3]]
        return {"verdict": verdict, "message": message, "claimed_service": service["name"] if service else None,
                "official_domain": official_domain, "official_channel": service["official_channel"] if service else None,
                "source_url": service["source_url"] if service else None, "red_flags": flags,
                "urls": urls, "phone_numbers": numbers, "upi_ids": upi_ids, "top_matches": top_matches,
                "similarity": round(score, 4), "api_calls": self.client.api_calls}
