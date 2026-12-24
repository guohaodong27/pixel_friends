"""分级情景记忆：清晰 → 模糊 → 遗忘（遗忘曲线衰减）。

- 重要的事(importance高)记得牢、衰减慢；琐碎的事很快模糊遗忘。
- 用户提起某段记忆 → 重新强化记牢(reinforce)；当时很有记忆点的事初始强度高。
- 回忆时：清晰的清楚说起，模糊的含糊说起，遗忘的不主动想起(除非被提起)。
"""
from __future__ import annotations
import time, uuid
from . import state

DECAY_PER_HOUR = 0.012          # 基础遗忘速率（×(1-importance)）
REINFORCE_GAIN = 0.35

def tier(strength: float) -> str:
    if strength >= 0.7:
        return "清晰"
    if strength >= 0.35:
        return "模糊"
    return "遗忘"

def _mems(st: dict) -> list:
    return st.setdefault("episodic", [])

def record(st: dict, text: str, kind: str = "event", importance: float = 0.5,
           tags: list | None = None) -> dict:
    ms = _mems(st)
    m = {"id": uuid.uuid4().hex[:8], "text": text, "kind": kind,
         "strength": round(0.5 + 0.5 * importance, 3), "importance": importance,
         "created": state.now(), "last_reinforce": state.now(), "recalls": 0,
         "tags": tags or []}
    ms.append(m)
    # 控制规模：保留最近 120 条
    if len(ms) > 120:
        ms.sort(key=lambda x: x["strength"], reverse=True)
        del ms[120:]
    return m

def decay(st: dict, hours: float) -> None:
    for m in _mems(st):
        rate = DECAY_PER_HOUR * (1 - m.get("importance", 0.5))
        m["strength"] = round(max(0.0, m["strength"] - rate * hours), 3)

def reinforce(st: dict, mid: str) -> dict | None:
    for m in _mems(st):
        if m["id"] == mid:
            m["strength"] = round(min(1.0, m["strength"] + REINFORCE_GAIN), 3)
            m["recalls"] = m.get("recalls", 0) + 1
            m["last_reinforce"] = state.now()
            return m
    return None

def _grams(text: str, n: int = 2) -> set:
    text = "".join(ch for ch in text if ch.strip())
    return {text[i:i+n] for i in range(len(text) - n + 1)}

def recall(st: dict, user_text: str, limit: int = 4) -> list[dict]:
    """返回相关记忆；用户提起的(关键词重合)会被重新强化。按强度排序。"""
    ug = _grams(user_text)
    relevant = []
    for m in _mems(st):
        mg = _grams(m["text"])
        for t in m.get("tags", []):
            mg |= _grams(t)
        overlap = len(ug & mg)
        if overlap >= 2:                      # 用户提起了这段记忆
            reinforce(st, m["id"])
            m["_mentioned"] = True
            relevant.append(m)
        elif m["strength"] >= 0.35:           # 主动想起的(清晰/模糊)
            relevant.append(m)
    relevant.sort(key=lambda x: x["strength"], reverse=True)
    return relevant[:limit]

def describe(m: dict) -> str:
    t = tier(m["strength"])
    if t == "清晰":
        return m["text"]
    if t == "模糊":
        return f"（有点模糊了）好像…{m['text']}"
    return f"（快忘了）隐约记得…{m['text']}"
