"""Tests for the Telegram webhook route in server.py."""
from __future__ import annotations

import io
import json
import os
import threading
import unittest
from unittest import mock

import server


def _call_webhook(body: bytes, secret_header: str | None = None):
    environ = {
        "REQUEST_METHOD": "POST",
        "PATH_INFO": "/telegram/webhook",
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": io.BytesIO(body),
    }
    if secret_header is not None:
        environ["HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN"] = secret_header

    captured = {}

    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)

    resp_body = b"".join(server.application(environ, start_response))
    return captured["status"], json.loads(resp_body.decode("utf-8"))


class TelegramWebhookTests(unittest.TestCase):
    def setUp(self):
        server.webhook_seen.clear()
        server.webhook_chats.clear()

    def test_disabled_when_env_missing(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TELEGRAM_BOT_TOKEN", None)
            os.environ.pop("TELEGRAM_WEBHOOK_SECRET", None)
            status, data = _call_webhook(b'{"update_id": 1}', secret_header="abc")
            self.assertEqual(status, "404 Not Found")
            self.assertEqual(data["error"], "Not found.")

    def test_missing_secret_header_rejected(self):
        with mock.patch.dict(
            os.environ,
            {"TELEGRAM_BOT_TOKEN": "fake-token", "TELEGRAM_WEBHOOK_SECRET": "top-secret"},
        ):
            status, _ = _call_webhook(b'{"update_id": 1}', secret_header=None)
            self.assertEqual(status, "403 Forbidden")

    def test_wrong_secret_header_rejected(self):
        with mock.patch.dict(
            os.environ,
            {"TELEGRAM_BOT_TOKEN": "fake-token", "TELEGRAM_WEBHOOK_SECRET": "top-secret"},
        ):
            status, _ = _call_webhook(b'{"update_id": 1}', secret_header="wrong-secret")
            self.assertEqual(status, "403 Forbidden")

    def test_valid_update_processes_in_background_with_fake_client(self):
        called = threading.Event()
        calls = []

        def fake_telegram_api(token, method, payload, timeout=35.0):
            calls.append((token, method, payload))
            called.set()
            return {"ok": True, "result": {}}

        update = {
            "update_id": 42,
            "message": {
                "chat": {"id": 999},
                "text": "/start",
            },
        }
        with (
            mock.patch.dict(
                os.environ,
                {"TELEGRAM_BOT_TOKEN": "fake-token", "TELEGRAM_WEBHOOK_SECRET": "top-secret"},
            ),
            mock.patch("telegram_bot._telegram_api", side_effect=fake_telegram_api),
        ):
            status, data = _call_webhook(json.dumps(update).encode("utf-8"), secret_header="top-secret")
            self.assertEqual(status, "200 OK")
            self.assertEqual(data, {"ok": True})
            self.assertTrue(called.wait(timeout=2.0), "Background thread did not call _telegram_api")
            self.assertEqual(calls[0][0], "fake-token")
            self.assertEqual(calls[0][1], "sendMessage")
            self.assertEqual(calls[0][2]["chat_id"], 999)


if __name__ == "__main__":
    unittest.main()
