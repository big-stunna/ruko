"""Offline checks for Nazar: python3 tests_phase6.py"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nazar


class FakeClient:
    """Small deterministic stand-in; no network or model is used by tests."""
    def __init__(self):
        self.calls = []

    def embed(self, texts):
        self.calls.extend(texts)
        vectors = []
        for text in texts:
            lowered = text.casefold()
            if any(word in lowered for word in ("bijli", "बिजली", "மின்சார", "electricity")):
                vectors.append([1.0, 0.0, 0.0])
            elif any(word in lowered for word in ("parcel", "customs", "पार्सल", "பார்சல்")):
                vectors.append([0.0, 1.0, 0.0])
            else:
                vectors.append([0.0, 0.0, 1.0])
        return vectors


class NazarTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Path(self.temp.name) / "campaigns.json"
        self.client = FakeClient()
        self.path_patch = patch.object(nazar, "STORE_PATH", self.store)
        self.threshold_patch = patch.object(nazar, "SIMILARITY_THRESHOLD", 0.82)
        self.path_patch.start()
        self.threshold_patch.start()

    def tearDown(self):
        self.path_patch.stop()
        self.threshold_patch.stop()
        self.temp.cleanup()

    def test_redaction_precedes_embedding_storage_and_return(self):
        text = ("Name: Rahul Sharma, call +91 98765 43210, account number: 1234-5678, "
                "reference 123456789012, "
                "UPI rahul@okaxis, email rahul@example.com. Visit https://fake.example/pay?token=secret")
        result = nazar.add_report(text, self.client)
        serialized = self.store.read_text(encoding="utf-8")
        observed = serialized + json.dumps(result, ensure_ascii=False) + " ".join(self.client.calls)
        for private in ("Rahul", "98765", "1234-5678", "123456789012", "rahul@okaxis", "rahul@example.com", "token=secret"):
            self.assertNotIn(private, observed)
        self.assertIn("[redacted name]", result["examples"][0])
        self.assertIn("fake.example/pay", result["examples"][0])
        self.assertNotIn("?", result["examples"][0])

    def test_otp_and_pin_digits_are_never_stored(self):
        for text, secret in (("my OTP is 482913", "482913"), ("PIN 4821 bata diya", "4821"),
                             ("ओटीपी ४८२९१३ भेजा", "४८२९१३"), ("code 48 29 13", "48 29 13")):
            self.assertNotIn(secret, nazar.redact(text))

    def test_cross_script_reports_cluster_and_distinct_scam_does_not(self):
        reports = [
            "Electricity account suspended, pay immediately",
            "बिजली खाता बंद, तुरंत भुगतान करें",
            "மின்சாரக் கணக்கு நிறுத்தப்பட்டது, உடனே பணம் செலுத்துங்கள்",
            "Bijli account band, abhi payment karo",
        ]
        results = [nazar.add_report(report, self.client) for report in reports]
        self.assertEqual(len({item["id"] for item in results}), 1)
        self.assertEqual(results[-1]["count"], 4)
        self.assertEqual(set(results[-1]["scripts"]), {"Latin", "Devanagari", "Tamil"})
        self.assertTrue({"en", "hinglish", "hi", "ta"}.issubset(set(results[-1]["languages"])))
        different = nazar.add_report("Parcel held at customs, pay a release fee", self.client)
        self.assertNotEqual(results[0]["id"], different["id"])
        self.assertEqual(different["count"], 1)

    def test_duplicate_redacted_report_does_not_inflate_count_or_embed_again(self):
        one = nazar.add_report("Electricity account suspended. Call 9876543210", self.client)
        calls_after_first = len(self.client.calls)
        two = nazar.add_report("Electricity account suspended. Call 9876543210", self.client)
        self.assertEqual(one["id"], two["id"])
        self.assertEqual(two["count"], 1)
        self.assertEqual(len(self.client.calls), calls_after_first)
        self.assertEqual(len(nazar.campaigns()), 1)

    def test_demo_seed_is_explicit_and_marked(self):
        seeded = nazar.seed_demo_data(self.client)
        self.assertEqual(len(seeded), 2)
        self.assertTrue(all(item["demo"] is True for item in seeded))
        self.assertTrue(all(item["demo"] is True for item in nazar.campaigns()))

    def test_reports_do_not_join_demo_campaigns(self):
        demo = nazar.seed_demo_data(self.client)[0]
        live = nazar.add_report("Electricity account suspended, pay immediately", self.client)
        self.assertNotEqual(demo["id"], live["id"])
        self.assertFalse(live["demo"])

    def test_validation_and_cosine_zero_vector(self):
        with self.assertRaises(ValueError):
            nazar.add_report("  ", self.client)
        with self.assertRaises(ValueError):
            nazar.add_report("x" * (nazar.MAX_REPORT_LENGTH + 1), self.client)
        self.assertEqual(nazar._cosine([0.0], [1.0]), 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
