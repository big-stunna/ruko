"""Small WSGI server for the Jaanch website and same-origin API."""
from __future__ import annotations

import hmac
import json
import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from threading import Lock
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server
from socketserver import ThreadingMixIn

import admin
import madad
import nazar
import telegram_bot
from jaanch_engine import JaanchEngine

ROOT = Path(__file__).parent
ENGINE = JaanchEngine()
FONTS = {f"/fonts/anek-{script}.woff2" for script in ("latin", "devanagari", "tamil", "bangla", "gurmukhi", "gujarati", "odia", "telugu", "kannada", "malayalam")}
WINDOW_SECONDS = 60
MAX_REQUESTS_PER_WINDOW = 10
requests: dict[str, deque[float]] = defaultdict(deque)
request_lock = Lock()
webhook_seen: deque[int] = deque(maxlen=2048)
webhook_chats: dict[int, dict] = {}
webhook_lock = Lock()

def _telegram_webhook_config():
    return os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")

def _process_telegram_update(token: str, update: dict) -> None:
    try:
        with webhook_lock:
            actions = telegram_bot.handle_update(
                update,
                engine=ENGINE,
                seen_updates=webhook_seen,
                chats=webhook_chats,
            )
        for action in actions:
            telegram_bot._telegram_api(token, action["method"], action["payload"])
    except Exception as exc:
        print(f"Telegram webhook error: {type(exc).__name__}", flush=True)

class ThreadedWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True

class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        # Never log request bodies, query strings or headers (which may contain secrets).
        pass

def respond(start_response, status, payload, content_type="application/json; charset=utf-8"):
    body = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    start_response(status, [("Content-Type", content_type), ("Content-Length", str(len(body))),
                            ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                            ("Referrer-Policy", "strict-origin-when-cross-origin"),
                            ("Content-Security-Policy", "default-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'"),
                            ("Cache-Control", "no-store")])
    return [body]

def client_address(environ):
    # Behind a hosting proxy REMOTE_ADDR is the proxy, which would put every visitor in one bucket.
    forwarded = environ.get("HTTP_X_FORWARDED_FOR", "") if os.environ.get("TRUST_PROXY") == "1" else ""
    return forwarded.split(",")[0].strip() or environ.get("REMOTE_ADDR", "unknown")

def public_campaign(campaign):
    # Redaction can miss names, so report text is shown only once several people sent the same scam.
    show = campaign.get("demo") or campaign["count"] >= 3
    return {"id": campaign["id"], "count": campaign["count"], "scripts": campaign["scripts"],
            "last_seen": campaign["last_seen"], "demo": campaign.get("demo", False), "states": campaign.get("states", {}),
            "example": campaign["examples"][0] if show and campaign["examples"] else None}

def application(environ, start_response):
    method, path = environ.get("REQUEST_METHOD"), environ.get("PATH_INFO", "/")
    if method == "GET" and path == "/":
        try:
            return respond(start_response, "200 OK", (ROOT / "web" / "index.html").read_bytes(), "text/html; charset=utf-8")
        except OSError:
            return respond(start_response, "500 Internal Server Error", {"error":"Website unavailable."})
    if method == "GET" and path in FONTS:
        return respond(start_response, "200 OK", (ROOT / "web" / path.lstrip("/")).read_bytes(), "font/woff2")
    if method == "GET" and path == "/admin" and admin.enabled():
        return respond(start_response, "200 OK", (ROOT / "web" / "admin.html").read_bytes(), "text/html; charset=utf-8")
    if method == "GET" and path == "/health":
        return respond(start_response, "200 OK", {"status":"ok"})
    if method == "GET" and path == "/api/campaigns":
        return respond(start_response, "200 OK", [public_campaign(c) for c in nazar.campaigns()])
    if method == "POST" and path == "/telegram/webhook":
        token, secret = _telegram_webhook_config()
        if not token or not secret:
            return respond(start_response, "404 Not Found", {"error": "Not found."})
        provided = environ.get("HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN", "")
        if not provided or not hmac.compare_digest(provided, secret):
            return respond(start_response, "403 Forbidden", {"error": "Forbidden."})
        try:
            size = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError:
            size = 0
        if size <= 0 or size > 65536:
            return respond(start_response, "413 Payload Too Large", {"error": "Request size is invalid."})
        try:
            payload = json.loads(environ["wsgi.input"].read(size))
            if not isinstance(payload, dict):
                raise ValueError("Expected an object.")
        except (json.JSONDecodeError, ValueError):
            return respond(start_response, "400 Bad Request", {"error": "Request body must be valid JSON."})
        threading.Thread(target=_process_telegram_update, args=(token, payload), daemon=True).start()
        return respond(start_response, "200 OK", {"ok": True})
    if method != "POST" or path not in ("/api/check", "/api/help", "/api/report") and not (path == "/api/admin/key" and admin.enabled()):
        return respond(start_response, "404 Not Found", {"error":"Not found."})
    try:
        size = int(environ.get("CONTENT_LENGTH") or "0")
    except ValueError:
        size = 0
    if size <= 0 or size > 16000:
        return respond(start_response, "413 Payload Too Large", {"error":"Request size is invalid."})
    address = client_address(environ)
    now = time.monotonic()
    with request_lock:
        history = requests[address]
        while history and now - history[0] > WINDOW_SECONDS:
            history.popleft()
        if len(history) >= MAX_REQUESTS_PER_WINDOW:
            return respond(start_response, "429 Too Many Requests", {"error":"Please wait a minute before checking again."})
        history.append(now)
    try:
        payload = json.loads(environ["wsgi.input"].read(size))
        if not isinstance(payload, dict):
            raise ValueError("Expected an object.")
        language = payload.get("language", "en")
        if path == "/api/check":
            result = ENGINE.check(payload.get("text"), language)
        elif path == "/api/report":
            result = public_campaign(nazar.add_report(payload.get("text"), client=ENGINE.client, state=payload.get("state")))
        elif path == "/api/admin/key":
            status, result = admin.handle(payload, ENGINE.client)
            return respond(start_response, status, result)
        elif payload.get("incident_id"):
            result = madad.respond_for_incident(str(payload["incident_id"]), language)
        else:
            result = madad.respond(payload.get("text"), language, client=ENGINE.client)
        return respond(start_response, "200 OK", result)
    except json.JSONDecodeError:
        return respond(start_response, "400 Bad Request", {"error":"Request body must be valid JSON."})
    except ValueError as error:
        return respond(start_response, "400 Bad Request", {"error":str(error)})
    except Exception:
        # Provider diagnostics stay server-side; client receives fixed copy only.
        return respond(start_response, "503 Service Unavailable", {"error":"The checker is temporarily unavailable. Please verify through an official channel."})

def main():
    host = "0.0.0.0"
    port = int(__import__("os").environ.get("PORT", "8000"))
    with make_server(host, port, application, server_class=ThreadedWSGIServer, handler_class=QuietHandler) as httpd:
        print(f"Ruko server listening on {host}:{port}", flush=True)
        httpd.serve_forever()

if __name__ == "__main__":
    main()
