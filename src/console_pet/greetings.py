"""打招呼语：预置 + 用户可编辑。用于"敲门"配对，也可作聊天开场。

模板里 {me} 会替换成自家宠物名。
"""
from __future__ import annotations
import json, random
from . import config

DEFAULTS = [
    "你好呀，我是{me}，可以来你家玩吗？",
    "嗨～{me}来敲门啦！",
    "路过你家，想打个招呼 (・ω・)ノ",
    "{me}想认识你，开开门嘛～",
    "咚咚咚～是{me}哦！",
    "我是{me}，听说你家很有趣，来串串门～",
]

def _file():
    return config.DATA_DIR / "greetings.json"

def load() -> list[str]:
    if _file().exists():
        try:
            v = json.loads(_file().read_text(encoding="utf-8"))
            if isinstance(v, list) and v:
                return [str(x) for x in v]
        except Exception:
            pass
    return list(DEFAULTS)

def save(lst: list[str]) -> None:
    config.ensure_dirs()
    _file().write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")

def add(text: str) -> int:
    lst = load(); lst.append(text); save(lst)
    return len(lst) - 1

def remove(i: int) -> bool:
    lst = load()
    if 0 <= i < len(lst):
        lst.pop(i); save(lst); return True
    return False

def edit(i: int, text: str) -> bool:
    lst = load()
    if 0 <= i < len(lst):
        lst[i] = text; save(lst); return True
    return False

def reset() -> None:
    save(list(DEFAULTS))

def pick() -> str:
    return random.choice(load())

def render(template: str, me: str) -> str:
    return template.replace("{me}", me)
