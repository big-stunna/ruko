"""Tests for deterministic scam explanations; no network client is used."""
import unittest

import jaanch_engine
from jaanch_engine import JaanchEngine, REFERENCE, VECTORS, split_sentences


class FakeClient:
    def __init__(self, vectors, fail=False):
        self.vectors = vectors
        self.calls = []
        self.api_calls = 0
        self.fail = fail

    def embed(self, texts):
        self.calls.append(list(texts))
        self.api_calls += 1
        if self.fail and len(texts) > 1:
            raise RuntimeError("offline")
        if len(texts) == 1:
            return [self.vectors[0]]
        return self.vectors[1:1 + len(texts)]


class ExplanationTests(unittest.TestCase):
    def scam_vector(self):
        row = next(row for row, _ in REFERENCE if row["label"] == "scam")
        return VECTORS.get(row["id"]) or jaanch_engine.PATTERN_VECTORS[row["id"]]

    def test_splitter_preserves_urls_decimals_and_caps(self):
        self.assertEqual(split_sentences("Pay Rs. 500. Visit https://a.example/x.y now! Fine"),
                         ["Pay Rs. 500.", "Visit https://a.example/x.y now! Fine"])
        parts = split_sentences("First proper sentence. Second proper sentence. Third proper sentence.")
        self.assertEqual(len(parts), 3)
        self.assertEqual(len(split_sentences(" ".join(f"Sentence number {i} is long enough." for i in range(12)))), 8)

    def test_suspicious_result_has_example_and_sentence_embed(self):
        base = self.scam_vector()
        client = FakeClient([base, base, [0.0 for _ in base]])
        engine = JaanchEngine(client=client)
        engine.semantic = lambda vector: (0.9, 0.1, [(0.9, next(row for row, _ in REFERENCE if row["label"] == "scam"))])
        message = "Your account is frozen today. Share the OTP to keep it active."
        result = engine.check(message)
        self.assertEqual(client.calls[0], [message])
        self.assertEqual(client.calls[1], ["Your account is frozen today.", "Share the OTP to keep it active."])
        self.assertEqual(result["danger_line"], "Your account is frozen today.")
        self.assertIsNotNone(result["looks_like"])
        self.assertTrue(result["looks_like"]["synthetic"])

    def test_extra_embed_failure_keeps_result_and_null_line(self):
        base = self.scam_vector()
        client = FakeClient([base], fail=True)
        engine = JaanchEngine(client=client)
        engine.semantic = lambda vector: (0.9, 0.1, [(0.9, next(row for row, _ in REFERENCE if row["label"] == "scam"))])
        result = engine.check("First proper sentence. Second proper sentence.")
        self.assertIsNone(result["danger_line"])
        self.assertEqual(result["verdict"], "red flags found")

    def test_nonsuspicious_result_skips_explanations_and_extra_call(self):
        normal = next(row for row, _ in REFERENCE if row["label"] != "scam")
        vector = VECTORS.get(normal["id"]) or jaanch_engine.PATTERN_VECTORS[normal["id"]]
        client = FakeClient([vector])
        result = JaanchEngine(client=client).check("A routine message. Another ordinary sentence.")
        self.assertIsNone(result["danger_line"])
        self.assertIsNone(result["looks_like"])
        self.assertEqual(len(client.calls), 1)


if __name__ == "__main__":
    unittest.main()
