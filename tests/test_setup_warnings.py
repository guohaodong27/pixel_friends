# -*- coding: utf-8 -*-
"""配置问题主动提示单测：检测/节流/恢复清除。"""
import os, sqlite3, tempfile, unittest
from unittest import mock
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import config, life, llm, usage


class TestLlmSetupIssue(unittest.TestCase):
    def _cfg(self, d):
        return mock.patch.object(config, "load_config", return_value={"llm": d})

    def test_none_is_intentional(self):
        with self._cfg({"protocol": "none"}):
            self.assertIsNone(llm.setup_issue())

    def test_responses_missing_key(self):
        with self._cfg({"protocol": "responses", "base_url": "https://x/v1", "api_key": "", "model": "m"}):
            self.assertIn("api_key", llm.setup_issue())

    def test_responses_configured(self):
        with self._cfg({"protocol": "responses", "base_url": "https://x/v1", "api_key": "k", "model": "m"}):
            self.assertIsNone(llm.setup_issue())

    def test_claude_cli_missing(self):
        with self._cfg({"protocol": "claude-cli"}), mock.patch("shutil.which", return_value=None):
            self.assertIn("claude", llm.setup_issue())


class TestUsageDbIssue(unittest.TestCase):
    def test_missing(self):
        with mock.patch.object(config, "CCSWITCH_DB", config.Path("/nonexistent/cc.db")):
            self.assertIn("找不到", usage.db_issue())

    def test_empty(self):
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "cc.db")
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE usage_daily_rollups (date TEXT)")
            con.execute("CREATE TABLE proxy_request_logs (created_at INT)")
            con.commit(); con.close()
            with mock.patch.object(config, "CCSWITCH_DB", config.Path(db)):
                self.assertIn("空", usage.db_issue())

    def test_has_data(self):
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "cc.db")
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE proxy_request_logs (created_at INT)")
            con.execute("INSERT INTO proxy_request_logs VALUES (1)")
            con.commit(); con.close()
            with mock.patch.object(config, "CCSWITCH_DB", config.Path(db)):
                self.assertIsNone(usage.db_issue())


class TestSetupWarnings(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.p_notify = mock.patch.object(life.events, "notify",
                                          side_effect=lambda kind, text, *a, **k: self.sent.append((kind, text)))
        self.p_notify.start()
        self.addCleanup(self.p_notify.stop)
        self.p_issues = mock.patch.object(life, "setup_issues", return_value=[("llm", "测试提示")])
        self.p_issues.start()
        self.addCleanup(self.p_issues.stop)

    def test_once_per_day(self):
        st = {}
        life._setup_warnings(st)
        life._setup_warnings(st)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0][0], "setup")

    def test_again_next_day(self):
        st = {"setup_warns": {"llm": "2000-01-01"}}
        life._setup_warnings(st)
        self.assertEqual(len(self.sent), 1)

    def test_cleared_when_resolved(self):
        st = {"setup_warns": {"llm": "2000-01-01"}}
        with mock.patch.object(life, "setup_issues", return_value=[]):
            life._setup_warnings(st)
        self.assertEqual(st["setup_warns"], {})
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
