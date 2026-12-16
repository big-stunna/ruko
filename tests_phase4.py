"""Offline unit tests for Phase 4 (Madad)."""
from __future__ import annotations

import unittest
from unittest import mock

import madad


class FakeParam2Client:
    """Deterministic offline embedding client for Madad tests."""

    def __init__(self, mapping: dict[str, list[float]] | None = None) -> None:
        self.mapping = mapping or {}
        self.api_calls = 0

    def _vector_for(self, text: str) -> list[float]:
        if text in self.mapping:
            return self.mapping[text]
        low = text.lower()
        if "otp" in low or "pin" in low:
            return [1.0, 0.0, 0.0, 0.0]
        if "money" in low or "upi" in low or "transferred" in low:
            return [0.0, 1.0, 0.0, 0.0]
        if "sim" in low or "swapped" in low:
            return [0.0, 0.0, 1.0, 0.0]
        if "no network since morning" in low:
            # Weak/ambiguous signal: below threshold (cosine ~0.5 with sim_suspension).
            return [0.5, 0.5, 0.5, 0.5]
        return [0.0, 0.0, 0.0, 1.0]

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.api_calls += 1
        return [self._vector_for(t) for t in texts]


class TestMadadPhase4(unittest.TestCase):
    def setUp(self) -> None:
        # Offline tests use fake vectors, so never load the precomputed real ones.
        patcher = mock.patch.object(madad, "VECTORS_PATH", madad.DATA / "no-such-vectors.json")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_confident_match_returns_ordered_steps_and_sources(self) -> None:
        client = FakeParam2Client()
        res = madad.respond("I shared my OTP with a caller", language="en", client=client)
        self.assertEqual(res["status"], "matched")
        self.assertEqual(res["incident_id"], "otp_shared")
        self.assertTrue(len(res["steps"]) >= 3)
        self.assertTrue(all(url.startswith("https://") for url in res["source_urls"]))
        self.assertEqual(res["helpline"], "1930")
        self.assertIn("What may happen next", res["what_next"])
        self.assertTrue(res["warn_family"])

    def test_close_top_two_returns_clarify_question_with_options(self) -> None:
        # Vector between otp_shared [1,0,0,0] and money_sent [0,1,0,0] -> both ~0.707, diff 0.0
        # Use [0.78, 0.75, 0.0, 0.0] normalized -> both > 0.72? Actually:
        # With [1, 0.98, 0, 0], cosine with [1,0,0,0] is ~0.714; let's use threshold=0.65 or
        # better: give [0.85, 0.83, 0, 0] -> cosine with [1,0,0,0] is 0.715, with [0.95, 0.93, 0, 0] same.
        # Wait: cosine([a, b, 0, 0], [1, 0, 0, 0]) = a / sqrt(a^2 + b^2) <= 0.72 when a ~= b!
        # So to test close top-2 above threshold, we pass two close incident vectors via mapping.
        mapping = {
            madad.INCIDENT_PROMPTS["otp_shared"]: [1.0, 0.2, 0.0, 0.0],
            madad.INCIDENT_PROMPTS["money_sent"]: [0.98, 0.25, 0.0, 0.0],
            "ambiguous case": [1.0, 0.22, 0.0, 0.0],
        }
        client = FakeParam2Client(mapping=mapping)
        res = madad.respond("ambiguous case", language="en", client=client)
        self.assertEqual(res["status"], "clarify")
        self.assertIsNone(res["incident_id"])
        self.assertEqual(res["steps"], [])
        self.assertTrue(res["question"])
        self.assertEqual(len(res["options"]), 2)
        option_ids = {opt["id"] for opt in res["options"]}
        self.assertEqual(option_ids, {"otp_shared", "money_sent"})

    def test_no_network_since_morning_not_confident_sim_swap(self) -> None:
        client = FakeParam2Client()
        res = madad.respond("No network since morning", language="en", client=client)
        self.assertNotEqual(res["status"], "matched")
        self.assertNotEqual(res["incident_id"], "sim_suspension")
        self.assertTrue(res["options"])

    def test_all_incidents_render_in_all_supported_languages(self) -> None:
        for lang in madad.SUPPORTED_LANGUAGES:
            for row in madad.INCIDENTS:
                res = madad.respond_for_incident(row["id"], language=lang)
                self.assertEqual(res["status"], "matched")
                self.assertEqual(res["language"], lang)
                self.assertTrue(res["incident_name"], f"Missing name for {row['id']} in {lang}")
                self.assertTrue(res["steps"], f"Missing steps for {row['id']} in {lang}")
                self.assertTrue(all(isinstance(s, str) and s.strip() for s in res["steps"]))
                self.assertTrue(res["source_urls"])
                self.assertTrue(res["message"])
                self.assertTrue(res["what_next"])
                self.assertTrue(res["warn_family"])

    def test_input_validation_and_language_fallback(self) -> None:
        client = FakeParam2Client()
        with self.assertRaises(ValueError):
            madad.respond("   ", language="en", client=client)
        with self.assertRaises(ValueError):
            madad.respond("a" * 2001, language="en", client=client)
        res = madad.respond("I shared my OTP", language="fr", client=client)
        self.assertEqual(res["language"], "en")


if __name__ == "__main__":
    unittest.main()
