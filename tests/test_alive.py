""""像活的"核心单测：情绪/需求/性格 + 分级记忆。运行: PYTHONPATH=src python -m unittest discover -s tests"""
import os, tempfile, unittest
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import emotion, memory


def _st():
    st = {"created_at": 0, "last_chat_at": 0}
    emotion.init(st)
    return st


class TestEmotion(unittest.TestCase):
    def test_init_defaults(self):
        st = _st()
        self.assertIn("emotions", st); self.assertIn("needs", st); self.assertIn("personality", st)
        for n in emotion.NEEDS: self.assertIn(n, st["needs"])

    def test_cheer_raises_valence_and_company(self):
        st = _st(); v0 = st["emotions"]["valence"]; c0 = st["needs"]["陪伴"]
        emotion.cheer(st, 0.3, 1)
        self.assertGreater(st["emotions"]["valence"], v0)
        self.assertGreaterEqual(st["needs"]["陪伴"], c0)

    def test_decay_lowers_needs(self):
        st = _st(); emotion.decay(st, 24)
        self.assertLess(st["needs"]["陪伴"], 70)

    def test_mood_label_str(self):
        self.assertIsInstance(emotion.mood_label(_st()), str)


class TestMemory(unittest.TestCase):
    def test_record_and_recall(self):
        st = _st()
        memory.record(st, "用户喜欢薄荷绿的恐龙", "preference", 0.8)
        hits = memory.recall(st, "薄荷绿 恐龙")
        self.assertTrue(any("薄荷绿" in m["text"] for m in hits))

    def test_reinforce_strengthens(self):
        st = _st()
        m = memory.record(st, "一起看烟花", "milestone", 0.6)
        s0 = m["strength"]
        memory.reinforce(st, m["id"])
        self.assertGreaterEqual(memory._mems(st)[0]["strength"], s0)

    def test_tier_ordering(self):
        self.assertEqual(memory.tier(0.9), memory.tier(0.95))  # same top tier
        self.assertNotEqual(memory.tier(0.1), memory.tier(0.9))


if __name__ == "__main__":
    unittest.main()
