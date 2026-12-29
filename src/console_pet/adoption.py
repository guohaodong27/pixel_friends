"""领养中心：像素店面场景 + 店员 + 物种设定 + 每日更换限额。"""
from __future__ import annotations
import json, random, time
from . import config
from .sprites import Canvas, shade, mix, _star

SCENE_W, SCENE_H = 96, 60

def _tiny_animal(cv, cx, cy, color, r=3):
    cv.ellipse(cx, cy, r + 0.8, r + 0.8, shade(color, 0.6))
    cv.ellipse(cx, cy, r, r, color)
    cv.px(cx - 2, cy - r + 0.5, color); cv.px(cx + 2, cy - r + 0.5, color)   # 耳
    cv.px(cx - 1, cy - 1, "#3a2e39"); cv.px(cx + 1, cy - 1, "#3a2e39")
    cv.px(cx, cy + 1, "#ff9eb5")

def _paw(cv, cx, cy, c):
    cv.ellipse(cx, cy + 1, 2.2, 1.8, c)
    for dx in (-2, 0, 2):
        cv.px(cx + dx, cy - 1.5, c)

def _heart(cv, cx, cy, c):
    cv.px(cx - 1, cy, c); cv.px(cx + 1, cy, c)
    cv.rect(cx - 1, cy + 1, cx + 1, cy + 1, c); cv.px(cx, cy + 2, c)

def render_scene():
    """像素领养小屋：招牌爪印/遮阳棚/橱窗小动物/门内柜台后的店员。返回 (grid, clerk_rect)。"""
    import random as _r
    cv = Canvas(SCENE_W, SCENE_H)
    # 天空 + 云 + 太阳
    cv.rect(0, 0, SCENE_W, 40, "#cfe8ff")
    cv.rect(0, 0, SCENE_W, 12, "#bfe0ff")
    for cx, cy in ((12, 6), (74, 4), (40, 9)):
        cv.ellipse(cx, cy, 6, 2.2, "#ffffff"); cv.ellipse(cx + 3, cy - 1, 4, 1.8, "#ffffff")
    cv.ellipse(88, 6, 3.5, 3.5, "#ffd166"); cv.px(88, 6, "#fff3c4")
    # 地面 + 小径
    cv.rect(0, 40, SCENE_W, SCENE_H, "#e8dcc0")
    cv.rect(0, 40, SCENE_W, 41, "#d9c9a8")
    for i, yy in enumerate(range(53, 60, 2)):
        cv.ellipse(67 + (i % 2) * 2 - 1, yy, 4 - i * 0.5, 1.2, "#d9c9a8")
    # 屋顶（三角瓦顶）
    for y in range(4, 15):
        hw = 6 + (y - 4) * 4.2
        cv.rect(48 - hw, y, 48 + hw, y, "#e07a5f" if y % 2 else "#d96c4f")
    cv.rect(2, 14, 94, 15, "#b85c43")
    # 墙体
    cv.rect(6, 15, 90, 52, "#fff1dc")
    cv.rect(6, 15, 7, 52, "#f0dcc0"); cv.rect(89, 15, 90, 52, "#f0dcc0")
    cv.rect(6, 51, 90, 52, "#e6d2b4")
    # 招牌（木框 + 爪印 + 爱心）
    cv.rect(30, 16, 66, 24, "#8b5a2b")
    cv.rect(32, 18, 64, 22, "#fff3c4")
    _paw(cv, 48, 20, "#ff8fab")
    _heart(cv, 36, 19, "#ffb3c6"); _heart(cv, 60, 19, "#ffb3c6")
    # 左橱窗 + 遮阳棚 + 货架小动物
    for x in range(10, 43):
        c = "#e63946" if (x // 4) % 2 == 0 else "#ffffff"
        cv.rect(x, 25, x, 27, c)
        cv.px(x, 28, c if (x // 4) % 2 == 0 else "#ffffff")
    cv.rect(12, 29, 40, 47, "#8b5a2b")
    cv.rect(14, 31, 38, 45, "#cfe8ff")
    cv.rect(14, 38, 38, 39, "#a0673a")                     # 货架
    cols = ["#ffd1dc", "#c8f0d4", "#ffe5a0", "#e6d4ff"]
    _tiny_animal(cv, 21, 35, _r.choice(cols), 2.6)
    _tiny_animal(cv, 32, 35, _r.choice(cols), 2.6)
    _tiny_animal(cv, 26, 43, _r.choice(cols), 2.6)
    cv.px(16, 32, "#ffffff"); cv.px(17, 33, "#ffffff")     # 玻璃反光
    # 门（开着的）+ 门内柜台 + 店员在店里
    cv.rect(54, 26, 80, 52, "#8b5a2b")
    cv.rect(56, 28, 78, 52, "#5a4632")                    # 店内暖暗
    cv.rect(56, 28, 78, 29, "#6b543c")
    cx, cy = 67, 33
    cv.ellipse(cx, cy, 4.2, 4.2, "#ffe0bd")               # 头
    cv.ellipse(cx, cy - 3.4, 4.4, 2.4, "#8b5a2b")          # 帽
    cv.px(cx - 1.6, cy, "#3a2e39"); cv.px(cx + 1.6, cy, "#3a2e39")
    cv.px(cx, cy + 1.6, "#e0836f")
    cv.rect(cx - 4, cy + 4, cx + 4, cy + 11, "#6b8e5a")    # 围裙
    cv.rect(cx - 4, cy + 4, cx + 4, cy + 5, "#ffffff")
    cv.px(cx, cy + 8, "#ffd166")                          # 围裙扣
    cv.rect(cx - 5.5, cy + 5, cx - 4.5, cy + 9, "#ffe0bd") # 手臂
    cv.rect(cx + 4.5, cy + 5, cx + 5.5, cy + 9, "#ffe0bd")
    cv.rect(54, 44, 80, 47, "#c89b6a")                    # 柜台（店员身后=店里）
    cv.rect(54, 44, 80, 44, "#e0b884")
    cv.rect(55, 48, 79, 52, "#a0673a")
    _heart(cv, 67, 49, "#ff8fab")                         # 柜台爱心
    # 门垫 + 盆栽 + 壁灯
    cv.rect(58, 53, 76, 55, "#e07a5f"); cv.rect(60, 54, 74, 54, "#fff3c4")
    for px_ in (48, 86):
        cv.rect(px_ - 2, 47, px_ + 2, 51, "#c86b4a")
        cv.ellipse(px_, 45, 3, 2.6, "#6b8e5a"); cv.px(px_ - 1, 44, "#8fbc7a")
        cv.px(px_ + 1, 43, "#ff8fab")
    cv.rect(83, 28, 84, 30, "#8b5a2b"); cv.ellipse(83.5, 32, 1.6, 1.6, "#ffd166")
    cv.px(83, 32, "#fff3c4")
    return cv.g, (56, 26, 24, 26)

# ---------- 每日更换限额 ----------
def _limit_file():
    return config.DATA_DIR / "adoption_limit.json"

def limit_state() -> dict:
    today = time.strftime("%Y-%m-%d")
    d = None
    if _limit_file().exists():
        try:
            d = json.loads(_limit_file().read_text(encoding="utf-8"))
        except Exception:
            d = None
    if not d or d.get("date") != today:
        mx = random.randint(3, 5)
        d = {"date": today, "max": mx, "remaining": mx}
        _save_limit(d)
    return d

def _save_limit(d):
    config.ensure_dirs()
    _limit_file().write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

def use_regen() -> bool:
    d = limit_state()
    if d["remaining"] > 0:
        d["remaining"] -= 1
        _save_limit(d)
        return True
    return False

# ---------- 物种设定（现实基础 + 童话/科幻） ----------
def design_full(desc: str, photo: str | None, variant: int = 0) -> dict:
    from . import llm
    from .chat import design_pet
    base = design_pet(desc, photo, variant=variant)   # genome + name
    prompt = (
        f"为像素宠物设计物种设定。用户描述：{desc or '自由发挥'}。宠物名：{base['name']}。\n"
        "以现实物种为基础，加童话或科幻风格命名物种（如'星尘兔''奶油云猫''数据水母'）。"
        "若用户明确想要现实物种，也可用现实名，但都要赋予遥远行星的背景。\n"
        "严格只输出 JSON：{\"species\":\"物种名\",\"base_animal\":\"现实基础物种\",\"style\":\"童话|科幻|现实\","
        "\"lore\":\"一句背景设定，温柔口吻，提到它来自很远的行星，那里总有爱它的主人，请好好善待它\"}"
    )
    obj = llm.ask_json(prompt) or {}
    if not obj:
        from . import presets
        pre = presets.pick(desc or "", seed=base["genome"].get("seed", 0), variant=variant)
        obj = {k: pre[k] for k in ("species", "base_animal", "style", "lore")}
    return {
        "genome": base["genome"], "name": base["name"],
        "species": obj.get("species", base["name"]),
        "base_animal": obj.get("base_animal", "小宠物"),
        "style": obj.get("style", "童话"),
        "lore": obj.get("lore", "这可是来自很远的一颗行星上的物种，他们在那边总有一个爱它的主人，你要好好善待它哦。"),
    }
