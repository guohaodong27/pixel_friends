# -*- coding: utf-8 -*-
"""预置宠物设计池：无 LLM 时孵化/领养仍可生成可爱且贴合描述的宠物。"""
from __future__ import annotations
import random

# 手工预置：genome 枚举与 genome.py 一致；keywords 用于描述匹配
PRESETS = [
    {"name": "奶团子", "species": "奶油垂耳兔", "base_animal": "兔", "style": "童话",
     "keywords": ["奶油", "白", "兔", "垂耳", "团子", "软"],
     "lore": "它来自很远的奶油行星，那里总有爱它的主人，请好好善待它。",
     "genome": {"base": "#fff3e0", "accent": "#ffb3c6", "ear": "droop", "eyes": "sparkle",
                "mouth": "w", "tail": "stub", "pattern": "none"}},
    {"name": "薄荷崽", "species": "薄荷棘龙", "base_animal": "小恐龙", "style": "童话",
     "keywords": ["薄荷", "绿", "恐龙", "刺", "龙"],
     "lore": "它来自很远的薄荷行星，那里总有爱它的主人，请好好善待它。",
     "genome": {"base": "#d8f3dc", "accent": "#74c69d", "ear": "point", "eyes": "dot",
                "mouth": "smile", "tail": "curl", "pattern": "stripes"}},
    {"name": "星尘狐", "species": "星尘狐", "base_animal": "狐狸", "style": "科幻",
     "keywords": ["紫", "星", "狐", "宇宙", "尾巴"],
     "lore": "它来自很远的星尘行星，那里总有爱它的主人，请好好善待它。",
     "genome": {"base": "#e7d8ff", "accent": "#9d7bff", "ear": "point", "eyes": "sparkle",
                "mouth": "w", "tail": "fluff", "pattern": "star"}},
    {"name": "布丁猫", "species": "奶油云猫", "base_animal": "猫", "style": "童话",
     "keywords": ["黄", "橘", "猫", "布丁", "奶"],
     "lore": "它来自很远的布丁行星，那里总有爱它的主人，请好好善待它。",
     "genome": {"base": "#ffe8c2", "accent": "#f4a259", "ear": "point", "eyes": "happy",
                "mouth": "smile", "tail": "curl", "pattern": "spots"}},
    {"name": "雪泡泡", "species": "数据水母", "base_animal": "水母", "style": "科幻",
     "keywords": ["蓝", "雪", "水母", "泡泡", "冰"],
     "lore": "它来自很远的冰雪行星，那里总有爱它的主人，请好好善待它。",
     "genome": {"base": "#f0f7ff", "accent": "#8ecae6", "ear": "round", "eyes": "sleepy",
                "mouth": "o", "tail": "none", "pattern": "none"}},
    {"name": "莓莓", "species": "莓果兔", "base_animal": "兔", "style": "童话",
     "keywords": ["粉", "莓", "草莓", "兔", "蝴蝶结"],
     "lore": "它来自很远的莓果行星，那里总有爱它的主人，请好好善待它。",
     "genome": {"base": "#ffd6e0", "accent": "#ff5d8f", "ear": "bunny", "eyes": "sparkle",
                "mouth": "smile", "tail": "stub", "pattern": "spots"}},
    {"name": "咕咕", "species": "像素咕咕鸟", "base_animal": "鸟", "style": "现实",
     "keywords": ["灰", "鸟", "咕", "鸽"],
     "lore": "它来自很远的像素行星，那里总有爱它的主人，请好好善待它。",
     "genome": {"base": "#e9ecef", "accent": "#adb5bd", "ear": "none", "eyes": "dot",
                "mouth": "o", "tail": "none", "pattern": "stripes"}},
    {"name": "豆豆", "species": "苔原豆熊", "base_animal": "熊", "style": "童话",
     "keywords": ["熊", "豆", "绿", "圆"],
     "lore": "它来自很远的苔原行星，那里总有爱它的主人，请好好善待它。",
     "genome": {"base": "#dfe7d5", "accent": "#6b8f71", "ear": "round", "eyes": "happy",
                "mouth": "w", "tail": "stub", "pattern": "stripes"}},
]


def pick(desc: str, seed: int = 0, variant: int = 0) -> dict:
    """按描述关键词匹配预置设计；无命中/平局用 seed+variant 决定（可复现、换一只有变化）。"""
    desc = desc or ""
    scored = [(sum(1 for k in p["keywords"] if k in desc), i) for i, p in enumerate(PRESETS)]
    best = max(s for s, _ in scored)
    cands = [i for s, i in scored if s == best] if best > 0 else list(range(len(PRESETS)))
    idx = random.Random((seed or 0) + variant * 7919).choice(cands)
    p = PRESETS[idx]
    return {"name": p["name"], "species": p["species"], "base_animal": p["base_animal"],
            "style": p["style"], "lore": p["lore"], "genome": dict(p["genome"])}
