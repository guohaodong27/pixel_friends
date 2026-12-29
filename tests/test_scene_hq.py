"""高质量场景渲染+质量门控单测（offscreen Qt）。
运行: PYTHONPATH=src python -m unittest discover -s tests"""
import os, tempfile, unittest
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
_app = QApplication.instance() or QApplication([])
from console_pet import scene_hq, config

G = {"base": "#ffd1dc", "accent": "#ff8fab", "ear": "round", "eyes": "dot",
     "tail": "fluff", "mouth": "w", "features": []}


class TestSceneHQ(unittest.TestCase):
    def test_size_both_qualities(self):
        for q in ("soft", "crisp"):
            pm = scene_hq.render_scene(G, "xmas", 1, 160, q)
            self.assertEqual(pm.width(), 160)
            self.assertEqual(pm.height(), 160)
            self.assertFalse(pm.isNull())

    def test_quality_gate_changes_output(self):
        soft = scene_hq.render_scene(G, "xmas", 1, 160, "soft").toImage()
        crisp = scene_hq.render_scene(G, "xmas", 1, 160, "crisp").toImage()
        self.assertNotEqual(soft, crisp)        # 门控确实改变画质

    def test_animation_frames_differ(self):
        a = scene_hq.render_scene(G, "xmas", 0, 160, "soft").toImage()
        b = scene_hq.render_scene(G, "xmas", 3, 160, "soft").toImage()
        self.assertNotEqual(a, b)               # 雪/灯/星随帧变化

    def test_has_transparency(self):
        img = scene_hq.render_scene(G, "xmas", 1, 160, "soft").toImage()
        # 四角应透明（柔光团羽化，无硬矩形边界）
        self.assertEqual(img.pixelColor(0, 0).alpha(), 0)
        self.assertEqual(img.pixelColor(159, 0).alpha(), 0)

    def test_config_default_soft(self):
        self.assertEqual(config.DEFAULT_CONFIG.get("scene_quality"), "soft")


if __name__ == "__main__":
    unittest.main()
