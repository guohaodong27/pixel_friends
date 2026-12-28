"""事件总线增量读取 + 配置缓存单测。运行: PYTHONPATH=src python -m unittest discover -s tests"""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import events, config


class TestReadAllIncremental(unittest.TestCase):
    def setUp(self):
        self.p = Path(tempfile.mkdtemp(prefix="pf_ev_")) / "log.jsonl"

    def test_append_and_reread(self):
        events.append(self.p, {"text": "a"})
        self.assertEqual([x["text"] for x in events.read_all(self.p)], ["a"])
        events.append(self.p, {"text": "b"})
        self.assertEqual([x["text"] for x in events.read_all(self.p)], ["a", "b"])

    def test_partial_line_not_consumed(self):
        events.append(self.p, {"text": "a"})
        events.read_all(self.p)
        with open(self.p, "a") as f:
            f.write('{"text": "half"')          # 写了一半的行
        self.assertEqual(len(events.read_all(self.p)), 1)
        with open(self.p, "a") as f:
            f.write('}\n')                       # 补完
        self.assertEqual([x["text"] for x in events.read_all(self.p)], ["a", "half"])

    def test_triggers_full_reread_on_shrink(self):
        events.append(self.p, {"text": "a"})
        events.append(self.p, {"text": "b"})
        events.read_all(self.p)
        self.p.write_text('{"text": "new"}\n')   # 文件被重写变小
        self.assertEqual([x["text"] for x in events.read_all(self.p)], ["new"])

    def test_returned_list_is_copy(self):
        events.append(self.p, {"text": "a"})
        r = events.read_all(self.p)
        r.clear()
        self.assertEqual(len(events.read_all(self.p)), 1)

    def test_missing_file(self):
        self.assertEqual(events.read_all(self.p), [])


class TestConfigCache(unittest.TestCase):
    def test_save_then_load_reflects_change(self):
        cfg = config.load_config()
        cfg["desktop"] = {"pos": [11, 22]}
        config.save_config(cfg)
        self.assertEqual(config.load_config()["desktop"]["pos"], [11, 22])
        cfg2 = config.load_config()
        cfg2["desktop"]["pos"] = [99, 99]        # 改返回值不应污染缓存
        self.assertEqual(config.load_config()["desktop"]["pos"], [11, 22])


if __name__ == "__main__":
    unittest.main()
