# -*- coding: utf-8 -*-
"""预置设计池单测：合法性/关键词匹配/可复现/离线孵化与领养/换一只变化。"""
import os, tempfile, unittest
from unittest import mock
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import presets, genome, chat, adoption


class TestPresets(unittest.TestCase):
    def test_all_genomes_valid(self):
        for p in presets.PRESETS:
            g = genome.validate_genome(p["genome"], p["name"])
            for k, v in p["genome"].items():
                self.assertEqual(g[k], v, (p["name"], k))
            self.assertTrue(2 <= len(p["name"]) <= 4)

    def test_keyword_match(self):
        self.assertEqual(presets.pick("薄荷绿的小恐龙，背上有小刺")["name"], "薄荷崽")
        self.assertEqual(presets.pick("粉色草莓兔")["name"], "莓莓")
        self.assertEqual(presets.pick("奶油色垂耳兔")["name"], "奶团子")

    def test_deterministic_and_variant(self):
        a = presets.pick("随便来一只", seed=42)
        b = presets.pick("随便来一只", seed=42)
        self.assertEqual(a, b)
        names = {presets.pick("随便来一只", seed=42, variant=i)["name"] for i in range(6)}
        self.assertGreater(len(names), 1)


class TestOfflineDesign(unittest.TestCase):
    def test_hatch_offline_uses_preset(self):
        with mock.patch.object(chat.llm, "ask_json", return_value=None):
            d = chat.design_pet("薄荷绿的小恐龙", None)
        self.assertEqual(d["name"], "薄荷崽")
        self.assertEqual(d["genome"]["base"], "#d8f3dc")

    def test_adoption_offline_species_consistent(self):
        with mock.patch.object(chat.llm, "ask_json", return_value=None):
            d = adoption.design_full("粉色草莓兔", None)
        self.assertEqual(d["name"], "莓莓")
        self.assertEqual(d["species"], "莓果兔")
        self.assertIn("行星", d["lore"])

    def test_regen_variant_changes_offline(self):
        with mock.patch.object(chat.llm, "ask_json", return_value=None):
            a = adoption.design_full("随便", None, variant=0)
            b = adoption.design_full("随便", None, variant=1)
        self.assertNotEqual(a["name"], b["name"])


if __name__ == "__main__":
    unittest.main()
