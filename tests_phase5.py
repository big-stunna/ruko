"""Offline unit tests for Phase 5 (Telegram bot)."""
from __future__ import annotations

import unittest

import jaanch_engine
import madad
import telegram_bot


class FakeClient:
    """Offline fake client for JaanchEngine and madad."""

    def __init__(self) -> None:
        self.api_calls = 0
        # Match the dimension of corpus_vectors.json if non-empty.
        sample_vec = next(iter(jaanch_engine.VECTORS.values()), [1.0, 0.0, 0.0, 0.0])
        self.dim = len(sample_vec)

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.api_calls += 1
        out = []
        for text in texts:
            vec = [0.0] * self.dim
            low = text.lower()
            if "already sent" in low or "money" in low or "upi" in low:
                vec[0] = 1.0
            elif "otp" in low:
                vec[1 % self.dim] = 1.0
            else:
                vec[2 % self.dim] = 1.0
            out.append(vec)
        return out


class TestTelegramBotPhase5(unittest.TestCase):
    def setUp(self) -> None:
        self.client = FakeClient()
        self.engine = jaanch_engine.JaanchEngine(client=self.client)
        self.seen: set[int] = set()

    def test_forwarded_message_calls_jaanch_and_adds_help_button(self) -> None:
        update = {
            "update_id": 101,
            "message": {
                "chat": {"id": 1, "type": "private"},
                "forward_origin": {"type": "user"},
                "text": "Urgent: send your OTP to 9876543210 or visit bit.ly/fake",
            },
        }
        actions = telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen)
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0]["method"], "sendMessage")
        payload = actions[0]["payload"]
        self.assertIn("red flags found", payload["text"])
        self.assertIn("reply_markup", payload)

    def test_help_command_returns_inline_buttons(self) -> None:
        update = {
            "update_id": 102,
            "message": {"chat": {"id": 2, "type": "private"}, "text": "/help"},
        }
        actions = telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen)
        self.assertEqual(len(actions), 1)
        keyboard = actions[0]["payload"]["reply_markup"]["inline_keyboard"]
        self.assertTrue(len(keyboard) >= 3)
        self.assertTrue(keyboard[0][0]["callback_data"].startswith("madad:"))

    def test_i_already_sent_it_calls_madad_with_inline_buttons(self) -> None:
        update = {
            "update_id": 103,
            "message": {"chat": {"id": 3, "type": "private"}, "text": "I already sent it"},
        }
        actions = telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen)
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0]["method"], "sendMessage")
        self.assertIn("reply_markup", actions[0]["payload"])

    def test_callback_query_madad_incident(self) -> None:
        update = {
            "update_id": 104,
            "callback_query": {
                "id": "cb1",
                "data": "madad:otp_shared",
                "message": {"chat": {"id": 4, "type": "private"}},
            },
        }
        actions = telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen)
        self.assertEqual(actions[0]["method"], "answerCallbackQuery")
        self.assertEqual(actions[1]["method"], "sendMessage")
        self.assertIn("1930", actions[1]["payload"]["text"])

    def test_group_guard_replies_only_on_hard_red_flag(self) -> None:
        harmless = {
            "update_id": 105,
            "message": {"chat": {"id": -100, "type": "group"}, "text": "Good morning everyone!"},
        }
        self.assertEqual(
            telegram_bot.handle_update(harmless, engine=self.engine, client=self.client, seen_updates=self.seen),
            [],
        )
        scam = {
            "update_id": 106,
            "message": {
                "chat": {"id": -100, "type": "group"},
                "text": "Send your OTP now at http://sbi.co.in.evil.com",
            },
        }
        actions = telegram_bot.handle_update(scam, engine=self.engine, client=self.client, seen_updates=self.seen)
        self.assertEqual(len(actions), 1)
        self.assertIn("red flags found", actions[0]["payload"]["text"])

    def test_harmless_group_message_is_never_sent_to_the_api(self) -> None:
        update = {"update_id": 108, "message": {"chat": {"id": -100, "type": "group"}, "text": "dinner at 8?"}}
        telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen)
        self.assertEqual(self.client.api_calls, 0)

    def test_duplicate_update_id_ignored(self) -> None:
        update = {
            "update_id": 107,
            "message": {"chat": {"id": 5, "type": "private"}, "text": "/start"},
        }
        first = telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen)
        second = telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen)
        self.assertEqual(len(first), 1)
        self.assertEqual(second, [])

    def test_stickers_photos_voice_no_crash_and_no_model_call(self) -> None:
        for idx, media_key in enumerate(("sticker", "photo", "voice"), start=200):
            update = {
                "update_id": idx,
                "message": {"chat": {"id": 6, "type": "private"}, media_key: {"file_id": "abc"}},
            }
            actions = telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen)
            self.assertEqual(len(actions), 1)
            self.assertIn("text messages", actions[0]["payload"]["text"])
        self.assertEqual(self.client.api_calls, 0)


if __name__ == "__main__":
    unittest.main()
