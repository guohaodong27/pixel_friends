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
        chat.design_pet = lambda d, p, variant=0: {"genome": {"base": "#fff"}, "name": "小测试"}
        llm.ask_json = lambda *a, **k: None
        try:
            r = adoption.design_full("一只兔子", None)
            self.assertEqual(r["name"], "小测试")
            # 无LLM→预置设计池提供物种/设定（不再是名字兜底）
            from console_pet import presets
            self.assertIn(r["species"], [x["species"] for x in presets.PRESETS])
            self.assertIn(r["style"], ("童话", "科幻", "现实"))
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


class TestFestivalTrigger(unittest.TestCase):
    def test_not_at_night(self):
        from console_pet import life
        st = {}
        self.assertFalse(life.festival_action_due(st, "christmas", "2026-12-24", "night"))
        self.assertTrue(life.festival_action_due(st, "christmas", "2026-12-24", "day"))
        self.assertTrue(life.festival_action_due(st, "christmas", "2026-12-24", "burst"))

    def test_random_cooldown(self):
        from console_pet import life, state
        st = {"festival_next_show": state.now() + 3600}   # 冷却中→不展示
        self.assertFalse(life.festival_action_due(st, "christmas", "2026-12-24", "day"))
        st["festival_next_show"] = state.now() - 1        # 冷却到→可以展示
        self.assertTrue(life.festival_action_due(st, "christmas", "2026-12-24", "day"))

    def test_not_while_showing(self):
        from console_pet import life
        st = {"festival_action": "xmas_tree"}             # 正在展示→不重复触发
        self.assertFalse(life.festival_action_due(st, "christmas", "2026-12-24", "day"))

    def test_no_festival(self):
        from console_pet import life
        self.assertFalse(life.festival_action_due({}, None, "2026-12-29", "day"))


class TestFestivalWindow(unittest.TestCase):
    """前夜+当天窗口：前一天预热、当天庆祝，节日过后效果/装扮取消。"""
    def test_new_year_eve_and_day(self):
        from datetime import date
        from console_pet import outfits
        self.assertEqual(outfits.festival_today(date(2026, 12, 31)), "new_year")  # 前夜(跨年)
        self.assertEqual(outfits.festival_today(date(2027, 1, 1)), "new_year")    # 当天
        self.assertIsNone(outfits.festival_today(date(2027, 1, 2)))               # 节后取消
        self.assertTrue(outfits.is_festival_eve("new_year", date(2026, 12, 31)))
        self.assertFalse(outfits.is_festival_eve("new_year", date(2027, 1, 1)))

    def test_christmas_window(self):
        from datetime import date
        from console_pet import outfits
        self.assertIsNone(outfits.festival_today(date(2026, 12, 23)))             # 前两天不展示
        self.assertEqual(outfits.festival_today(date(2026, 12, 24)), "christmas") # 前夜
        self.assertEqual(outfits.festival_today(date(2026, 12, 25)), "christmas") # 当天
        self.assertIsNone(outfits.festival_today(date(2026, 12, 26)))             # 节后取消

    def test_halloween_window(self):
        from datetime import date
        from console_pet import outfits
        self.assertEqual(outfits.festival_today(date(2027, 10, 30)), "halloween") # 前夜
        self.assertEqual(outfits.festival_today(date(2027, 10, 31)), "halloween")
        self.assertIsNone(outfits.festival_today(date(2027, 11, 1)))

    def test_multi_day_festival_window(self):
        from datetime import date
        from console_pet import outfits
        self.assertEqual(outfits.festival_today(date(2027, 9, 30)), "national_day")  # 长假前一天
        self.assertEqual(outfits.festival_today(date(2027, 10, 1)), "national_day")
        self.assertEqual(outfits.festival_today(date(2027, 10, 3)), "national_day")
        self.assertIsNone(outfits.festival_today(date(2027, 10, 4)))

    def test_day_priority_over_other_eve(self):
        from datetime import date
        from console_pet import outfits
        # 2/14 既是情人节当天，又是元宵节(2/15候选)前夜 → 当天优先
        self.assertEqual(outfits.festival_today(date(2027, 2, 14)), "valentine")

    def test_eve_outfit_message(self):
        from console_pet import outfits
        st = {}
        msg = outfits.festival_outfit_tick(st, "new_year", eve=True)
        self.assertIn("明天就是元旦", msg)
        st2 = {}
        msg2 = outfits.festival_outfit_tick(st2, "new_year", eve=False)
        self.assertIn("今天是元旦", msg2)

    def test_outfit_removed_after_window(self):
        from console_pet import outfits
        st = {}
        outfits.festival_outfit_tick(st, "new_year", eve=True)    # 前夜穿上
        self.assertTrue(st["outfit"])
        outfits.festival_outfit_tick(st, "new_year", eve=False)   # 当天继续穿
        self.assertTrue(st["outfit"])
        msg = outfits.festival_outfit_tick(st, None)              # 节后收进衣柜
        self.assertIsNone(st["outfit"])
        self.assertIn("收进衣柜", msg)


class TestSceneOnDemand(unittest.TestCase):
    def test_chat_scene_plays_60s(self):
        from console_pet import chat, llm, state
        st = {"created_at": state.now(), "last_chat_at": state.now(),
              "genome": {"base": "#ffd1dc", "accent": "#ff8fab", "features": []},
              "name": "测试", "desc": "测试", "stage": "baby", "level": 1,
              "mutations": [], "friends": [], "energy": 30}
        orig_j, orig_a = llm.ask_json, llm.ask
        llm.ask_json = lambda *a, **k: {"messages": ["好呀看我的！"], "quick_replies": []}
        llm.ask = lambda *a, **k: None      # memories.learn 等也走LLM，一并屏蔽
        try:
            chat.reply(st, "给我看看圣诞树")
            self.assertEqual(st["showing_off"], "xmas_tree")
            self.assertGreater(st["showing_off_until"] - state.now(), 50)   # 60秒看够
        finally:
            llm.ask_json, llm.ask = orig_j, orig_a


class TestActionMatch(unittest.TestCase):
    def test_specific_beats_generic(self):
        from console_pet import animation
        self.assertEqual(animation.match_action("给我看看圣诞树"), "xmas_tree")
        self.assertEqual(animation.match_action("看看"), "peek")
        self.assertEqual(animation.match_action("装饰圣诞树"), "xmas_tree")
