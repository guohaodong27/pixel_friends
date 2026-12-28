"""纯函数单元测试：genome / sprites / address / budget。运行: PYTHONPATH=src python -m unittest discover -s tests"""
import os, tempfile, unittest
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))

from console_pet import genome, sprites, address, budget


class TestGenome(unittest.TestCase):
    def test_seed_deterministic(self):
        self.assertEqual(genome.seed_from("奶油垂耳兔"), genome.seed_from("奶油垂耳兔"))
        self.assertNotEqual(genome.seed_from("a"), genome.seed_from("b"))

    def test_mutations_have_omen_result(self):
        for k, m in genome.MUTATIONS.items():
            self.assertTrue(m.get("omen"), k)
            self.assertTrue(m.get("result"), k)

    def test_apply_mutation_idempotent(self):
        st = {"genome": {"features": []}, "mutations": []}
        genome.apply_mutation(st, "wings_small")
        genome.apply_mutation(st, "wings_small")
        self.assertEqual(st["genome"]["features"].count("wings_small"), 1)

    def test_available_excludes_owned(self):
        st = {"genome": {"features": []}, "mutations": ["wings_small"], "mutation_destiny": list(genome.MUTATIONS)}
        avail = genome.available_mutations(st)
        self.assertNotIn("wings_small", avail)


class TestSprites(unittest.TestCase):
    def test_render_pet_dims(self):
        g = {"base": "#ffd1dc", "accent": "#ff8fab", "ear": "droop", "eyes": "dot",
             "tail": "fluff", "mouth": "w", "features": []}
        grid = sprites.render_pet(g, "baby", 0)
        self.assertEqual(len(grid), sprites.H)
        self.assertEqual(len(grid[0]), sprites.W)

    def test_chat_icon_tails(self):
        for tail in ("left", "right"):
            grid = sprites.render_chat_icon(tail)
            self.assertEqual(len(grid), 16)

    def test_map_scene(self):
        g = {"base": "#ffd1dc", "accent": "#ff8fab"}
        grid = sprites.render_map_scene(g, 0, "缓存森林", 0.5)
        self.assertEqual(len(grid), 32)

    def test_rgba_bytes_len(self):
        g = {"base": "#ffd1dc", "accent": "#ff8fab", "features": []}
        grid = sprites.render_pet(g, "baby", 0)
        self.assertEqual(len(sprites.rgba_bytes(grid)), sprites.W * sprites.H * 4)


class TestAddress(unittest.TestCase):
    KEY = "test-key-123"

    def test_roundtrip(self):
        for ip, p in [("192.168.1.42", 24), ("10.0.0.7", 16), ("100.125.28.173", 23)]:
            enc = address.encode(ip, p, self.KEY)
            self.assertEqual(address.decode(enc, p, self.KEY), ip)

    def test_full_roundtrip(self):
        ip, p = "192.168.1.42", 24
        full = address.encode_full(ip, p, self.KEY, "小窝")
        dip, dp, pet = address.decode_full(full, self.KEY)
        self.assertEqual((dip, dp, pet), (ip, p, "小窝"))

    def test_virtual_never_real(self):
        va = address.dream_address("绒绒", self.KEY)
        self.assertTrue(address.is_virtual_addr(va))


class TestBudget(unittest.TestCase):
    def test_record_and_usage(self):
        budget.record_usage(1000)
        u = budget.usage()
        self.assertGreaterEqual(u["tokens"], 1000)
        self.assertEqual(u["remaining"], max(0, u["limit"] - u["tokens"]))
        self.assertTrue(0 <= u["fraction"] <= 1)


if __name__ == "__main__":
    unittest.main()
