"""Password-protected replacement of the Param 2 API key. Disabled unless ADMIN_PASSWORD is set."""
from __future__ import annotations

import hmac
import os
import re
import tempfile
import urllib.request
import json
from pathlib import Path

ENV_PATH = Path(".env.local")


def enabled() -> bool:
    return bool(os.environ.get("ADMIN_PASSWORD"))


def _works(url: str, key: str) -> bool:
    # Same model and endpoint as embedding_client; bypasses the cache so the key is really tested.
    request = urllib.request.Request(
        url, data=json.dumps({"model": "param2-embedding", "input": ["key check"]}).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "param-client/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status == 200
    except Exception:
        return False


def _save(key: str) -> None:
    lines = ENV_PATH.read_text().splitlines() if ENV_PATH.exists() else []
    lines = [l for l in lines if l.split("=", 1)[0].strip() != "PARAM_API_KEY"] + ["PARAM_API_KEY=" + key]
    fd, temporary = tempfile.mkstemp(prefix=".env.local.", dir=ENV_PATH.parent)
    with os.fdopen(fd, "w") as target:
        target.write("\n".join(lines) + "\n")
    os.replace(temporary, ENV_PATH)


def handle(payload: dict, client) -> tuple[str, dict]:
    given = str(payload.get("password", "")).encode()
    if not enabled() or not hmac.compare_digest(given, os.environ["ADMIN_PASSWORD"].encode()):
        return "403 Forbidden", {"error": "Wrong password."}
    key = str(payload.get("key", "")).strip()
    if not re.fullmatch(r"[\x21-\x7e]{8,512}", key):
        return "400 Bad Request", {"error": "That doesn't look like an API key."}
    if not client.url or not _works(client.url, key):
        return "400 Bad Request", {"error": "Param 2 did not accept this key. Nothing was changed."}
    if payload.get("action") != "save":
        return "200 OK", {"message": "This key works."}
    _save(key)
    client.key = key
    os.environ["PARAM_API_KEY"] = key
    return "200 OK", {"message": "Saved. The website uses it now; restart the Telegram bot to use it there."}
