"""动作动画剪辑系统：动作 = 关键帧序列（一段动画），支持插值平滑播放。

内置动作、自创/训练计划配方统一为 clip；sample(clip, t) 按时间采样姿势（数值插值）。
"""
from __future__ import annotations
from .sprites import _base_pose, PROP_KEYS

NUM_KEYS = ("dx", "dy", "sx", "sy", "eye_shift", "tail_dx")
DISC_KEYS = ("eyes", "mouth", "hide_face") + tuple(PROP_KEYS)

# 内置动作剪辑（关键帧序列；speed=每秒关键帧数）
BUILTIN_CLIPS = {
    "idle":    {"kf": [{"dy": 0}, {"dy": 1}], "loop": True, "speed": 1.2},
    "blink":   {"kf": [{"eyes": "closed"}, {"eyes": None}], "loop": False, "speed": 4},
    "hop":     {"kf": [{"dy": 0, "sy": 1}, {"dy": -2, "sy": 1.08}, {"dy": -4, "sy": 1.12},
                       {"dy": -1, "sy": 1.0}, {"dy": 0, "sy": 0.88}, {"dy": 0, "sy": 1}],
                "loop": False, "speed": 6},
    "walk":    {"kf": [{"dx": -2, "dy": 0, "foot_alt": True}, {"dx": -1, "dy": 1},
                       {"dx": 1, "dy": 0, "foot_alt": True}, {"dx": 2, "dy": 1}], "loop": True, "speed": 4},
    "sleep":   {"kf": [{"dy": 2, "sy": 0.85, "eyes": "closed", "zzz": True},
                       {"dy": 2, "sy": 0.88, "eyes": "closed", "zzz": True}], "loop": True, "speed": 0.8},
    "wave":    {"kf": [{"arm": True, "eyes": "happy", "dy": 0}, {"arm": True, "eyes": "happy", "dy": -1}],
                "loop": True, "speed": 3},
    "wag":     {"kf": [{"tail_dx": -2, "eyes": "happy"}, {"tail_dx": 2, "eyes": "happy"}], "loop": True, "speed": 4},
    "turn":    {"kf": [{"hide_face": True, "puff": False}, {"hide_face": True, "puff": True}], "loop": True, "speed": 1.5},
    "eat":     {"kf": [{"mouth": "o", "crumbs": True}, {"mouth": "w", "crumbs": False}], "loop": True, "speed": 3},
    "look":    {"kf": [{"eye_shift": -2}, {"eye_shift": 2}], "loop": True, "speed": 1.5},
    "lie":     {"kf": [{"sy": 0.7, "dy": 3, "eyes": "sleepy"}, {"sy": 0.72, "dy": 3, "eyes": "sleepy"}],
                "loop": True, "speed": 0.8},
    "sparkle": {"kf": [{"dy": 0, "stars": True, "eyes": "happy"}, {"dy": -2, "stars": True, "eyes": "happy"}],
                "loop": True, "speed": 3},
    "stretch": {"kf": [{"sy": 0.92}, {"sy": 1.15}, {"sy": 1.0}], "loop": False, "speed": 3},
    "rest":    {"kf": [{"sy": 0.72, "dy": 3, "eyes": "closed", "blanket": True, "zzz": True}], "loop": True, "speed": 0.8},
    "tv":      {"kf": [{"eye_shift": 2, "eyes": "dot", "tv": True, "dy": 1}], "loop": True, "speed": 1},
    "game":    {"kf": [{"eyes": "dot", "mouth": "o", "game": True, "dy": 1},
                       {"eyes": "dot", "mouth": "o", "game": True, "dy": 0}], "loop": True, "speed": 2},
    "room":    {"kf": [{"sy": 0.78, "dy": 2, "eyes": "closed", "room": True, "zzz": True}], "loop": True, "speed": 0.8},
    "night_sleep": {"kf": [{"sy": 0.8, "eyes": "closed", "zzz": True}, {"sy": 0.85, "eyes": "closed", "zzz": True}], "loop": True, "speed": 0.6},
    "dumpling":{"kf": [{"eyes": "happy", "mouth": "w", "dumpling": True, "dy": 0},
                       {"eyes": "happy", "mouth": "w", "dumpling": True, "dy": -1}], "loop": True, "speed": 2},
    "xmas_tree":{"kf": [{"eye_shift": 2, "eyes": "dot", "tree": True}], "loop": True, "speed": 1},
    "lantern": {"kf": [{"eyes": "happy", "lantern": True, "dy": 0}, {"eyes": "happy", "lantern": True, "dy": -1}],
                "loop": True, "speed": 2},
    "mooncake":{"kf": [{"eyes": "happy", "mooncake": True}], "loop": True, "speed": 1},
    "bow":     {"kf": [{"dy": 2, "sy": 0.92, "eyes": "closed", "bow": True},
                       {"dy": 3, "sy": 0.9, "eyes": "closed", "bow": True}], "loop": True, "speed": 0.8},
    "gift":    {"kf": [{"eyes": "happy", "gift": True, "dy": 0}, {"eyes": "happy", "gift": True, "dy": -1}],
                "loop": True, "speed": 2},
    "balloon": {"kf": [{"eyes": "happy", "balloon": True, "dy": 0}, {"eyes": "happy", "balloon": True, "dy": -1}],
                "loop": True, "speed": 1.5},
    "book":    {"kf": [{"eyes": "dot", "eye_shift": 1, "book": True, "dy": 1},
                       {"eyes": "dot", "eye_shift": -1, "book": True, "dy": 1}], "loop": True, "speed": 1},
    "cake":    {"kf": [{"eyes": "happy", "mouth": "w", "cake": True, "dy": 0},
                       {"eyes": "happy", "mouth": "o", "cake": True, "dy": -1}], "loop": True, "speed": 2},
    "snowman": {"kf": [{"eyes": "happy", "snowman": True, "dy": 0}, {"eyes": "happy", "snowman": True, "dy": -1}],
                "loop": True, "speed": 1.5},
    "cookie":  {"kf": [{"mouth": "o", "cookie": True, "crumbs": True}, {"mouth": "w", "cookie": True, "crumbs": False}],
                "loop": True, "speed": 3},
    "firecracker": {"kf": [{"eyes": "happy", "firecracker": True, "dy": 0}, {"eyes": "happy", "firecracker": True, "dy": -1}], "loop": True, "speed": 3},
    "redpacket": {"kf": [{"eyes": "happy", "redpacket": True, "dy": 0}, {"eyes": "happy", "redpacket": True, "dy": -1}], "loop": True, "speed": 1.5},
    "couplet": {"kf": [{"eyes": "happy", "couplet": True}], "loop": True, "speed": 1},
    "zongzi": {"kf": [{"eyes": "happy", "mouth": "w", "zongzi": True, "dy": 0}, {"eyes": "happy", "mouth": "o", "zongzi": True, "dy": -1}], "loop": True, "speed": 2},
    "dragonboat": {"kf": [{"eyes": "happy", "dragonboat": True, "dx": -1}, {"eyes": "happy", "dragonboat": True, "dx": 1}], "loop": True, "speed": 2},
    "flag": {"kf": [{"eyes": "happy", "flag": True, "arm": True, "dy": 0}, {"eyes": "happy", "flag": True, "arm": True, "dy": -1}], "loop": True, "speed": 2},
    "fireworks": {"kf": [{"eyes": "sparkle", "fireworks": True, "dy": 0}, {"eyes": "sparkle", "fireworks": True, "dy": -1}], "loop": True, "speed": 2},
    "pumpkin": {"kf": [{"eyes": "happy", "pumpkin": True, "dy": 0}, {"eyes": "happy", "pumpkin": True, "dy": -1}], "loop": True, "speed": 1.5},
    "hearts": {"kf": [{"eyes": "happy", "hearts": True, "dy": 0}, {"eyes": "happy", "hearts": True, "dy": -1}], "loop": True, "speed": 1.5},
    "music": {"kf": [{"eyes": "happy", "music": True, "dy": 0}, {"eyes": "happy", "music": True, "dy": 1}], "loop": True, "speed": 2},
    "think": {"kf": [{"eyes": "dot", "eye_shift": 2, "think": True}, {"eyes": "dot", "eye_shift": 2, "think": True, "dy": 1}], "loop": True, "speed": 1},
    "hug": {"kf": [{"eyes": "happy", "hug": True, "dy": 0}, {"eyes": "happy", "hug": True, "dy": -1}], "loop": True, "speed": 1.5},
    "explore": {"kf": [{"eyes": "happy", "eye_shift": 1, "explore": True, "dy": 0}, {"eyes": "happy", "eye_shift": 1, "explore": True, "dy": -1}], "loop": True, "speed": 2},
    "outing_map": {"kf": [{"dy": 0}, {"dy": 0}], "loop": True, "speed": 1},
    # —— 预置常用动作（说到即可表演，无需准备）——
    "spin":    {"kf": [{"dy": 0}, {"dy": -1}, {"dy": 0}, {"dy": -1}], "loop": True, "speed": 6, "spin": True},
    "dance":   {"kf": [{"dx": -2, "dy": 0, "sy": 0.95, "eyes": "happy", "stars": True},
                       {"dx": 0, "dy": -2, "sy": 1.05, "eyes": "happy"},
                       {"dx": 2, "dy": 0, "sy": 0.95, "eyes": "happy", "stars": True},
                       {"dx": 0, "dy": -2, "sy": 1.05, "eyes": "happy"}], "loop": True, "speed": 5},
    "nod":     {"kf": [{"dy": 0, "eyes": "happy"}, {"dy": 2, "sy": 0.95, "eyes": "happy"}], "loop": True, "speed": 3},
    "shake":   {"kf": [{"dx": -2, "eyes": "dot"}, {"dx": 2, "eyes": "dot"}], "loop": True, "speed": 5},
    "roll":    {"kf": [{"dy": 2, "sy": 0.7, "dx": -3, "eyes": "happy"},
                       {"dy": 2, "sy": 0.7, "dx": 3, "eyes": "happy"}], "loop": True, "speed": 4},
    "peek":    {"kf": [{"eye_shift": -3, "dy": 0}, {"eye_shift": 3, "dy": -1}], "loop": True, "speed": 2},
    "jump":    {"kf": [{"dy": 0, "sy": 0.9}, {"dy": -5, "sy": 1.15, "eyes": "sparkle"},
                       {"dy": 0, "sy": 0.85, "stars": True}], "loop": False, "speed": 5},
    "bounce":  {"kf": [{"dy": 0, "sy": 0.92}, {"dy": -3, "sy": 1.08}], "loop": True, "speed": 4},
    "wiggle":  {"kf": [{"dx": -1, "tail_dx": -2, "eyes": "happy"}, {"dx": 1, "tail_dx": 2, "eyes": "happy"}],
                "loop": True, "speed": 6},
    "yawn":    {"kf": [{"mouth": "o", "eyes": "sleepy", "sy": 1.05}, {"mouth": "w", "eyes": "closed", "sy": 0.95}],
                "loop": False, "speed": 1.5},
    "hide":    {"kf": [{"dy": 4, "sy": 0.6, "eyes": "closed"}, {"dy": 4, "sy": 0.62, "eyes": "closed"}],
                "loop": True, "speed": 1},
    "clap":    {"kf": [{"arm": True, "eyes": "happy", "dx": -1}, {"arm": True, "eyes": "happy", "dx": 1}],
                "loop": True, "speed": 6},
    "float":   {"kf": [{"dy": -2, "sy": 1.0, "stars": True}, {"dy": -4, "sy": 1.02, "stars": True}],
                "loop": True, "speed": 1.5},
}

# 关键词 → 预置动作（说到/提到即表演，无需进房间准备）
ACTION_WORDS = {
    "spin": ["旋转", "转圈", "转个圈", "转一圈", "转身", "spin", "转起来"],
    "dance": ["跳舞", " dance", "舞蹈", "跳个舞", "蹦迪"],
    "nod": ["点头", "点点头", "nod"],
    "shake": ["摇头", "摇摇头", "shake"],
    "roll": ["打滚", "滚一滚", "翻滚", "roll"],
    "peek": ["张望", "看看", "探头", "peek"],
    "jump": ["跳一下", "跳起来", "跳跃", "jump", "蹦一下"],
    "bounce": ["蹦跶", "蹦蹦", "bounce"],
    "wiggle": ["扭扭", "扭一扭", "wiggle", "摇尾巴"],
    "yawn": ["打哈欠", "哈欠", "yawn"],
    "hide": ["躲起来", "藏起来", "hide"],
    "clap": ["鼓掌", "拍手", "clap"],
    "float": ["飘起来", "漂浮", "float"],
    "wave": ["挥手", "打招呼", "wave"],
    "hop": ["蹦跳", "hop"],
    "sparkle": ["闪一闪", "发光", "sparkle", "星星"],
    "xmas_tree": ["圣诞树", "装饰圣诞树", "装饰树", "挂装饰"],
    "gift": ["拆礼物", "礼物", "开礼物", "gift"],
    "balloon": ["气球", "拿气球", "balloon"],
    "book": ["看书", "读书", "book", "阅读"],
    "cake": ["蛋糕", "吃蛋糕", "生日蛋糕", "cake"],
    "snowman": ["雪人", "堆雪人", "snowman"],
    "cookie": ["饼干", "吃饼干", "cookie"],
    "firecracker": ["鞭炮", "放鞭炮", "爆竹", "firecracker"],
    "redpacket": ["红包", "压岁钱", "redpacket"],
    "couplet": ["春联", "对联", "贴春联", "couplet"],
    "zongzi": ["粽子", "吃粽子", "zongzi"],
    "dragonboat": ["龙舟", "赛龙舟", "划龙舟", "dragonboat"],
    "flag": ["红旗", "国旗", "举旗", "flag"],
    "fireworks": ["烟花", "放烟花", "礼花", "fireworks"],
    "pumpkin": ["南瓜", "南瓜灯", "pumpkin"],
    "hearts": ["爱心", "比心", "心心", "hearts"],
    "music": ["音乐", "听歌", "唱歌", "music"],
    "think": ["思考", "想一想", "想问题", "think"],
    "hug": ["抱抱", "抱一下", "拥抱", "hug"],
    "explore": ["探险", "探索", "去冒险", "explore"],
}

def match_action(text: str):
    """最长关键词优先：「给我看看圣诞树」应匹配圣诞树(3字)而不是看看(2字)。"""
    best, best_len = None, 0
    for act, words in ACTION_WORDS.items():
        for w in words:
            if w in text and len(w) > best_len:
                best, best_len = act, len(w)
    return best

def recipe_to_clip(recipe: dict) -> dict:
    dy = recipe.get("dy") or [0]; dx = recipe.get("dx") or [0]; sy = recipe.get("sy") or [1.0]
    n = max(len(dy), len(dx), len(sy))
    kf = []
    for i in range(n):
        k = {"dy": dy[i % len(dy)], "dx": dx[i % len(dx)], "sy": sy[i % len(sy)]}
        for key in ("eyes", "mouth", "eye_shift", "tail_dx"):
            if recipe.get(key) is not None:
                k[key] = recipe[key]
        for prop in recipe.get("props", []):
            k[prop] = True
        kf.append(k)
    return {"kf": kf, "loop": True, "speed": 5}

def get_clip(action) -> dict:
    if isinstance(action, dict):
        return recipe_to_clip(action)
    return BUILTIN_CLIPS.get(action, BUILTIN_CLIPS["idle"])

def _lerp(a, b, t):
    return a + (b - a) * t

def sample(action, t: float) -> dict:
    """按时间 t（关键帧单位）采样姿势，数值字段插值。"""
    clip = get_clip(action)
    kf = clip["kf"]; n = len(kf)
    if clip.get("loop", True):
        t = t % n
    else:
        t = min(t, n - 1.0001)
    i = int(t); frac = t - i
    a = kf[i]; b = kf[(i + 1) % n] if clip.get("loop", True) else kf[min(i + 1, n - 1)]
    pose = _base_pose()
    for key in NUM_KEYS:
        va = a.get(key, pose.get(key, 0)); vb = b.get(key, va)
        try:
            pose[key] = _lerp(float(va), float(vb), frac)
        except (TypeError, ValueError):
            pose[key] = va
    for key in DISC_KEYS:
        if key in a:
            pose[key] = a[key]
    # 离散特效按最近关键帧
    for key in PROP_KEYS:
        if key in a:
            pose[key] = a[key]
    if "foot_alt" in a:
        pose["foot_alt"] = a["foot_alt"]
    return pose
