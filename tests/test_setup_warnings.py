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
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p_dir = mock.patch.object(config, "DATA_DIR", config.Path(self.tmp.name))
        self.p_dir.start()
        self.addCleanup(self.p_dir.stop)
        self.sent = []
        self.p_notify = mock.patch.object(life.events, "notify",
                                          side_effect=lambda kind, text, *a, **k: self.sent.append((kind, text)))
        self.p_notify.start()
        self.addCleanup(self.p_notify.stop)
        self.p_issues = mock.patch.object(life, "setup_issues", return_value=[("llm", "测试提示")])
        self.p_issues.start()
        self.addCleanup(self.p_issues.stop)

    def test_once_per_day_no_pet_needed(self):
        life.check_setup_warnings()   # 无宠物状态也应提醒
        life.check_setup_warnings()
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0][0], "setup")
        self.assertTrue((config.Path(self.tmp.name) / "setup_warns.json").exists())

    def test_again_next_day(self):
        import json
        (config.Path(self.tmp.name) / "setup_warns.json").write_text(
            json.dumps({"llm": "2000-01-01"}), encoding="utf-8")
        life.check_setup_warnings()
        self.assertEqual(len(self.sent), 1)

    def test_cleared_when_resolved(self):
        import json
        (config.Path(self.tmp.name) / "setup_warns.json").write_text(
            json.dumps({"llm": "2000-01-01"}), encoding="utf-8")
        with mock.patch.object(life, "setup_issues", return_value=[]):
            life.check_setup_warnings()
        self.assertEqual(json.loads((config.Path(self.tmp.name) / "setup_warns.json").read_text(
            encoding="utf-8")), {})
        self.assertEqual(self.sent, [])


class TestPresetLines(unittest.TestCase):
    def test_reminder_variants(self):
        from console_pet import setup_lines
        for key in ("ccswitch_missing", "ccswitch_empty", "llm"):
            self.assertGreaterEqual(len(setup_lines.REMINDERS[key]), 2)
            t = setup_lines.reminder(key, "原因X", "2026-12-29")
            self.assertIn("原因X", t)
            self.assertEqual(t, setup_lines.reminder(key, "原因X", "2026-12-29"))  # 当天稳定
        days = {setup_lines.reminder("llm", "r", f"2026-12-{d:02d}") for d in range(1, 15)}
        self.assertGreater(len(days), 1)   # 跨天有变化

    def test_match_help(self):
        from console_pet import setup_lines as sl
        self.assertEqual(sl.match_help("知道啦"), "ack")
        self.assertEqual(sl.match_help("怎么配置？"), "general")
        self.assertEqual(sl.match_help("库在哪？"), "ccswitch")
        self.assertEqual(sl.match_help("怎么配 LLM？"), "llm")
        self.assertIsNone(sl.match_help("今天天气不错"))

    def test_help_reply_tree_shape(self):
        from console_pet import setup_lines as sl
        for topic in ("general", "ccswitch", "llm"):
            bubbles, quick, tree = sl.help_reply(topic)
            self.assertTrue(bubbles)
            self.assertEqual([n["label"] for n in tree], quick)
            for n in tree:
                self.assertTrue(n["reply"])
                for sub in n["quick_replies"]:
                    self.assertTrue(sub["reply"])

    def test_chat_reply_help_offline(self):
        from console_pet import chat, state
        st = state.default_state()
        st.update({"name": "测试", "genome": {"seed": 1}, "hatched": True})
        def boom(*a, **k):
            raise AssertionError("LLM should not be called for preset help")
        with mock.patch.object(chat.llm, "ask_json", side_effect=boom), \
             mock.patch.object(chat.llm, "ask", side_effect=boom):
            r = chat.reply(st, "怎么配置？", want_quick=True)
        self.assertTrue(r["bubbles"])
        self.assertTrue(r["quick_tree"])
        self.assertIn("pf setup", " ".join(r["bubbles"]) + " ".join(
            x["reply"][0] for n in r["quick_tree"] for x in [n] if n["reply"]))


if __name__ == "__main__":
    unittest.main()
