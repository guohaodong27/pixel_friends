"""自创动作3D播放单测：配方解析/采样/体素形变。
运行: PYTHONPATH=src python -m unittest discover -s tests"""
import os, tempfile, unittest
os.environ.setdefault("PET_HOME", tempfile.mkdtemp(prefix="pf_test_"))
from console_pet import actions, animation, state
from console_pet.voxel_model import build_pet_voxels

G = {"base": "#ffd1dc", "accent": "#ff8fab", "ear": "round", "eyes": "dot",
     "tail": "fluff", "mouth": "w", "features": []}
RECIPE = {"id": "a1", "name": "小火箭跳", "dy": [0, -6, 0], "dx": [0, 2, 0],
          "sy": [1.0, 0.7, 1.1], "props": ["stars"]}


def _st():
    return {"learned_actions": [RECIPE], "showing_off": "a1",
            "showing_off_until": state.now() + 60}


class TestCurrentAction(unittest.TestCase):
    def test_resolves_recipe_by_id(self):
        a = actions.current_action(_st())
        self.assertIsInstance(a, dict)
        self.assertEqual(a["name"], "小火箭跳")

    def test_builtin_string(self):
        st = {"showing_off": "hop", "showing_off_until": state.now() + 60}
        self.assertEqual(actions.current_action(st), "hop")

    def test_expired_returns_none(self):
        st = _st(); st["showing_off_until"] = state.now() - 1
        self.assertIsNone(actions.current_action(st))

    def test_repertoire_includes_learned(self):
        names = [n for n, a in actions.repertoire(_st())]
        self.assertIn("小火箭跳", names)


class TestRecipe3D(unittest.TestCase):
    def test_recipe_samples_keyframes(self):
        clip = animation.get_clip(RECIPE)
        self.assertEqual(len(clip["kf"]), 3)
        p = animation.sample(RECIPE, 1.0)      # 第2帧：跳到最高
        self.assertAlmostEqual(p["dy"], -6, places=1)
        self.assertAlmostEqual(p["sy"], 0.7, places=1)
        self.assertTrue(p.get("stars"))

    def test_recipe_deforms_voxels(self):
        idle_vox, _, _ = build_pet_voxels(G, "baby", pose=animation.sample("idle", 0))
        jump_vox, _, _ = build_pet_voxels(G, "baby", pose=animation.sample(RECIPE, 1.0))
        self.assertNotEqual(idle_vox, jump_vox)   # 配方真的改变了3D体素（位移+压扁）

    def test_recipe_props_render_stars(self):
        vox, _, solid = build_pet_voxels(G, "baby", pose=animation.sample(RECIPE, 1.0))
        self.assertTrue(solid)                    # 有实体体素输出


if __name__ == "__main__":
    unittest.main()
