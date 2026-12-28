"""分级情景记忆：清晰 → 模糊 → 遗忘（遗忘曲线衰减）。

- 重要的事(importance高)记得牢、衰减慢；琐碎的事很快模糊遗忘。
- 用户提起某段记忆 → 重新强化记牢(reinforce)；当时很有记忆点的事初始强度高。
- 回忆时：清晰的清楚说起，模糊的含糊说起，遗忘的不主动想起(除非被提起)。
"""
from __future__ import annotations
import random, re, time, uuid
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
            was_forgotten = tier(m["strength"]) == "遗忘"
            gain = 0.5 if was_forgotten else REINFORCE_GAIN   # 快忘的事被提起→重新固化，增益更大
            m["strength"] = round(min(1.0, m["strength"] + gain), 3)
            m["recalls"] = m.get("recalls", 0) + 1
            m["last_reinforce"] = state.now()
            if was_forgotten:
                m["_resolidified"] = True    # 本次对话里"想起来了"，细节恢复清晰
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

# ---- 模糊化复述：久了细节真的丢失，不是加个前缀 ----
KIND_HINT = {"event": "一件小事", "play": "一起玩的事", "milestone": "一个很重要的日子",
             "emotional": "你对我说过的心里话", "preference": "你的一个小喜好"}
_TIME_WORDS = re.compile(r"(今天|昨天|前天|上周|上个月|去年|星期[一二三四五六日天]|周[一二三四五六日末]|\d{1,4}[年月日号点时分秒]+)")

def _fuzzify(m: dict) -> str:
    """生成稳定的模糊版本（按记忆id做种子，同一段记忆每次模糊得一样）：
    数字/日期糊掉、只留主干、砍掉括号里的细节。"""
    if m.get("fuzzy"):
        return m["fuzzy"]
    rng = random.Random(m["id"])
    t = re.sub(r"[（(][^）)]*[）)]", "", m["text"])          # 括号细节先丢
    t = _TIME_WORDS.sub(lambda x: "那天" if "天" in x.group(0) or "日" in x.group(0) else "有一次", t)
    t = re.sub(r"\d+", "几", t)                              # 具体数字→"几"
    parts = [p for p in re.split(r"[，。；！？,;!?]", t) if p.strip()]
    keep = parts[:1] + ([parts[1]] if len(parts) > 2 and rng.random() < 0.5 else [])
    fuzzy = "…".join(p.strip() for p in keep)
    if len(fuzzy) > 26:                                       # 太长也记不全
        fuzzy = fuzzy[:26] + "…"
    m["fuzzy"] = fuzzy
    return fuzzy

def describe(m: dict) -> str:
    if m.pop("_resolidified", False):   # 被提起而重新固化→本次细节恢复清晰
        return f"（用户提起，你又想起来了，细节重新清晰）{m['text']}"
    t = tier(m["strength"])
    if t == "清晰":
        return m["text"]
    if t == "模糊":
        return f"（细节模糊了，只能含糊说起，别编造具体数字/日期）好像…{_fuzzify(m)}…记不太清了"
    hint = (m.get("tags") or [None])[0] or KIND_HINT.get(m.get("kind"), "一件事")
    return f"（快忘了，只剩一点感觉，说不出内容）隐约记得有件事…跟「{hint}」有关？用户要是提起细节，你才能想起来"
