"""Pet genome: appearance genes + mutation definitions.

The sprite is fully determined by the genome, so evolution/mutations
keep visual continuity (same colors/face, new parts).
"""
from __future__ import annotations
import hashlib, random

EAR_TYPES = ["round", "point", "bunny", "droop", "none"]
EYE_TYPES = ["dot", "sparkle", "happy", "sleepy"]
MOUTH_TYPES = ["w", "smile", "o"]
TAIL_TYPES = ["stub", "curl", "fluff", "none"]
PATTERNS = ["none", "stripes", "spots", "star"]
PALETTES = [
    # (base, accent) cute pastel pairs
    ("#ffd1dc", "#ff8fab"), ("#ffe5a0", "#ffb347"), ("#c8f0d4", "#6fd08c"),
    ("#cfe4ff", "#7fb5ff"), ("#e6d4ff", "#b28fff"), ("#fff3c4", "#ffd166"),
    ("#ffd9c0", "#ff9e6d"), ("#d4f5f5", "#7fd8d8"), ("#f5d4e8", "#e08fc4"),
    ("#e8e8f0", "#a0a0c0"),
]

# Mutations: key -> (omen text, apply fn name). Applied to genome["features"].
MUTATIONS = {
    "wings_small": {"omen": "后背痒痒的，好像有什么小小的东西要鼓出来了…", "result": "长出了一对小小的翅膀！", "icon": "🪽"},
    "wings_angel": {"omen": "背上的小翅膀最近总是发烫，羽毛好像变得更白更亮了…", "result": "小翅膀变成了蓬松的天使羽翼！", "icon": "👼", "requires": "wings_small"},
    "horn": {"omen": "额头有点胀胀的，摸上去好像有个小鼓包…", "result": "额头上冒出了一只小小的角！", "icon": "🦄"},
    "halo": {"omen": "头顶总觉得轻飘飘的，好像有一圈光在慢慢转…", "result": "头顶浮现了一个金色光环！", "icon": "😇"},
    "antenna": {"omen": "头顶有点痒，像是有什么小芽要发出来…", "result": "头顶长出了一根会发光的小触角！", "icon": "📡"},
    "star_mark": {"omen": "昨晚梦到一颗星星轻轻落在额头上，醒来还有点暖暖的…", "result": "额头上出现了星星印记！", "icon": "⭐"},
    "tail_fluff": {"omen": "尾巴根麻麻的，尾巴好像越长越蓬松了…", "result": "尾巴变成了大蓬蓬尾巴！", "icon": "🐿️"},
    "blush_glow": {"omen": "脸颊总是热乎乎的，腮红好像越来越明显了…", "result": "腮红变得粉粉亮亮的，更可爱了！", "icon": "☺️"},
    "sparkle_eyes": {"omen": "眼睛亮亮的，看什么都觉得在闪闪发光…", "result": "眼睛变成了星星眼！", "icon": "🤩"},
    "scarf": {"omen": "脖子周围总觉得凉凉的，好想围点什么暖暖的东西…", "result": "围上了一条软软的小围巾！", "icon": "🧣"},
    "ear_bell": {"omen": "耳朵尖偶尔听到细细的叮当声，像梦里的小铃铛…", "result": "耳尖挂上了一只小铃铛！", "icon": "🔔"},
    "tail_ribbon": {"omen": "尾巴根有点痒，像被丝带轻轻缠了一下…", "result": "尾巴上系了一个蝴蝶结！", "icon": "🎀"},
    "cheek_star": {"omen": "脸颊有一小块暖暖的，像被星星亲了一口…", "result": "脸颊上贴了一颗小星星！", "icon": "🌟"},
    "back_cape": {"omen": "后背凉飕飕的，总想披点什么才安心…", "result": "披上了一件神气的小披风！", "icon": "🦸"},
    "feet_boots": {"omen": "脚掌痒痒的，像踩进了软软的小水坑…", "result": "穿上了一双小雨靴！", "icon": "🥾"},
    "nose_heart": {"omen": "鼻尖麻麻的，照镜子好像形状不太一样了…", "result": "鼻子变成了小小的爱心形！", "icon": "💗"},
    "aura_hearts": {"omen": "身边总觉得暖暖的，空气里像飘着甜甜的东西…", "result": "身边开始飘小爱心了！", "icon": "💞"},
    "moon_mark": {"omen": "晚上额头会映出一点弯弯的光，像月亮的影子…", "result": "额头浮现了一弯月牙印！", "icon": "🌙"},
    "glasses": {"omen": "看东西总想眯着眼，好像需要一副小眼镜…", "result": "戴上了圆框小眼镜，看起来很有学问！", "icon": "👓"},
}

# 可由 LLM 规则驱动的新增可渲染特征
NEW_FEATURES = {
    "flower": {"desc": "头上开出一朵小花", "icon": "🌸"},
    "whiskers": {"desc": "脸颊长出几根小胡须", "icon": "🐱"},
    "belly_heart": {"desc": "肚皮上浮现一个爱心印记", "icon": "💗"},
    "paw_socks": {"desc": "爪子变成白色小袜子", "icon": "🧦"},
    "freckles": {"desc": "脸颊冒出可爱的小雀斑", "icon": "雀斑"},
    "back_stripes": {"desc": "背上长出几道小条纹", "icon": "🐯"},
    "ear_tuft": {"desc": "耳尖长出一撮小毛", "icon": "🐿️"},
    "tail_star": {"desc": "尾巴尖挂着一颗小星星", "icon": "🌟"},
    "bubbles": {"desc": "身边总飘着小泡泡", "icon": "🫧"},
    "crown_mini": {"desc": "头顶冒出小小皇冠", "icon": "👑"},
    "third_eye": {"desc": "额头睁开一只小眼睛", "icon": "👁️"},
}

def _extras_file():
    from . import config
    return config.DATA_DIR / "mutations.json"

def get_mutations() -> dict:
    """内置规则 + LLM 生成的扩展规则。"""
    import json
    merged = dict(MUTATIONS)
    f = _extras_file()
    if f.exists():
        try:
            for m in json.loads(f.read_text(encoding="utf-8")):
                if m.get("key") and m.get("omen"):
                    merged[m["key"]] = m
        except Exception:
            pass
    return merged

def generate_mutations(n: int = 6) -> list[dict]:
    """用 LLM 批量生成 预兆→变异 规则（限定可渲染特征）。"""
    import json
    from . import llm
    have = set(get_mutations())
    pool = {k: v for k, v in NEW_FEATURES.items() if k not in have}
    if not pool:
        return []
    feat_txt = "\n".join(f"- {k}: {v['desc']}" for k, v in pool.items())
    prompt = (
        "你在为一只像素宠物设计「变异预兆」规则。每条规则：宠物先出现一个含蓄可爱的身体感受/梦境预兆(omen)，"
        "一段时间后发生对应变化(result)。预兆要像'后背痒痒的，好像有什么要鼓出来了…'这样口语、可爱、有画面感，"
        "不要直接说破要长什么。\n"
        f"可用特征(必须从中选key)：\n{feat_txt}\n"
        f"请生成{min(n, len(pool))}条不同特征的规则。严格只输出 JSON 数组："
        '[{"key":"特征key","omen":"预兆…","result":"变化描述！","icon":"一个emoji"}]'
    )
    obj = llm.ask_json(prompt)
    items = obj if isinstance(obj, list) else (obj.get("rules") if isinstance(obj, dict) else None)
    if not items:
        # ask_json 只取 dict；数组需单独解析
        text = llm.ask(prompt) or ""
        import re
        m = re.search(r"\[.*\]", text, re.S)
        try:
            items = json.loads(m.group(0)) if m else []
        except Exception:
            items = []
    out = []
    f = _extras_file()
    existing = []
    if f.exists():
        try:
            existing = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    seen = {m["key"] for m in existing} | set(MUTATIONS)
    for it in items or []:
        k = it.get("key")
        if k in pool and k not in seen and it.get("omen"):
            rule = {"key": k, "omen": str(it["omen"]), "result": str(it.get("result", NEW_FEATURES[k]["desc"] + "！")),
                    "icon": str(it.get("icon", NEW_FEATURES[k]["icon"]))[:4]}
            existing.append(rule); out.append(rule); seen.add(k)
    if out:
        from . import config
        config.ensure_dirs()
        f.write_text(json.dumps(existing, ensure_ascii=False, indent=1), encoding="utf-8")
    return out

ACCESSORY_NAMES = {"none": "无", "scarf": "小围巾", "bow": "蝴蝶结", "hat": "小圆帽", "glasses": "圆框眼镜", "crown": "小皇冠"}

FRIEND_POOL = [
    {"name": "字节鼠", "species": "住在缓存洞里的小仓鼠", "color": "#ffe5a0"},
    {"name": "像素喵", "species": "终端里出生的像素猫", "color": "#cfe4ff"},
    {"name": "缓存龟", "species": "背壳上刻着 LRU 的小乌龟", "color": "#c8f0d4"},
    {"name": "泡芙鸟", "species": "圆滚滚的奶油色小鸟", "color": "#fff3c4"},
    {"name": "补丁熊", "species": "打满可爱补丁的小熊", "color": "#ffd9c0"},
]

PLACES = ["缓存森林", "回收站海滩", "堆栈山谷", "彩虹管道", "隔壁终端的猫窝", "日志湖", "像素草原", "临时文件市集"]

def seed_from(desc: str) -> int:
    return int(hashlib.sha256(desc.encode()).hexdigest()[:12], 16)

def random_genome(desc: str) -> dict:
    rng = random.Random(seed_from(desc))
    base, accent = rng.choice(PALETTES)
    return {
        "base": base, "accent": accent,
        "ear": rng.choice(EAR_TYPES[:-1]),
        "eyes": rng.choice(EYE_TYPES[:3]),
        "mouth": rng.choice(MOUTH_TYPES),
        "tail": rng.choice(TAIL_TYPES),
        "pattern": rng.choice(PATTERNS),
        "features": [],
        "seed": seed_from(desc) % 100000,
    }

def validate_genome(g: dict, desc: str) -> dict:
    """Merge LLM-proposed genome over a seeded random one, clamping values."""
    base = random_genome(desc)
    if not isinstance(g, dict):
        return base
    for key, choices in (("ear", EAR_TYPES), ("eyes", EYE_TYPES), ("mouth", MOUTH_TYPES),
                         ("tail", TAIL_TYPES), ("pattern", PATTERNS)):
        if g.get(key) in choices:
            base[key] = g[key]
    for key in ("base", "accent"):
        v = g.get(key, "")
        if isinstance(v, str) and len(v) == 7 and v[0] == "#":
            try:
                int(v[1:], 16)
                base[key] = v
            except ValueError:
                pass
    return base

def available_mutations(st: dict) -> list[str]:
    have = set(st.get("mutations", []))
    destiny = st.get("mutation_destiny")
    if destiny is None:
        # 每只宠物命中注定的变异子集（~60%），其余永远不会发生——不是每个必选
        rng = random.Random(st.get("id") or st.get("name") or "pet")
        allm = get_mutations()
        destiny = [k for k in allm if rng.random() < 0.6]
        for k in list(destiny):                      # 依赖链补齐
            req = allm[k].get("requires")
            if req and req not in destiny:
                destiny.append(req)
        st["mutation_destiny"] = destiny
    out = []
    for key, m in get_mutations().items():
        if key in have or key not in destiny:
            continue
        if m.get("requires") and m["requires"] not in have:
            continue
        out.append(key)
    return out

def apply_mutation(st: dict, key: str) -> None:
    g = st["genome"]
    feats = g.setdefault("features", [])
    if key not in feats:
        feats.append(key)
    if key == "tail_fluff":
        g["tail"] = "fluff"
    if key == "sparkle_eyes":
        g["eyes"] = "sparkle"
    st["mutations"].append(key)
