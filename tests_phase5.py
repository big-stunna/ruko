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
        self.assertIn("🔴", payload["text"])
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
        self.assertIn("🔴", actions[0]["payload"]["text"])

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

    def _say(self, uid, chat_id, text):
        update = {"update_id": uid, "message": {"chat": {"id": chat_id, "type": "private"}, "text": text}}
        return telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen, chats=self.chats)

    def _tap(self, uid, chat_id, data):
        update = {"update_id": uid, "callback_query": {"id": "x", "data": data, "message": {"chat": {"id": chat_id}}}}
        return telegram_bot.handle_update(update, engine=self.engine, client=self.client, seen_updates=self.seen, chats=self.chats)

    def test_hindi_message_gets_hindi_reply_without_internal_ids(self) -> None:
        self.chats = {}
        text = self._say(301, 31, "अपना ओटीपी भेजें")[0]["payload"]["text"]
        self.assertRegex(text, "[\u0900-\u097f]")
        for raw in ("otp_or_pin_request", "asks_for_code", "Verdict:"):
            self.assertNotIn(raw, text)

    def test_chosen_language_sticks(self) -> None:
        self.chats = {}
        self._tap(302, 32, "lang:hinglish")
        self.assertIn("Sambhalo", self._say(303, 32, "/help")[0]["payload"]["text"])
        self.assertIn("Phir likho", self._say(304, 32, "/help")[0]["payload"]["text"])

    def test_free_text_after_help_goes_to_sambhlo(self) -> None:
        self.chats = {}
        self._say(305, 33, "/help")
        called = []
        original = madad.respond
        def fake(text, language="en", client=None):
            called.append(text)
            return madad.respond_for_incident("otp_shared", language)
        madad.respond = fake
        try:
            self._say(306, 33, "a man on the phone got my code")
        finally:
            madad.respond = original
        self.assertEqual(called, ["a man on the phone got my code"])

    def test_help_mode_ends_after_one_unmatched_message(self) -> None:
        self.chats = {}
        self._say(310, 35, "/help")
        original = madad.respond
        madad.respond = lambda text, language="en", client=None: {"status": "uncertain", "message": "not matched"}
        try:
            self._say(311, 35, "something odd happened")
        finally:
            madad.respond = original
        self.assertIn("🔴", self._say(312, 35, "send your otp now")[0]["payload"]["text"])

    def test_english_after_hindi_is_answered_in_english(self) -> None:
        self.chats = {}
        self._say(313, 36, "अपना ओटीपी भेजें")
        self.assertNotRegex(self._say(314, 36, "send your otp now")[0]["payload"]["text"], "[\u0900-\u097f]")

    def test_batao_button_reports_last_message_once(self) -> None:
        self.chats = {}
        self._say(307, 34, "send your otp now")
        called = []
        original = telegram_bot.nazar.add_report
        telegram_bot.nazar.add_report = lambda text, client=None: called.append(text) or {"count": 2}
        try:
            first = self._tap(308, 34, "batao")
            second = self._tap(309, 34, "batao")
        finally:
            telegram_bot.nazar.add_report = original
        self.assertEqual(called, ["send your otp now"])
        self.assertIn("2", first[1]["payload"]["text"])
        self.assertIn("any more", second[1]["payload"]["text"])


if __name__ == "__main__":
    unittest.main()
