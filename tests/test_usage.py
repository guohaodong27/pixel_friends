# -*- coding: utf-8 -*-
"""cc-switch 用量读取单测：rollups 优先 / 逐请求日志回退 / semantics 去重。"""
import os, sqlite3, tempfile, unittest
from unittest import mock
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import config, usage

SCHEMA = """
CREATE TABLE usage_daily_rollups (date TEXT, input_tokens INT, output_tokens INT,
  cache_read_tokens INT, cache_creation_tokens INT);
CREATE TABLE proxy_request_logs (created_at INT, input_tokens INT, output_tokens INT,
  cache_read_tokens INT, cache_creation_tokens INT, input_token_semantics INT);
"""

class TestUsage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "cc-switch.db")
        self.con = sqlite3.connect(self.db)
        self.con.executescript(SCHEMA)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.con.close)   # LIFO：先关连接再删目录（Windows 文件锁）

    def _read(self):
        with mock.patch.object(config, "CCSWITCH_DB", config.Path(self.db)):
            return usage.energy_by_date("2026-01-01")

    def test_rollups_primary(self):
        self.con.execute("INSERT INTO usage_daily_rollups VALUES ('2026-12-28',1000,500,2000,0)")
        self.con.commit()
        # (1000+500+0.1*2000)/1000 = 1.7
        self.assertEqual(self._read(), {"2026-12-28": 1.7})

    def test_logs_fallback_semantics(self):
        import time, calendar
        ts = calendar.timegm(time.strptime("2026-12-28", "%Y-%m-%d")) + 12*3600
        # semantics=1: input 含缓存 → (421+703+0.1*352000)/1000 = 36.324
        self.con.execute("INSERT INTO proxy_request_logs VALUES (?,?,?,?,?,1)",
                         (ts, 352421, 703, 352000, 0))
        # semantics=0: input 不含缓存 → (1000+500+0.1*2000)/1000 = 1.7
        self.con.execute("INSERT INTO proxy_request_logs VALUES (?,?,?,?,?,0)",
                         (ts, 1000, 500, 2000, 0))
        self.con.commit()
        got = self._read()
        self.assertEqual(set(got), {"2026-12-28"})
        self.assertAlmostEqual(got["2026-12-28"], 36.324 + 1.7, places=6)

    def test_empty_db(self):
        self.con.commit()
        self.assertEqual(self._read(), {})

    def test_missing_db(self):
        with mock.patch.object(config, "CCSWITCH_DB", config.Path(self.db + ".nope")):
            self.assertEqual(usage.energy_by_date("2026-01-01"), {})

if __name__ == "__main__":
    unittest.main()
