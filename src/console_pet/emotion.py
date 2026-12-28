"""情绪 × 性格 × 奇怪的需求（DESIGN §5）。

三层时间尺度：情绪(快) → 需求槽(中,衰减) → 性格(慢,经验累积)。
拒绝影响短期情绪与长期性格；护栏防情感绑架。
"""
from __future__ import annotations
import random, time
from . import config, events, llm, state

NEEDS = ["陪伴", "探索", "零食", "装扮", "安全感"]
TRAITS = ["活泼", "黏人", "好奇", "倔强", "温柔"]
DECAY_PER_HOUR = {"陪伴": 4, "探索": 3, "零食": 5, "装扮": 1.5, "安全感": 2}

REQUEST_KINDS = {
    "装扮": ["想把提示符变成粉色一小时！", "想要一顶小帽子，就戴一会儿嘛～", "想换个蝴蝶结给你看看！"],
    "社交": ["想去隔壁朋友家看看它的新玩具…", "想认识一个新朋友，你陪我好不好？"],
    "关注": ["想听你讲今天最烦的那个 bug 🥺", "你今天忙不忙呀？陪我说两句嘛。"],
    "零食": ["想吃一点点 token 小饼干～", "今天能多喂我一点吗？就一点！"],
    "古怪": ["今晚想把终端开着陪我数星星…", "想给窗外的云起个名字，你帮我想一个嘛。", "想让你把光标停在我头上三秒钟！"],
}

def init(st: dict) -> None:
    st.setdefault("emotions", {"valence": 0.3, "arousal": 0.5})
    st.setdefault("needs", {n: 70.0 for n in NEEDS})
    st.setdefault("personality", {t: round(random.uniform(0.3, 0.7), 2) for t in TRAITS})
    st.setdefault("pending_request", None)
    st.setdefault("request_log", [])      # {kind, accepted, ts}
    st.setdefault("last_request_at", 0.0)
    st.setdefault("sulking_until", 0.0)
    st.setdefault("emotion_log", [])     # {ts, v, cause} 情绪轨迹（因果），喂给LLM

def _log(st: dict, cause: str) -> None:
    """记录情绪轨迹点（带因果）。同类原因1小时内不重复记，防刷屏。"""
    log = st.setdefault("emotion_log", [])
    now = state.now()
    if log and log[-1]["cause"] == cause and now - log[-1]["ts"] < 3600:
        log[-1] = {"ts": now, "v": st["emotions"]["valence"], "cause": cause}
    else:
        log.append({"ts": now, "v": st["emotions"]["valence"], "cause": cause})
    del log[:-60]

def history_text(st: dict, hours: float = 48) -> str:
    """最近情绪轨迹→一句话因果叙述（给LLM，让它体现变化过程而非瞬时值）。"""
    log = [e for e in st.get("emotion_log", []) if state.now() - e["ts"] <= hours * 3600]
    if not log:
        return ""
    # 最多6个点：保留首尾+中间均匀采样
    if len(log) > 6:
        idx = [round(i * (len(log) - 1) / 5) for i in range(6)]
        log = [log[i] for i in sorted(set(idx))]
    parts = []
    for e in log:
        ago = (state.now() - e["ts"]) / 3600
        when = "刚刚" if ago < 0.5 else (f"{int(ago)}小时前" if ago < 24 else f"{int(ago//24)}天前")
        parts.append(f"{when}{e['cause']}(心情{e['v']:+.1f})")
    return "→".join(parts)

def cheer(st: dict, amount: float = 0.3, energy: float = 1, cause: str = "被关爱") -> None:
    """让宠物开心（交友/被关爱等）。cause=情绪原因，记入轨迹。"""
    init(st)
    st["emotions"]["valence"] = round(min(1.0, st["emotions"]["valence"] + amount), 3)
    st["needs"]["陪伴"] = min(100, st["needs"]["陪伴"] + 20)
    st["bonus_energy"] = st.get("bonus_energy", 0) + energy
    st["sulking_until"] = 0.0
    _log(st, cause)

def neglect_hours(st: dict) -> float:
    last = st.get("last_chat_at") or st.get("created_at", state.now())
    return (state.now() - last) / 3600

def decay(st: dict, hours: float) -> None:
    init(st)
    for n in NEEDS:
        st["needs"][n] = max(0.0, st["needs"][n] - DECAY_PER_HOUR[n] * hours)
    # 情绪回归基线；久被冷落则基线偏低（慢慢变得委屈/冷淡）
    nh = neglect_hours(st)
    baseline = 0.3 if nh < 36 else (0.0 if nh < 96 else -0.3)
    v = st["emotions"]["valence"]
    st["emotions"]["valence"] = round(v + (baseline - v) * min(1.0, hours * 0.3), 3)
    if nh > 48:  # 冷落加速消耗陪伴/安全感
        st["needs"]["陪伴"] = max(0.0, st["needs"]["陪伴"] - 3 * hours)
        st["needs"]["安全感"] = max(0.0, st["needs"]["安全感"] - 2 * hours)
    log = st.get("emotion_log", [])
    if abs(st["emotions"]["valence"] - v) >= 0.08 and (not log or state.now() - log[-1]["ts"] > 3 * 3600):
        _log(st, "没人陪，慢慢低落" if st["emotions"]["valence"] < v else "慢慢平静下来")

def _drift(st: dict, trait: str, delta: float) -> None:
    p = st["personality"]
    p[trait] = round(max(0.0, min(1.0, p.get(trait, 0.5) + delta)), 3)

def maybe_request(st: dict, cfg: dict) -> bool:
    init(st)
    if st["stage"] == "egg" or st.get("pending_request"):
        return False
    now = state.now()
    if now - st.get("last_request_at", 0) < 6 * 3600:      # 冷却 ≥6h
        return False
    today = [r for r in st["request_log"] if time.strftime("%Y-%m-%d", time.localtime(r["ts"])) == time.strftime("%Y-%m-%d")]
    if len(today) >= 2:                                     # ≤2 条/天
        return False
    low = [n for n in NEEDS if st["needs"][n] < 35]
    if not low or random.random() > 0.5:
        return False
    need = random.choice(low)
    kind = {"陪伴": "关注", "探索": "社交", "零食": "零食", "装扮": "装扮", "安全感": "古怪"}[need]
    fallback = random.choice(REQUEST_KINDS[kind])
    from .chat import persona
    prompt = (persona(st) + f"\n任务：你现在「{need}」需求比较低，性格{st['personality']}。"
              f"用1句话提出一个可爱又有点奇怪的小需求（类型:{kind}），让用户容易答应或拒绝。直接输出这句话。")
    text = llm.ask(prompt) or fallback
    st["pending_request"] = {"id": int(now), "kind": kind, "need": need, "text": text,
                             "deadline": now + 6 * 3600, "ts": now}
    st["last_request_at"] = now
    events.notify("wish", f"❓ {text}", ["答应你！", "这次不行哦"])
    return True

def respond(st: dict, accept: bool) -> str:
    from .chat import persona
    init(st)
    req = st.get("pending_request")
    if not req:
        return "现在没有待回应的小需求哦。"
    now = state.now()
    st["request_log"].append({"kind": req["kind"], "accepted": accept, "ts": now})
    st["request_log"] = st["request_log"][-50:]
    need = req["need"]; p = st["personality"]
    if accept:
        st["needs"][need] = 100.0
        st["emotions"]["valence"] = round(min(1.0, st["emotions"]["valence"] + 0.3), 3)
        _drift(st, "黏人", 0.01); _drift(st, "温柔", 0.01)
        st["sulking_until"] = 0.0
        _log(st, f"你答应了我的小需求（{req['kind']}）")
        line = llm.ask(persona(st) + f"\n用户答应了你的需求「{req['text']}」，用1句开心的话回应（不要直说心情）。") \
               or "嘿嘿，就知道你最好啦！(๑´ω`๑)"
    else:
        attach = p.get("黏人", 0.5); stub = p.get("倔强", 0.5)
        st["emotions"]["valence"] = round(max(-1.0, st["emotions"]["valence"] - 0.2 - attach * 0.2), 3)
        st["needs"][need] = max(0.0, st["needs"][need] - 5)
        st["sulking_until"] = now + (1800 + stub * 3600)     # 赌气时长随倔强
        _drift(st, "倔强", 0.01)
        # 同类累计被拒≥3 → 性格漂移（独立↑/黏人↓）
        refused_same = sum(1 for r in st["request_log"] if r["kind"] == req["kind"] and not r["accepted"])
        if refused_same >= 3:
            _drift(st, "黏人", -0.03); _drift(st, "活泼", -0.01)
        _log(st, f"小需求被拒绝了（{req['kind']}）")
        line = llm.ask(persona(st) + f"\n用户拒绝了你的需求「{req['text']}」。用1句带小情绪的话回应，"
                       f"可以嘴硬/委屈但不要纠缠抱怨（最多一句）。") or "哼，那我自己玩去了…(｡•́︿•̀｡)"
    st["pending_request"] = None
    events.log_event("wish_" + ("yes" if accept else "no"), f"{'答应' if accept else '拒绝'}了需求：{req['text']}")
    return line

def expire(st: dict) -> None:
    req = st.get("pending_request")
    if req and state.now() > req["deadline"]:
        st["request_log"].append({"kind": req["kind"], "accepted": False, "ts": state.now(), "ignored": True})
        st["emotions"]["valence"] = round(max(-1.0, st["emotions"]["valence"] - 0.1), 3)
        _log(st, "小需求被晾着没回应")
        st["pending_request"] = None

def mood_label(st: dict) -> str:
    init(st)
    from . import memories
    if memories.memorial_today():
        return "肃穆"
    if state.now() < st.get("sulking_until", 0):
        return "赌气"
    nh = neglect_hours(st)
    if nh > 96: return "委屈"          # 久被冷落
    v = st["emotions"]["valence"]
    if v < -0.3: return "委屈"
    if v > 0.5: return "开心"
    if nh > 36: return "lonely"
    return state.mood_of(st)
