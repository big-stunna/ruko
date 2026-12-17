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
# Extra reference examples (more scam types, plus scary-looking genuine messages).
PATTERNS = [json.loads(line) for line in (DATA / "patterns.jsonl").read_text().splitlines() if line]
PATTERN_VECTORS: dict[str, list[float]] = json.loads((DATA / "pattern_vectors.json").read_text())
REFERENCE = [(row, VECTORS[row["id"]]) for row in CORPUS] + [(row, PATTERN_VECTORS[row["id"]]) for row in PATTERNS]
# What the closest known scam is trying to do. Shown to the user as a pre-written sentence.
TACTICS = {
    "bank_freeze": "asks_for_code", "pmkisan_otp": "asks_for_code", "kyc_pin": "asks_for_code", "code_request": "asks_for_code",
    "parcel_apk": "pushes_app", "rail_refund": "pushes_app", "remote_access": "pushes_app",
    "fastag_fee": "demands_payment", "echallan_link": "demands_payment",
    "tax_refund": "too_good", "job_task": "too_good", "lottery_prize": "too_good", "loan_app": "loan_or_blackmail",
    "power_cut": "threatens_cutoff", "power_threat": "threatens_cutoff",
    "digital_arrest": "fake_police", "family_emergency": "fake_family",
}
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
    pattern = re.escape(phrase.lower())
    if phrase == "apk":  # whole word only: "aapki" (Hinglish for "your") contains these letters
        pattern = r"(?<![a-z])apks?(?![a-z])"
    for match in re.finditer(pattern, text):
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
  "en": {"caution":"This could be completely normal, but scammers send messages like it too. Before you pay or share anything, check with the person or office on a number you already know.", "pattern":"This reads very much like messages scammers send. Don't reply, pay or share anything until you've checked with the real person or office, using a number you already know.", "title":"Ruko result", "no_match":"We couldn't verify this message. Check through the official channel shown below.", "red":"Red flags found. Do not use the message's links or numbers; verify through the official channel.", "official":"This matches the selected service's official channel. Review the domain and source below.", "uncertain":"We couldn't verify this message. Similarity alone does not confirm who sent it."},
  "hi": {"caution":"हो सकता है यह बिल्कुल ठीक हो, पर ठग भी ऐसे मैसेज भेजते हैं। पैसे भेजने या कुछ बताने से पहले उस व्यक्ति या दफ़्तर से अपने जाने-पहचाने नंबर पर पूछ लें।", "pattern":"यह ठगों के भेजे मैसेजों से बहुत मिलता-जुलता है। जब तक आप असली व्यक्ति या दफ़्तर से अपने जाने-पहचाने नंबर पर पूछ न लें, जवाब न दें, पैसे न भेजें, कुछ न बताएं।", "title":"रुको का नतीजा", "no_match":"इस संदेश की पुष्टि नहीं हो सकी। नीचे दिए आधिकारिक माध्यम से जांचें।", "red":"खतरे के संकेत मिले। संदेश के लिंक या नंबर का उपयोग न करें; आधिकारिक माध्यम से जांचें।", "official":"यह चुनी गई सेवा के आधिकारिक माध्यम से मेल खाता है। नीचे डोमेन और स्रोत देखें।", "uncertain":"इस संदेश की पुष्टि नहीं हो सकी। समानता से भेजने वाले की पुष्टि नहीं होती।"},
  "ta": {"caution":"இது சாதாரணமானதாக இருக்கலாம், ஆனால் மோசடியாளர்களும் இப்படி அனுப்புவார்கள். பணம் அனுப்பும் அல்லது எதையும் பகிரும் முன், உங்களுக்குத் தெரிந்த எண்ணில் கேட்டுப் பாருங்கள்.", "pattern":"இது மோசடியாளர்கள் அனுப்பும் செய்திகளை மிகவும் ஒத்திருக்கிறது. உங்களுக்குத் தெரிந்த எண்ணில் உண்மையான நபரிடமோ அலுவலகத்திடமோ கேட்கும் வரை பதிலளிக்கவோ, பணம் அனுப்பவோ, எதையும் பகிரவோ வேண்டாம்.", "title":"சரிபார்ப்பு முடிவு", "no_match":"இந்தச் செய்தியை உறுதிப்படுத்த முடியவில்லை. கீழே உள்ள அதிகாரப்பூர்வ வழியில் சரிபார்க்கவும்.", "red":"ஆபத்து அறிகுறிகள் உள்ளன. செய்தி இணைப்பு அல்லது எண்ணைப் பயன்படுத்த வேண்டாம்; அதிகாரப்பூர்வ வழியில் சரிபார்க்கவும்.", "official":"இது தேர்ந்தெடுத்த சேவையின் அதிகாரப்பூர்வ வழியுடன் பொருந்துகிறது. கீழே உள்ள டொமைன் மற்றும் மூலத்தைப் பார்க்கவும்.", "uncertain":"இந்தச் செய்தியை உறுதிப்படுத்த முடியவில்லை. பொருள் ஒற்றுமை அனுப்புநரை உறுதிப்படுத்தாது."},
  "hinglish": {"caution":"Ho sakta hai yeh bilkul normal ho, par scammers bhi aise message bhejte hain. Pay ya share karne se pehle us insaan ya office se apne known number pe check kar lo.", "pattern":"Yeh scammers ke messages se bahut milta julta hai. Jab tak asli insaan ya office se apne known number pe check na kar lo, reply mat karo, pay mat karo, kuch share mat karo.", "title":"Ruko ka result", "no_match":"Is message ko verify nahi kar paaye. Neeche diye official channel se check karein.", "red":"Red flags mile. Message ke links ya numbers use na karein; official channel se verify karein.", "official":"Yeh selected service ke official channel se match karta hai. Neeche domain aur source dekhein.", "uncertain":"Is message ko verify nahi kar paaye. Similarity se sender confirm nahi hota."}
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

def split_sentences(text: str) -> list[str]:
    """Split message prose while preserving exact trimmed substrings."""
    boundaries = []
    urls = [m.span() for m in URL_RE.finditer(text)]
    for i, char in enumerate(text):
        if char not in ".!?\n\u0964\u0965":
            continue
        if any(start <= i < end for start, end in urls):
            continue
        if char == "." and i and i + 1 < len(text) and text[i-1].isdigit() and text[i+1].isdigit():
            continue
        if char == "." and re.search(r"(?:\bRs|\bMr|\bMrs|\bDr|\bMs)\.$", text[max(0, i-8):i+1], re.I):
            continue
        boundaries.append(i + 1)
    parts, start = [], 0
    for end in boundaries + [len(text)]:
        raw = text[start:end]
        part = raw.strip()
        if part:
            parts.append(part)
        start = end
    # Attach tiny fragments (e.g. an abbreviation or one-word greeting) to a neighbor.
    merged = []
    for part in parts:
        if merged and len(part) < 18:
            merged[-1] += " " + part
        else:
            merged.append(part)
    if len(merged) > 8:
        merged = merged[:7] + [" ".join(merged[7:])]
    return merged

def detect_script(text: str) -> str:
    counts = {"hi": 0, "ta": 0, "bn": 0, "te": 0, "kn": 0, "ml": 0, "gu": 0, "pa": 0, "en": 0}
    ranges = (("hi", 0x0900, 0x097F), ("ta", 0x0B80, 0x0BFF), ("bn", 0x0980, 0x09FF),
              ("te", 0x0C00, 0x0C7F), ("kn", 0x0C80, 0x0CFF), ("ml", 0x0D00, 0x0D7F),
              ("gu", 0x0A80, 0x0AFF), ("pa", 0x0A00, 0x0A7F))
    for char in text:
        code = ord(char)
        matched = False
        for name, low, high in ranges:
            if low <= code <= high:
                counts[name] += 1
                matched = True
                break
        if not matched and char.isalpha() and code < 0x0250:
            counts["en"] += 1
    return max(counts, key=counts.get) if max(counts.values()) else "en"

LANGUAGE_NAMES = {"en":"English", "hi":"Hindi", "ta":"Tamil", "bn":"Bengali", "te":"Telugu", "kn":"Kannada", "ml":"Malayalam", "gu":"Gujarati", "pa":"Punjabi", "mr":"Marathi", "hinglish":"Hinglish"}

class JaanchEngine:
    def __init__(self, client: Param2Client | None = None, threshold: float = 0.73,
                 scam_threshold: float = 0.70, scam_margin: float = 0.06, caution_margin: float = 0.01):
        self.scam_threshold, self.scam_margin, self.caution_margin = scam_threshold, scam_margin, caution_margin
        self.client = client or Param2Client()
        self.threshold = threshold

    def semantic(self, vector: list[float]):
        """Return (similarity to closest scam, similarity to closest normal message, ranked references)."""
        ranked = sorted(((cosine(vector, v), row) for row, v in REFERENCE), key=lambda item: item[0], reverse=True)
        scam = next((s for s, row in ranked if row["label"] == "scam"), 0.0)
        safe = next((s for s, row in ranked if row["label"] != "scam"), 0.0)
        return scam, safe, ranked

    def check(self, text: str, language: str = "en") -> dict:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Enter a message to check.")
        if len(text) > 2000:
            raise ValueError("Message is too long. Limit: 2000 characters.")
        if not isinstance(language, str) or language not in MESSAGES:
            language = "en"
        flags, urls, numbers, upi_ids = red_flags(text)
        vector = self.client.embed([text])[0]
        scam_score, safe_score, ranked = self.semantic(vector)
        score, best = ranked[0]
        by_meaning = scam_score >= self.scam_threshold and scam_score - safe_score >= self.scam_margin
        hard_flags = bool(flags)
        caution = not by_meaning and scam_score >= self.scam_threshold and scam_score - safe_score >= self.caution_margin
        if by_meaning or caution:
            tactic = TACTICS.get(best["intent"])
            if tactic:
                flags = flags + [tactic]
        service = SERVICES.get(best.get("claimed_service"))
        # KSEB serves Kerala only: don't send someone in another state there.
        if service and service["id"] == "kseb" and not re.search(r"kseb|kerala|കേരള|केरल", text, re.I):
            service = None
        official_domain = service["official_domain"] if service else None
        official_match = bool(service and any(_is_official(url["host"], service["official_domain"]) for url in urls))
        if hard_flags:
            verdict, message = "red flags found", MESSAGES[language]["red"]
        elif by_meaning:
            verdict, message = "red flags found", MESSAGES[language]["pattern"]
        elif caution:
            verdict, message = "can't verify", MESSAGES[language]["caution"]
        elif score < self.threshold:
            verdict, message = "can't verify", MESSAGES[language]["no_match"]
        elif best["label"] == "genuine" and official_match:
            verdict, message = "matches official channels", MESSAGES[language]["official"]
        else:
            verdict, message = "can't verify", MESSAGES[language]["uncertain"]
        danger_line = None
        looks_like = None
        if by_meaning or caution:
            scam_rows = [(s, row) for s, row in ranked if row["label"] == "scam"]
            closest_scam_score, closest_scam = scam_rows[0]
            user_script = detect_script(text)
            matching = [(s, row) for s, row in scam_rows
                        if row["intent"] == closest_scam["intent"] and closest_scam_score - s <= 0.05]
            different = [(s, row) for s, row in matching
                         if detect_script(row["text"]) != user_script]
            ref_score, ref = (different or matching or [(closest_scam_score, closest_scam)])[0]
            looks_like = {"text": ref["text"], "script_or_language": LANGUAGE_NAMES.get(
                ref.get("language") or detect_script(ref["text"]), "Other"), "score": round(ref_score, 4),
                "synthetic": bool(ref.get("synthetic", True))}
            sentences = split_sentences(text)
            if len(sentences) >= 2:
                try:
                    sentence_vectors = self.client.embed(sentences)
                    if len(sentence_vectors) == len(sentences):
                        ranked_danger = []
                        for sentence, sentence_vector in zip(sentences, sentence_vectors):
                            sentence_scam, sentence_safe, _ = self.semantic(sentence_vector)
                            ranked_danger.append((sentence_scam - sentence_safe, sentence))
                        danger_line = max(ranked_danger, key=lambda item: item[0])[1]
                except Exception:
                    danger_line = None
        top_matches = [{"score": round(s, 4), "label": row["label"], "intent": row["intent"], "example": row["text"]}
                       for s, row in ranked[:3]]
        return {"verdict": verdict, "message": message, "claimed_service": service["name"] if service else None,
                "official_domain": official_domain, "official_channel": service["official_channel"] if service else None,
                "source_url": service["source_url"] if service else None, "red_flags": flags,
                "urls": urls, "phone_numbers": numbers, "upi_ids": upi_ids, "top_matches": top_matches,
                "similarity": round(score, 4), "api_calls": self.client.api_calls,
                "danger_line": danger_line, "looks_like": looks_like}
