"""Privacy-preserving, local campaign clustering for anonymised scam reports.

Only redacted report text is embedded or persisted. This module does not send
alerts; consumers can review campaigns and decide what to do separately.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import re
import tempfile
import threading
import unicodedata
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent
STORE_PATH = Path(os.environ.get("NAZAR_STORE_PATH", ROOT / "data" / "nazar_campaigns.json"))
SIMILARITY_THRESHOLD = float(os.environ.get("NAZAR_SIMILARITY_THRESHOLD", "0.82"))
MAX_REPORT_LENGTH = 2000
MAX_EXAMPLES = 5

# These expressions remove direct identifiers before anything reaches disk or
# the embedding provider. Account references deliberately favour privacy over
# preserving long numeric case/reference identifiers.
EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.!#$%&'*+/=?^`{|}~-]+@[\w-]+(?:\.[\w-]+)+(?![\w-])", re.I)
UPI_RE = re.compile(r"(?<![\w.+-])[\w.-]{2,}@[\w-]{2,}(?![\w.-])", re.I)
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.I)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\s*91[\s().-]*)?(?:[6-9][\d\s().-]{8,}[0-9])(?!\w)")
ACCOUNT_RE = re.compile(r"(?<!\w)(?:\d[ -]?){8,20}(?!\w)")
LABELED_ACCOUNT_RE = re.compile(
    r"(?i)\b(?:account(?:\s+(?:number|no\.?))?|a/c)\s*(?:[:#=-]\s*)?"
    r"(?=[A-Z0-9 -]{4,24}(?:\b|$))(?=[A-Z0-9 -]*\d)[A-Z0-9 -]{4,24}"
)
LABELED_NAME_RE = re.compile(
    r"(?i)(?:(?:name|customer|account\s+holder|beneficiary)\s*[:=-]\s*|"
    r"\b(?:dear|mr\.?|mrs\.?|ms\.?|miss|श्री|श्रीमती|திரு|திருமதி)\s+)"
    r"[\w\u0900-\u0D7F]+(?:[ '-]+[\w\u0900-\u0D7F]+){0,2}"
)
# A conservative title-case heuristic catches common Latin-script full names
# without pretending to identify names with an ML model. Generic sentence
# starters are excluded; explicit name labels above cover lower-case names.
TITLE_NAME_RE = re.compile(r"(?<![\w])(?:[A-Z][a-z]{1,24})(?:[ \t]+[A-Z][a-z]{1,24}){1,2}(?![\w])")
GENERIC_NAME_WORDS = {
    "account", "alert", "amount", "application", "balance", "bank", "click",
    "dear", "delivery", "electricity", "hello", "income", "invoice", "message",
    "payment", "refund", "regards", "service", "support", "team", "thank", "thanks",
    "transaction", "urgent", "verification", "your",
}
SCRIPT_RANGES: tuple[tuple[str, int, int], ...] = (
    ("Latin", 0x0041, 0x024F), ("Devanagari", 0x0900, 0x097F),
    ("Bengali", 0x0980, 0x09FF), ("Gurmukhi", 0x0A00, 0x0A7F),
    ("Gujarati", 0x0A80, 0x0AFF), ("Odia", 0x0B00, 0x0B7F),
    ("Tamil", 0x0B80, 0x0BFF), ("Telugu", 0x0C00, 0x0C7F),
    ("Kannada", 0x0C80, 0x0CFF), ("Malayalam", 0x0D00, 0x0D7F),
)
SCRIPT_LANGUAGES = {
    # Latin alone cannot distinguish English from Hinglish, so expose both
    # script-compatible labels rather than guessing from vocabulary.
    "Latin": ("en", "hinglish"), "Devanagari": ("hi",), "Tamil": ("ta",),
    "Bengali": ("bn",), "Gurmukhi": ("pa",), "Gujarati": ("gu",),
    "Odia": ("or",), "Telugu": ("te",), "Kannada": ("kn",),
    "Malayalam": ("ml",),
}
_thread_lock = threading.RLock()


def redact(text: str) -> str:
    """Return a storage-safe copy with common personal identifiers removed."""
    if not isinstance(text, str):
        raise ValueError("Report must be text.")
    if not text.strip():
        raise ValueError("Enter a report to add.")
    if len(text) > MAX_REPORT_LENGTH:
        raise ValueError(f"Report is too long. Limit: {MAX_REPORT_LENGTH} characters.")

    result = text
    result = URL_RE.sub(_strip_url_query, result)
    result = EMAIL_RE.sub("[redacted email]", result)
    result = UPI_RE.sub("[redacted UPI ID]", result)
    result = PHONE_RE.sub("[redacted phone]", result)
    result = ACCOUNT_RE.sub("[redacted number]", result)
    result = LABELED_ACCOUNT_RE.sub(lambda m: m.group(0)[:m.group(0).lower().find("account")] + "[redacted number]"
                                    if "account" in m.group(0).lower() else "[redacted number]", result)
    result = LABELED_NAME_RE.sub(lambda m: m.group(0)[:m.group(0).lower().find("name")] + "[redacted name]"
                                 if "name" in m.group(0).lower() else "[redacted name]", result)
    result = TITLE_NAME_RE.sub(_redact_title_name, result)
    # OTPs, PINs and other short codes: never keep any run of 4 or more digits.
    result = re.sub(r"(?<!\d)\d(?:[ -]?\d){3,}(?!\d)", "[redacted number]", result)
    return re.sub(r"[ \t]{2,}", " ", result).strip()


def _redact_title_name(match: re.Match[str]) -> str:
    words = match.group(0).split()
    if words[0].lower() in GENERIC_NAME_WORDS:
        return match.group(0)
    return "[redacted name]"


def _strip_url_query(match: re.Match[str]) -> str:
    candidate = match.group(0).rstrip(".,!?;:)]}>")
    suffix = match.group(0)[len(candidate):]
    parsed = urlsplit(candidate if "://" in candidate else "https://" + candidate)
    clean = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
    if not candidate.startswith(("http://", "https://")):
        clean = clean.removeprefix("https://")
    return clean + suffix


def _scripts_and_languages(text: str) -> tuple[list[str], list[str]]:
    scripts: set[str] = set()
    for char in text:
        point = ord(char)
        for name, start, end in SCRIPT_RANGES:
            if start <= point <= end and unicodedata.category(char).startswith("L"):
                scripts.add(name)
                break
    languages = {language for script in scripts for language in SCRIPT_LANGUAGES.get(script, ())}
    return sorted(scripts), sorted(languages)


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    denominator = math.sqrt(sum(x * x for x in left)) * math.sqrt(sum(x * x for x in right))
    return dot / denominator if denominator else 0.0


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _fingerprint(text: str) -> str:
    return hashlib.sha256(text.casefold().encode("utf-8")).hexdigest()


def _load() -> dict[str, Any]:
    try:
        value = json.loads(STORE_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"campaigns": [], "reports": []}
    except json.JSONDecodeError as error:
        raise RuntimeError("Nazar campaign store contains invalid JSON.") from error
    if not isinstance(value, dict) or not isinstance(value.get("campaigns"), list) or not isinstance(value.get("reports"), list):
        raise RuntimeError("Nazar campaign store has an invalid schema.")
    return value


def _atomic_save(value: dict[str, Any]) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{STORE_PATH.name}.", suffix=".tmp", dir=STORE_PATH.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            json.dump(value, target, ensure_ascii=False, separators=(",", ":"))
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, STORE_PATH)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


@contextmanager
def _locked_store() -> Iterator[None]:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    lock_path = STORE_PATH.with_suffix(STORE_PATH.suffix + ".lock")
    with _thread_lock, lock_path.open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _public(campaign: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in campaign.items() if key != "embedding"}


def _client_or_default(client: Any) -> Any:
    if client is not None:
        return client
    from embedding_client import Param2Client
    return Param2Client()


def _embed(client: Any, text: str) -> list[float]:
    vectors = client.embed([text])
    if not isinstance(vectors, list) or len(vectors) != 1 or not isinstance(vectors[0], list):
        raise ValueError("Embedding client returned an invalid vector.")
    return [float(value) for value in vectors[0]]


STATES = (
    "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh", "Chhattisgarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir",
    "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
    "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
)


def add_report(text: str, client=None, state: str | None = None) -> dict:
    """Redact, deduplicate, and cluster one report; return its public campaign."""
    safe_text = redact(text)
    digest = _fingerprint(safe_text)
    with _locked_store():
        store = _load()
        for record in store["reports"]:
            if record.get("fingerprint") == digest:
                found = next((c for c in store["campaigns"] if c.get("id") == record.get("campaign_id")), None)
                if found is not None:
                    return _public(found)

        vector = _embed(_client_or_default(client), safe_text)
        best: dict[str, Any] | None = None
        best_score = -1.0
        for campaign in store["campaigns"]:
            if campaign.get("demo"):
                continue
            score = _cosine(vector, campaign.get("embedding", []))
            if score > best_score:
                best, best_score = campaign, score

        now = _now()
        scripts, languages = _scripts_and_languages(safe_text)
        if best is not None and best_score >= SIMILARITY_THRESHOLD:
            campaign = best
            campaign["count"] += 1
            campaign["last_seen"] = now
            campaign["scripts"] = sorted(set(campaign.get("scripts", ())) | set(scripts))
            campaign["languages"] = sorted(set(campaign.get("languages", ())) | set(languages))
            if safe_text not in campaign["examples"] and len(campaign["examples"]) < MAX_EXAMPLES:
                campaign["examples"].append(safe_text)
        else:
            campaign = {
                "id": str(uuid.uuid4()), "count": 1, "languages": languages,
                "scripts": scripts, "first_seen": now, "last_seen": now,
                "examples": [safe_text], "demo": False, "embedding": vector,
            }
            store["campaigns"].append(campaign)
        if state in STATES:
            states = campaign.setdefault("states", {})
            states[state] = states.get(state, 0) + 1
        store["reports"].append({"fingerprint": digest, "campaign_id": campaign["id"]})
        _atomic_save(store)
        return _public(campaign)


def campaigns() -> list[dict]:
    """Return campaigns without private matching vectors or dedupe records."""
    with _locked_store():
        return [_public(campaign) for campaign in _load()["campaigns"]]


def seed_demo_data(client=None) -> list[dict]:
    """Explicitly seed two synthetic, visibly marked campaigns for a demo."""
    demo_reports = (
        "Electricity account suspended. Pay immediately using the payment link.",
        "Your parcel is held at customs. Pay the release fee through this link.",
    )
    output = []
    for report in demo_reports:
        safe_text = redact(report)
        digest = _fingerprint("demo:" + safe_text)
        with _locked_store():
            store = _load()
            existing = next((r for r in store["reports"] if r.get("fingerprint") == digest), None)
            if existing:
                item = next(c for c in store["campaigns"] if c["id"] == existing["campaign_id"])
                output.append(_public(item))
                continue
            vector = _embed(_client_or_default(client), safe_text)
            now = _now()
            scripts, languages = _scripts_and_languages(safe_text)
            item = {"id": str(uuid.uuid4()), "count": 1, "languages": languages,
                    "scripts": scripts, "first_seen": now, "last_seen": now,
                    "examples": [safe_text], "demo": True, "embedding": vector}
            store["campaigns"].append(item)
            store["reports"].append({"fingerprint": digest, "campaign_id": item["id"]})
            _atomic_save(store)
            output.append(_public(item))
    return output
