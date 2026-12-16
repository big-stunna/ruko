"""Phase 3 deterministic URL, red-flag and Jaanch decision audits."""
import unittest
import io
import json

from jaanch_engine import CORPUS, VECTORS, JaanchEngine, normalize_digits, parse_urls, red_flags
from server import application, requests as server_requests


class FixedClient:
    def __init__(self, vector):
        self.vector = vector
        self.api_calls = 0
    def embed(self, texts):
        self.api_calls += 1
        return [self.vector for _ in texts]


class JaanchRulesAudit(unittest.TestCase):
    def test_uppercase_official_domain_normalizes(self):
        urls = parse_urls("HTTPS://WWW.SBI.CO.IN/Account")
        self.assertEqual(urls[0]["host"], "www.sbi.co.in")
        flags, *_ = red_flags("Open HTTPS://WWW.SBI.CO.IN/Account")
        self.assertNotIn("domain_not_allowlisted", flags)

    def test_nested_lookalike_domain(self):
        flags, urls, *_ = red_flags("Visit https://sbi.co.in.evil.example/pay")
        self.assertIn("domain_not_allowlisted", flags)
        self.assertIn("lookalike_domain", flags)
        self.assertEqual(urls[0]["host"], "sbi.co.in.evil.example")

    def test_punycode_domain(self):
        flags, *_ = red_flags("Visit https://xn--sbi-co-in.example/login")
        self.assertIn("punycode_domain", flags)

    def test_devanagari_digits_and_personal_mobile(self):
        self.assertEqual(normalize_digits("९८७६५४३२१०"), "9876543210")
        flags, _, numbers, _ = red_flags("Call ९८७६५४३२१० now")
        self.assertIn("personal_mobile_number", flags)
        self.assertEqual(numbers, ["9876543210"])

    def test_shortener(self):
        flags, *_ = red_flags("https://bit.ly/claim")
        self.assertIn("shortened_link", flags)

    def test_otp_and_pin_requests(self):
        self.assertIn("otp_or_pin_request", red_flags("Send your OTP now")[0])
        self.assertIn("otp_or_pin_request", red_flags("अपना पिन बताएं")[0])
        self.assertNotIn("otp_or_pin_request", red_flags("Never share OTP with callers")[0])

    def test_apk_install_request(self):
        self.assertIn("apk_install_request", red_flags("Install this app to claim your parcel")[0])

    def test_aapki_is_not_an_apk_request(self):
        self.assertNotIn("apk_install_request", red_flags("aapki train 2 ghante late hai")[0])
        self.assertIn("apk_install_request", red_flags("ye apk install karo")[0])
        self.assertIn("apk_install_request", red_flags("open invoice.apk now")[0])

    def test_upi_transfer_request(self):
        flags, _, _, upi_ids = red_flags("Send money through UPI to demo@okaxis")
        self.assertIn("upi_transfer_request", flags)
        self.assertEqual(upi_ids, ["demo@okaxis"])

    def test_allowlisted_domain_does_not_cancel_otp_flag(self):
        flags, *_ = red_flags("https://sbi.co.in asks for your OTP")
        self.assertIn("otp_or_pin_request", flags)
        self.assertNotIn("domain_not_allowlisted", flags)

    def test_explicit_warning_does_not_trigger_request_flags(self):
        flags, *_ = red_flags("Never share your OTP. Do not install this app or send money through UPI.")
        self.assertNotIn("otp_or_pin_request", flags)
        self.assertNotIn("apk_install_request", flags)
        self.assertNotIn("upi_transfer_request", flags)

    def test_short_input_and_empty_input(self):
        benign = next(r for r in CORPUS if r["id"] == "tr-en-benign-0-0")
        engine = JaanchEngine(FixedClient(VECTORS[benign["id"]]))
        result = engine.check("Good morning")
        self.assertEqual(result["verdict"], "can't verify")
        self.assertEqual(result["red_flags"], [])
        with self.assertRaises(ValueError):
            engine.check("   ")

    def test_same_power_bill_claim_has_distinct_verdict(self):
        genuine = next(r for r in CORPUS if r["id"] == "tr-en-genuine-1-0")
        scam = next(r for r in CORPUS if r["id"] == "tr-en-scam-1-0")
        real_result = JaanchEngine(FixedClient(VECTORS[genuine["id"]])).check(
            "Your electricity bill was paid; this is the receipt. https://www.kseb.in/bill")
        fake_result = JaanchEngine(FixedClient(VECTORS[scam["id"]])).check(
            "Your electricity bill is overdue. Pay a fee and send your OTP at https://kseb.in.evil.example/pay")
        self.assertEqual(real_result["verdict"], "matches official channels")
        self.assertEqual(fake_result["verdict"], "red flags found")

    def test_input_length_cap(self):
        engine = JaanchEngine(FixedClient([1.0]))
        with self.assertRaisesRegex(ValueError, "2000"):
            engine.check("a" * 2001)
        self.assertEqual(engine.client.api_calls, 0)


class HTTPRouteAudit(unittest.TestCase):
    def request(self, method, path, body=b"", remote="198.51.100.21"):
        environ = {"REQUEST_METHOD":method,"PATH_INFO":path,"CONTENT_LENGTH":str(len(body)),
                   "REMOTE_ADDR":remote,"wsgi.input":io.BytesIO(body)}
        result = {}
        def start_response(status, headers):
            result["status"] = status
            result["headers"] = dict(headers)
        result["body"] = b"".join(application(environ, start_response))
        return result

    def test_health_and_static_page(self):
        health = self.request("GET", "/health")
        self.assertEqual(health["status"], "200 OK")
        page = self.request("GET", "/")
        self.assertEqual(page["status"], "200 OK")
        self.assertIn(b"Savdhaan rahiye,", page["body"])
        self.assertEqual(page["headers"]["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", page["headers"]["Content-Security-Policy"])

    def test_invalid_json_has_fixed_error(self):
        response = self.request("POST", "/api/check", b"{")
        self.assertEqual(response["status"], "400 Bad Request")
        self.assertEqual(json.loads(response["body"])["error"], "Request body must be valid JSON.")

    def test_request_body_limit(self):
        response = self.request("POST", "/api/check", b" " * 16001)
        self.assertEqual(response["status"], "413 Payload Too Large")

    def test_per_ip_rate_limit(self):
        remote = "198.51.100.22"
        server_requests.pop(remote, None)
        body = json.dumps({"text":"","language":"en"}).encode()
        for _ in range(10):
            self.assertEqual(self.request("POST", "/api/check", body, remote)["status"], "400 Bad Request")
        response = self.request("POST", "/api/check", body, remote)
        self.assertEqual(response["status"], "429 Too Many Requests")


class KsebAndProxyTests(unittest.TestCase):
    def test_kseb_only_suggested_for_kerala(self):
        import jaanch_engine
        row = {"label": "scam", "intent": "power_cut", "claimed_service": "kseb", "text": "x"}
        class Client:
            api_calls = 0
            def embed(self, texts): return [[1.0]]
        engine = jaanch_engine.JaanchEngine(client=Client())
        engine.semantic = lambda vector: (0.9, 0.1, [(0.9, row)])
        self.assertIsNone(engine.check("Your power will be cut tonight in Jaipur")["official_domain"])
        self.assertEqual(engine.check("KSEB: your power will be cut tonight")["official_domain"], "kseb.in")

    def test_client_address(self):
        import os, server
        from unittest.mock import patch
        env = {"REMOTE_ADDR": "10.0.0.1", "HTTP_X_FORWARDED_FOR": "203.0.113.7, 10.0.0.1"}
        with patch.dict(os.environ, {"TRUST_PROXY": ""}):
            self.assertEqual(server.client_address(env), "10.0.0.1")
        with patch.dict(os.environ, {"TRUST_PROXY": "1"}):
            self.assertEqual(server.client_address(env), "203.0.113.7")


if __name__ == "__main__":
    unittest.main(verbosity=2)
