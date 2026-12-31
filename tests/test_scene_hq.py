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


class TestRealGenomePet(unittest.TestCase):
    def test_scene_uses_real_genome(self):
        from console_pet import scene_hq
        g = dict(G, base="#FFF4DC", accent="#FFB6C8")
        grid = scene_hq.render_xmas_pixels(g, 1)
        flat = {c for row in grid for c in row if c}
        self.assertIn("#FFF4DC", flat)          # 真实基因主色出现（非通用圆团）
        self.assertIn("#FFB6C8", flat)          # 基因点缀色

    def test_tree_structure_stable_across_frames(self):
        from console_pet import scene_hq
        g0 = scene_hq.render_xmas_pixels(G, 0)
        g1 = scene_hq.render_xmas_pixels(G, 1)
        # 树干区域(底部中央)结构应稳定（不随帧抖动）
        trunk0 = [g0[y][22:27] for y in range(52, 59)]
        trunk1 = [g1[y][22:27] for y in range(52, 59)]
        self.assertEqual(trunk0, trunk1)


class TestNewYearScene(unittest.TestCase):
    def test_size_both_qualities(self):
        for q in ("soft", "crisp"):
            pm = scene_hq.render_scene(G, "new_year", 1, 160, q)
            self.assertEqual((pm.width(), pm.height()), (160, 160))
            self.assertFalse(pm.isNull())

    def test_quality_gate_changes_output(self):
        soft = scene_hq.render_scene(G, "new_year", 1, 160, "soft").toImage()
        crisp = scene_hq.render_scene(G, "new_year", 1, 160, "crisp").toImage()
        self.assertNotEqual(soft, crisp)

    def test_animation_frames_differ(self):
        a = scene_hq.render_scene(G, "new_year", 0, 160, "soft").toImage()
        b = scene_hq.render_scene(G, "new_year", 3, 160, "soft").toImage()
        self.assertNotEqual(a, b)               # 烟花/星/彩纸随帧变化

    def test_has_transparency(self):
        img = scene_hq.render_scene(G, "new_year", 1, 160, "soft").toImage()
        self.assertEqual(img.pixelColor(0, 0).alpha(), 0)
        self.assertEqual(img.pixelColor(159, 0).alpha(), 0)

    def test_scene_differs_from_xmas(self):
        ny = scene_hq.render_scene(G, "new_year", 1, 160, "soft").toImage()
        xm = scene_hq.render_scene(G, "xmas", 1, 160, "soft").toImage()
        self.assertNotEqual(ny, xm)

    def test_scene_uses_real_genome(self):
        g = dict(G, base="#FFF4DC", accent="#FFB6C8")
        flat = {c for row in scene_hq.render_newyear_pixels(g, 1) for c in row if c}
        self.assertIn("#FFF4DC", flat)
        self.assertIn("#FFB6C8", flat)

    def test_skyline_structure_stable_across_frames(self):
        g0 = scene_hq.render_newyear_pixels(G, 0)
        g1 = scene_hq.render_newyear_pixels(G, 1)
        # 左下天际线区域：亮窗只变色不变位置，占据掩码应稳定
        occ0 = [[c is not None for c in g0[y][:31]] for y in range(50, 64)]
        occ1 = [[c is not None for c in g1[y][:31]] for y in range(50, 64)]
        self.assertEqual(occ0, occ1)

    def test_year_banner_present(self):
        grid = scene_hq.render_newyear_pixels(G, 0)
        lit = sum(1 for y in range(3, 8) for x in range(25, 40) if grid[y][x])
        self.assertGreater(lit, 20)             # 年份数字横幅确实画出来了

    def test_firework_lifecycle_phases(self):
        # 同一朵烟花在不同相位应有：升空尾迹 / 爆闪 / 绽放 / 消散（画面互不相同）
        from console_pet import scene_hq as s
        cv_grids = [s.render_newyear_pixels(G, f) for f in (0, 2, 4, 7)]
        regions = [[row[2:23] for row in g[7:28]] for g in cv_grids]   # 第一朵烟花所在区域
        self.assertEqual(len({repr(r) for r in regions}), 4)
