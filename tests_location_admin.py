import os, tempfile, unittest
from pathlib import Path
from unittest import mock

import admin
import nazar


class FakeClient:
    url, key = "https://example.invalid", "old-key-123"
    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


class StateTests(unittest.TestCase):
    def test_counts_only_known_states(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(nazar, "STORE_PATH", Path(d) / "s.json"):
            nazar.add_report("pay the fee now one", FakeClient(), state="Kerala")
            nazar.add_report("pay the fee now two", FakeClient(), state="<script>")
            c = nazar.add_report("pay the fee now three", FakeClient(), state="Kerala")
            self.assertEqual(c["count"], 3)
            self.assertEqual(c["states"], {"Kerala": 2})


@mock.patch.dict(os.environ, {"ADMIN_PASSWORD": "right"})
class AdminTests(unittest.TestCase):
    def test_wrong_password_never_tests_key(self):
        with mock.patch.object(admin, "_works") as works:
            self.assertTrue(admin.handle({"password": "no", "key": "new-key-123"}, FakeClient())[0].startswith("403"))
            works.assert_not_called()

    def test_bad_key_not_saved(self):
        c = FakeClient()
        with mock.patch.object(admin, "_works", return_value=False), mock.patch.object(admin, "_save") as save:
            self.assertTrue(admin.handle({"password": "right", "key": "new-key-123", "action": "save"}, c)[0].startswith("400"))
            save.assert_not_called()
        self.assertEqual(c.key, "old-key-123")

    def test_save_keeps_other_env_lines(self):
        c = FakeClient()
        with tempfile.TemporaryDirectory() as d:
            env = Path(d) / ".env.local"
            env.write_text("OTHER=1\nPARAM_API_KEY=old\n")
            with mock.patch.object(admin, "ENV_PATH", env), mock.patch.object(admin, "_works", return_value=True):
                self.assertTrue(admin.handle({"password": "right", "key": "new-key-123", "action": "save"}, c)[0].startswith("200"))
            self.assertEqual(env.read_text(), "OTHER=1\nPARAM_API_KEY=new-key-123\n")
        self.assertEqual(c.key, "new-key-123")


if __name__ == "__main__":
    unittest.main()
