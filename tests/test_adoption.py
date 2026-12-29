"""领养中心单测：店面场景渲染 / 每日更换限额 / 店员与物种设定降级。
运行: PYTHONPATH=src python -m unittest discover -s tests"""
import os, tempfile, unittest
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import adoption, clerk, llm, chat


class TestScene(unittest.TestCase):
    def test_scene_dims_and_clerk_rect(self):
        grid, rect = adoption.render_scene()
        self.assertEqual(len(grid), adoption.SCENE_H)
        self.assertEqual(len(grid[0]), adoption.SCENE_W)
        x, y, w, h = rect                      # 店员悬停判定区在场景内
        self.assertTrue(0 <= x < adoption.SCENE_W and 0 <= y < adoption.SCENE_H)
        self.assertTrue(x + w <= adoption.SCENE_W and y + h <= adoption.SCENE_H)


class TestDailyLimit(unittest.TestCase):
    def test_limit_range_and_stable_same_day(self):
        d = adoption.limit_state()
        self.assertTrue(3 <= d["max"] <= 5)    # 每天随机3~5次
        self.assertEqual(d["remaining"], d["max"])
        self.assertEqual(adoption.limit_state()["max"], d["max"])   # 同一天不变

    def test_use_regen_exhausts(self):
        d = adoption.limit_state()
        for i in range(d["max"]):
            self.assertTrue(adoption.use_regen(), f"第{i+1}次应成功")
        self.assertFalse(adoption.use_regen())  # 用完→店长去进货
        self.assertEqual(adoption.limit_state()["remaining"], 0)


class TestClerkFallback(unittest.TestCase):
    def test_greet_fallback_when_llm_down(self):
        orig = llm.ask
        llm.ask = lambda *a, **k: None
        try:
            self.assertEqual(clerk.greet(), clerk.GREET_FALLBACK)
            r = clerk.reply([("user", "想要一只兔子")], "毛要软软的", False)
            self.assertIn(r, clerk.REPLY_FALLBACK)
        finally:
            llm.ask = orig


class TestDesignFullFallback(unittest.TestCase):
    def test_design_full_defaults_when_llm_down(self):
        orig_dp, orig_aj = chat.design_pet, llm.ask_json
        chat.design_pet = lambda d, p: {"genome": {"base": "#fff"}, "name": "小测试"}
        llm.ask_json = lambda *a, **k: None
        try:
            r = adoption.design_full("一只兔子", None)
            self.assertEqual(r["name"], "小测试")
            self.assertEqual(r["species"], "小测试")       # 无LLM→用名字兜底
            self.assertEqual(r["style"], "童话")
            self.assertIn("行星", r["lore"])               # 遥远行星背景设定
            self.assertIn("善待", r["lore"])
        finally:
            chat.design_pet, llm.ask_json = orig_dp, orig_aj


if __name__ == "__main__":
    unittest.main()


class TestAdoptPersistence(unittest.TestCase):
    def test_create_pet_persists_species_lore(self):
        from console_pet import cli, state, actions
        orig = actions.pregen
        actions.pregen = lambda *a, **k: None      # 跳过LLM预生成，纯本地
        try:
            design = {"genome": {"base": "#FBE7A1", "accent": "#F7A94F"}, "name": "奶黄鸭",
                      "species": "奶黄布丁鸭", "base_animal": "鸭子", "style": "童话",
                      "lore": "来自很远很远的布丁星，请好好善待它。"}
            cli.create_pet("一只奶黄色的小鸭子", None, name="奶黄鸭", now=True, design=design)
            import threading
            for t in threading.enumerate():      # 等后台预生成线程结束再恢复补丁，
                if t is not threading.current_thread():
                    t.join(5)                    # 否则线程会跑到真实pregen→LLM调用+持锁阻塞其它测试
            st = state.load()
            self.assertEqual(st["species"], "奶黄布丁鸭")
            self.assertEqual(st["base_animal"], "鸭子")
            self.assertIn("布丁星", st["lore"])
            self.assertTrue(st["hatched"])
        finally:
            actions.pregen = orig


class TestFestivalOutfit(unittest.TestCase):
    def test_equip_on_festival(self):
        from console_pet import outfits
        st = {}
        msg = outfits.festival_outfit_tick(st, "christmas")
        self.assertEqual(st["outfit_festival"], "christmas")
        self.assertTrue(st["outfit"].startswith("xmas"))
        self.assertIn("圣诞", msg)

    def test_unequip_after_festival(self):
        from console_pet import outfits
        st = {}
        outfits.festival_outfit_tick(st, "christmas")
        msg = outfits.festival_outfit_tick(st, None)      # 节日过了
        self.assertIsNone(st["outfit"])
        self.assertIsNone(st["outfit_festival"])
        self.assertIn("收进衣柜", msg)

    def test_manual_change_not_touched(self):
        from console_pet import outfits
        st = {}
        outfits.festival_outfit_tick(st, "christmas")
        st["outfit"] = "crown"                            # 用户手动换了皇冠
        msg = outfits.festival_outfit_tick(st, None)
        self.assertEqual(st["outfit"], "crown")           # 不碰手动选择
        self.assertIsNone(st["outfit_festival"])
        self.assertIsNone(msg)
