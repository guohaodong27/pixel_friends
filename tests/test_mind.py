"""心智三件套单测：模糊化复述 / 情绪轨迹 / 快捷回复偏好。
运行: PYTHONPATH=src python -m unittest discover -s tests"""
import os, tempfile, unittest
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import memory, emotion, chat, state


def _st():
    st = {"created_at": state.now(), "last_chat_at": state.now()}
    emotion.init(st)
    return st


class TestFuzzyRecall(unittest.TestCase):
    def test_fuzzify_masks_details(self):
        m = {"id": "ab12", "text": "2024年3月5日一起看了烟花，吃了3个冰淇淋（草莓味）"}
        f1 = memory._fuzzify(m)
        self.assertNotIn("2024", f1)
        self.assertNotIn("3个", f1)
        self.assertNotIn("草莓", f1)          # 括号细节丢掉
        self.assertEqual(f1, memory._fuzzify(m))   # 稳定：同一段记忆模糊得一样

    def test_describe_tiers(self):
        m = {"id": "x1", "text": "一起看了烟花", "kind": "play", "strength": 0.9}
        self.assertEqual(memory.describe(m), "一起看了烟花")
        m["strength"] = 0.5
        self.assertIn("好像", memory.describe(m))
        m["strength"] = 0.1
        d = memory.describe(m)
        self.assertNotIn("烟花", d)           # 遗忘层不泄露内容，只给线索
        self.assertIn("一起玩", d)

    def test_resolidify_on_mention(self):
        st = _st()
        m = memory.record(st, "去年在海边捡了7枚贝壳", "play", 0.6)
        m["strength"] = 0.05                  # 快忘了
        hits = memory.recall(st, "海边捡贝壳的事还记得吗")
        self.assertTrue(any(h["id"] == m["id"] for h in hits))
        self.assertGreaterEqual(m["strength"], 0.35)   # 被提起→重新固化
        self.assertIn("7枚贝壳", memory.describe(m))   # 本次细节恢复清晰


class TestEmotionHistory(unittest.TestCase):
    def test_cheer_logs_cause(self):
        st = _st()
        emotion.cheer(st, 0.2, 0, cause="被摸摸")
        self.assertEqual(st["emotion_log"][-1]["cause"], "被摸摸")
        self.assertIn("被摸摸", emotion.history_text(st))

    def test_same_cause_dedup_within_hour(self):
        st = _st()
        emotion.cheer(st, 0.1, 0, cause="被摸摸")
        emotion.cheer(st, 0.1, 0, cause="被摸摸")
        self.assertEqual(len(st["emotion_log"]), 1)

    def test_decay_logs_drift(self):
        st = _st()
        st["last_chat_at"] = 0                # 久被冷落
        st["emotions"]["valence"] = 0.8
        emotion.decay(st, 2)
        self.assertTrue(any("低落" in e["cause"] for e in st["emotion_log"]))

    def test_history_empty(self):
        self.assertEqual(emotion.history_text(_st()), "")


class TestReplyPrefs(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(chat.classify_reply("抱抱"), "关爱")
        self.assertEqual(chat.classify_reply("好棒！"), "夸奖")
        self.assertEqual(chat.classify_reply("这次不行哦"), "拒绝")
        self.assertEqual(chat.classify_reply("省着点玩"), "拒绝")   # 拒绝优先于玩耍
        self.assertEqual(chat.classify_reply("带我去探险"), "玩耍")

    def test_note_and_prefs_text(self):
        st = _st()
        for _ in range(4):
            chat.note_reply_choice(st, "抱抱")
        chat.note_reply_choice(st, "好棒！")
        self.assertEqual(st["reply_prefs"]["counts"]["关爱"], 4)
        txt = chat.prefs_text(st)
        self.assertIn("关爱", txt)
        self.assertIn("撒娇", txt)            # 迎合策略

    def test_prefs_need_min_samples(self):
        st = _st()
        chat.note_reply_choice(st, "抱抱")
        self.assertEqual(chat.prefs_text(st), "")

    def test_persona_includes_history_and_prefs(self):
        st = _st()
        st.update({"genome": {"base": "#fff", "accent": "#f00", "features": []},
                   "name": "测试", "desc": "测试宠", "stage": "baby", "level": 1,
                   "mutations": [], "friends": []})
        emotion.cheer(st, 0.2, 0, cause="被摸摸")
        for _ in range(3):
            chat.note_reply_choice(st, "抱抱")
        p = chat.persona(st)
        self.assertIn("心情轨迹", p)
        self.assertIn("被摸摸", p)
        self.assertIn("最常点的快捷回复", p)


if __name__ == "__main__":
    unittest.main()
