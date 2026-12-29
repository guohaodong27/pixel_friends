"""纪念日：国家纪念日（庄严肃穆）+ 个人记忆（生日/恋爱纪念日等，从聊天学习）。"""
from __future__ import annotations
import json, time
from . import config

# 国家纪念日： solemn=True 时宠物庄严肃穆，不快乐不卖萌
NATIONAL_MEMORIALS = {
    "nanjing": {"name": "南京大屠杀死难者国家公祭日", "dates": [(12, 13)],
                "kind": "mourning", "attire": "white_flower", "solemn": True,
                "theme": "铭记历史、缅怀同胞、珍爱和平、开创未来",
                "fallback": "今天是南京大屠杀死难者国家公祭日。我安静地低下头，和你一起缅怀逝去的同胞。铭记历史，珍爱和平。"},
    "victory": {"name": "中国人民抗日战争胜利纪念日", "dates": [(9, 3)],
                "kind": "commemoration", "attire": "military_cap", "solemn": True,
                "theme": "铭记历史、缅怀先烈、珍爱和平、开创未来",
                "fallback": "今天是中国人民抗日战争胜利纪念日。我戴上军帽，庄重地向先烈致敬。铭记历史，缅怀先烈，珍爱和平。"},
    "martyrs": {"name": "烈士纪念日", "dates": [(9, 30)],
                "kind": "mourning", "attire": "white_flower", "solemn": True,
                "theme": "缅怀先烈、致敬英雄",
                "fallback": "今天是烈士纪念日。我静静肃立，向英雄们低头致意。他们的牺牲，换来今天的安宁。"},
}

def _file():
    return config.DATA_DIR / "memories.json"

def get_memories() -> list[dict]:
    if _file().exists():
        try:
            return json.loads(_file().read_text(encoding="utf-8"))
        except Exception:
            return []
    return []

def add_memory(name: str, month: int, day: int, mtype: str = "custom", relation: str = "") -> dict:
    ms = get_memories()
    m = {"id": f"{mtype}_{month}_{day}", "name": name, "month": month, "day": day,
         "type": mtype, "relation": relation, "ts": time.time()}
    ms = [x for x in ms if x["id"] != m["id"]]
    ms.append(m)
    config.ensure_dirs()
    _file().write_text(json.dumps(ms, ensure_ascii=False, indent=1), encoding="utf-8")
    return m

def remove_memory(mid: str) -> bool:
    ms = get_memories()
    n = [x for x in ms if x["id"] != mid]
    if len(n) != len(ms):
        _file().write_text(json.dumps(n, ensure_ascii=False, indent=1), encoding="utf-8")
        return True
    return False

def memorial_today():
    md = (time.localtime().tm_mon, time.localtime().tm_mday)
    for mid, m in NATIONAL_MEMORIALS.items():
        if md in m["dates"]:
            return mid
    return None

def personal_today() -> list[dict]:
    md = (time.localtime().tm_mon, time.localtime().tm_mday)
    return [m for m in get_memories() if (m["month"], m["day"]) == md]

def is_parent_request(text: str) -> bool:
    return any(k in text for k in ("叫我爸爸", "叫爸爸", "我是你爸爸", "叫我妈妈", "叫妈妈",
                                   "我是你妈妈", "喊爸爸", "喊妈妈", "叫爸", "叫妈"))

def learn(st: dict, user_text: str) -> list[dict]:
    """从聊天中提取值得记住的日期（生日/纪念日）。pending_memory 引导类型。"""
    from . import llm
    pending = st.get("pending_memory")
    hint = f"（用户刚让你叫爸爸/妈妈，若在询问恋爱纪念日，请把提到的日期记为 love_anniversary）" if pending else ""
    prompt = (
        "从用户这句话里提取值得宠物记住的个人日期（生日、恋爱纪念日、重要纪念日）。"
        f"{hint}若没有明确日期则输出空数组。严格只输出 JSON 数组："
        '[{"name":"如 用户的生日/恋爱纪念日","month":1-12,"day":1-31,"type":"birthday|love_anniversary|custom"}]\n'
        f"用户说：{user_text}"
    )
    text = llm.ask(prompt) or ""
    import re
    m = re.search(r"\[.*\]", text, re.S)
    try:
        items = json.loads(m.group(0)) if m else []
    except Exception:
        items = []
    out = []
    for it in items or []:
        try:
            mo, dy = int(it["month"]), int(it["day"])
            if not (1 <= mo <= 12 and 1 <= dy <= 31):
                continue
        except Exception:
            continue
        mtype = pending or it.get("type", "custom")
        out.append(add_memory(it.get("name", "纪念日"), mo, dy, mtype))
    if out and pending:
        st["pending_memory"] = None
    return out
