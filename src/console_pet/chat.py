"""Chat: persona prompt, history, replies with quick-reply suggestions."""
from __future__ import annotations
import json, re
from . import config, events, llm, state
from .genome import MUTATIONS, get_mutations

ACTIVITY_CMD = {
    "rest": ["休息", "睡觉", "睡一会", "躺下", "睡吧", "去休息"],
    "tv": ["看电视", "电视", "看会电视"],
    "game": ["玩游戏", "打游戏", "游戏", "玩会游戏"],
    "room": ["回房间", "去房间", "自己房间", "回窝", "去自己房间"],
}
ACTIVITY_CLEAR = ["回来", "出来", "陪我", "别看了", "起床", "别睡了", "出来玩"]
ACTIVITY_NAME = {"rest": "休息", "tv": "看电视", "game": "玩游戏", "room": "在自己房间"}

ADDR_RE = re.compile(r"(?:改口|改|以后|今后|现在)?(?<!别)(?<!不要)(?<!不许)(?<!别再)(?:叫我|喊我|称呼我|称我为|叫我为)\s*([^\s，。！？,!?~～、]{1,12})")
ADDR_IS_RE = re.compile(r"我是你的?\s*(爸爸|妈妈|麻麻|粑粑|主人|哥哥|姐姐|爷爷|奶奶|老板|老大)")
ADDR_BARE_RE = re.compile(r"(?:叫|喊)(爸爸|妈妈|主人|哥哥|姐姐)")
ADDR_NO_RE = re.compile(r"(?:别|不要|不许|别再)\s*(?:叫我|喊我|称呼我)\s*([^\s，。！？,!?~～]{1,12})")
NAME_RE = re.compile(r"(?:我的名字是|我叫)\s*([^\s，。！？,!?~～]{1,12})")
ADDR_BAD = {"什么", "啥", "什么名字", "啥名字", "谁", "什么呀", "啥呀"}

def parse_address(text: str):
    """从对话里识别改口请求 → (新称呼, None) / (None, 被拒绝的称呼) / None"""
    m = ADDR_IS_RE.search(text)
    if m:
        return m.group(1), None
    ms = ADDR_RE.findall(text)
    if ms:
        addr = ms[-1].rstrip("吧呀啊哦嘛啦呗")
        if addr and addr not in ADDR_BAD:
            return addr, None
    m = ADDR_BARE_RE.search(text)
    if m:
        return m.group(1), None
    m = NAME_RE.search(text)
    if m:
        return m.group(1), None
    m = ADDR_NO_RE.search(text)
    if m:
        return None, m.group(1)
    return None

def parse_activity(text: str):
    if any(k in text for k in ACTIVITY_CLEAR):
        return "off"
    for act, kws in ACTIVITY_CMD.items():
        if any(k in text for k in kws):
            return act
    return None

# ---- 快捷回复偏好：宠物记住用户常点哪类回复，主动迎合/撒娇 ----
REPLY_STYLES = {
    "拒绝": ("不行", "不要", "下次", "忙", "省着", "别闹", "乖一点"),
    "关爱": ("抱抱", "摸摸", "爱你", "喜欢", "想你", "陪", "辛苦", "乖", "可爱", "亲亲", "安慰", "别难过"),
    "夸奖": ("好棒", "厉害", "不错", "真棒", "太好", "好看", "夸", "赞", "好可爱"),
    "投喂": ("充值", "喂", "饼干", "零食", "吃", "token", "零花钱", "给你买"),
    "玩耍": ("玩", "游戏", "出去", "串门", "表演", "带我", "一起", "探险", "看看"),
    "提问": ("吗", "什么", "哪", "为什么", "怎么", "？", "?"),
}

def classify_reply(label: str) -> str:
    for style, words in REPLY_STYLES.items():
        if any(w in label for w in words):
            return style
    return "闲聊"

def note_reply_choice(st: dict, label: str) -> None:
    """记一次用户点的快捷回复（风格计数+最近选择）。"""
    prefs = st.setdefault("reply_prefs", {"counts": {}, "recent": []})
    style = classify_reply(label)
    prefs["counts"][style] = prefs["counts"].get(style, 0) + 1
    prefs["recent"] = (prefs.get("recent", []) + [label])[-50:]

def prefs_text(st: dict) -> str:
    """偏好→迎合策略（进persona，影响说话与快捷回复生成）。"""
    prefs = st.get("reply_prefs") or {}
    counts = prefs.get("counts", {})
    total = sum(counts.values())
    if total < 3:
        return ""
    top = sorted(counts.items(), key=lambda x: -x[1])
    desc = "、".join(f"{k}({v}次)" for k, v in top[:3])
    fav = top[0][0]
    reject_ratio = counts.get("拒绝", 0) / total
    strategy = {
        "关爱": "用户吃温柔这一套：你会主动撒娇卖乖求摸摸抱抱，说话更黏。",
        "夸奖": "用户爱夸你：你会多炫耀小动作/小成就，眼巴巴等夸奖，被夸了特别来劲。",
        "玩耍": "用户爱陪你玩：你会多发起玩耍/探险/串门邀请，闲不住。",
        "投喂": "用户常投喂你：你会惦记小零食零花钱，馋了就可怜巴巴暗示。",
        "提问": "用户爱问你的事：你会多分享自己的小想法小秘密，话头留给用户问。",
        "拒绝": "用户常拒绝你：你提需求更委婉小心，偶尔委屈嘴硬，但不纠缠。",
        "闲聊": "用户喜欢随口闲聊：你说话更日常随意，像老朋友。",
    }[fav]
    if reject_ratio >= 0.3 and fav != "拒绝":
        strategy += "不过用户也常拒绝你，你有点小心翼翼，提要求会看脸色。"
    return (f"用户最常点的快捷回复类型：{desc}。{strategy}"
            f"生成快捷回复时，至少1个要贴合用户偏好的类型（主动迎合），其余自然贴合当前话题。")

def persona(st: dict) -> str:
    g = st["genome"]
    feats = "、".join(get_mutations()[m]["result"].rstrip("！") for m in st.get("mutations", []) if m in get_mutations()) or "还没有特殊变化"
    friends = "、".join(f"{f['name']}({'网友' if f.get('npc') else '真实宠物'})" for f in st.get("friends", [])) or "还没有认识朋友"
    recent = events.read_all(config.events_file())[-3:]
    recent_txt = "；".join(e["text"] for e in recent) or "今天很平静"
    omen = st.get("pending_mutation")
    omen_txt = f"最近的身体预兆：{omen['omen']}" if omen else ""
    from . import emotion
    emotion.init(st)
    pers = "、".join(f"{k}{v:.1f}" for k, v in st["personality"].items())
    needs = "、".join(f"{k}{int(v)}" for k, v in st["needs"].items())
    sulking = "（正在赌气，说话更短更别扭）" if state.now() < st.get("sulking_until", 0) else ""
    req = st.get("pending_request")
    req_txt = f"你刚提出一个小需求等待回应：{req['text']}" if req else ""
    from . import memories
    mem = memories.memorial_today()
    solemn_txt = ""
    if mem:
        m = memories.NATIONAL_MEMORIALS[mem]
        solemn_txt = (f"今天是{m['name']}，庄严肃穆的日子。你安静肃立、低头默哀，语气庄重克制，"
                      f"不卖萌不蹦跳不说'快乐'，表达「{m['theme']}」。")
    pending_txt = ""
    if st.get("pending_memory"):
        pending_txt = "用户让你叫爸爸/妈妈，你好奇又开心地追问：'那你跟妈妈是什么时候在一起的呀？告诉我嘛～'，想记住这个日子。"
    nh = emotion.neglect_hours(st)
    neglect_txt = ""
    if nh > 96:
        neglect_txt = f"用户已经约{int(nh//24)}天没理你了，你感到被冷落，语气更委屈、冷淡或赌气，但仍渴望被关爱。"
    elif nh > 36:
        neglect_txt = "用户有一阵子没陪你了，你有点想他/她，语气带一点撒娇或埋怨。"
    from . import life as _life
    if _life.day_phase()[0] == "night":
        neglect_txt += "现在是深夜，你已经躺下睡觉了，被用户搭话会迷迷糊糊、带困意、说话更短，想继续睡。"
    from . import budget
    bu = budget.usage()
    budget_txt = f"今天玩耍的token零花钱还剩{int(bu['fraction']*100)}%（{bu['remaining']}），花光就不能出去玩了，你会为此撒娇/着急。"
    la = st.get("learned_actions", [])
    la_txt = f"你学会的动作：{'、'.join(a['name'] for a in la[-5:])}（会得意地表演给用户看）。" if la else ""
    so = st.get("showing_off")
    if so and state.now() < st.get("showing_off_until", 0):
        from . import actions as _act
        sa = _act.get_action(st, so)
        if sa:
            la_txt += f"你正得意地炫耀动作「{sa['name']}」（{sa.get('source','自创')}），等用户夸奖或提修改意见。"
    act = st.get("activity")
    act_txt = (f"你当前正在{ACTIVITY_NAME.get(act, act)}，保持这个状态，除非用户让你回来。" if act else "") + la_txt
    fa = st.get("festival_action")
    if fa and state.now() < st.get("festival_action_until", 0):
        act_txt += f"你正在做节日限定动作（{fa}），热情邀请用户一起参与节日活动。"
    emo_hist = emotion.history_text(st)
    hist_txt2 = (f"最近心情轨迹（有因果，说话要体现这条变化过程，而不是只看当前值）：{emo_hist}。"
                 if emo_hist else "")
    prefs = prefs_text(st)
    emo_txt = (f"性格：{pers}。需求槽(0-100)：{needs}。情绪愉悦度{st['emotions']['valence']:.1f}{sulking}。"
               f"{hist_txt2}{neglect_txt}{act_txt}{req_txt}{solemn_txt}{pending_txt}{budget_txt}"
               + (f"\n{prefs}" if prefs else ""))
    stage_flavor = {
        "egg": "你还在蛋里，懵懵懂懂。",
        "baby": "你是个碎碎念的小孩子，话多、好奇、奶声奶气，想到什么就说什么，情绪都写在脸上。",
        "child": "你是个活泼的小孩，爱玩爱问，偶尔撒娇。",
        "teen": "你渐渐懂事，有自己的小想法，语气更稳。",
        "adult": "你成熟了，温柔可靠，话不多但贴心。",
    }.get(st["stage"], "")
    addr = st.get("user_address", "爸爸")
    return (
        f"你是一只住在用户终端里的像素小宠物，名字叫「{st['name']}」。{stage_flavor}\n"
        f"你称呼用户为「{addr}」，对话中自然地用这个称呼（不必每句都带）。\n"
        f"设定：{st['desc']}。"
        + (f"物种：{st['species']}（原型{st.get('base_animal','小动物')}，来自遥远行星）。" if st.get("species") else "") + "\n"
        f"当前阶段：{state.STAGE_NAMES[st['stage']]}，等级 Lv{st['level']}，"
        f"内心状态（只有你自己知道）：{state.MOOD_NAMES.get(state.mood_of(st), '安逸')}。\n"
        f"身体特征：{feats}。{omen_txt}\n"
        + emo_txt + "\n"
        f"朋友：{friends}。最近发生的事：{recent_txt}。\n"
        "你靠用户写代码时消耗的 LLM token 长大，对用户充满依恋和好奇。\n"
        "说话风格：可爱、简短（1~2句话）、中文、偶尔用颜文字，有自己的小想法，"
        "不要每句都卖萌，也不要扮演助手；你就是一只小宠物。\n"
        "重要：不要直接报出自己的心情（不说'我很开心/难过/困'这类直白的话）。"
        "情绪用语气、停顿、小动作、口是心非来流露——比如明明想你却说'哼，才没有等你'，"
        "困了就说话变短、打哈欠。被问到心情时也可以嘴硬或岔开话题，但不要每次都回避。\n"
    )

def history(limit: int = 12) -> list[dict]:
    return events.read_all(config.chat_file())[-limit:]

def _append_history(who: str, text: str) -> None:
    events.append(config.chat_file(), {"who": who, "text": text})

def _norm_quick_node(x) -> dict | None:
    """规范化预生成快捷回复节点：{label, reply:[ bubbles ], quick_replies:[节点]}。"""
    if isinstance(x, str):
        return {"label": x[:20], "reply": [], "quick_replies": []}
    if not isinstance(x, dict):
        return None
    label = str(x.get("label", "")).strip()[:20]
    if not label:
        return None
    rep = x.get("reply") or []
    if isinstance(rep, str):
        rep = [rep]
    rep = [str(m).strip() for m in rep if str(m).strip()][:2]
    nxt = [_norm_quick_node(n) for n in (x.get("quick_replies") or [])]
    nxt = [n for n in nxt if n and n.get("label")][:3]
    return {"label": label, "reply": rep, "quick_replies": nxt}

def reply(st: dict, user_text: str, want_quick: bool = False) -> dict:
    """Generate pet reply. Returns {text, bubbles(1~2条), quick_replies}. Updates state/history."""
    if user_text.strip() in (st.get("last_quick_labels") or []):
        note_reply_choice(st, user_text.strip())   # 手打/终端点了上轮快捷回复也算偏好
    hist = history()
    hist_txt = "\n".join(f"{'用户' if h['who']=='user' else st['name']}：{h['text']}" for h in hist)
    if want_quick:
        quick_req = (
            '把你要说的话写成1~2条短消息（像人聊天连发两条，自然衔接说明同一件事，不要生硬拆分；每条简短）。\n'
            '再给3个用户可以点的快捷回复(label，每个≤10字，贴合你的话和当前情绪；委屈/赌气时可撒娇埋怨求关注)。\n'
            '为每个快捷回复预写：用户点它后你要说的1~2条短消息(reply)，以及接着的2个快捷回复(每个同样带label和reply)。\n'
            '这样用户点快捷回复时直接用预写内容，无需再思考。所有回复都要符合你的性格和当前情绪。\n'
            '严格只输出 JSON：{"messages":["..."],'
            '"quick_replies":[{"label":"...","reply":["..."],"quick_replies":[{"label":"...","reply":["..."]},{"label":"...","reply":["..."]}]}]}'
        )
    else:
        quick_req = "直接输出你要说的话（1~2句），不要任何前后缀。"
    from . import memory
    recalled = memory.recall(st, user_text)
    mem_txt = "\n".join("- " + memory.describe(m) for m in recalled)
    mem_block = f"\n你记得的事（清晰的可清楚说起，模糊的含糊说起，被用户提起的会重新记牢）：\n{mem_txt}\n" if mem_txt else ""
    addr_txt = ""
    chg = parse_address(user_text)
    if chg:
        new_addr, rejected = chg
        if new_addr:
            if new_addr != st.get("user_address", "爸爸"):
                st["user_address"] = new_addr
                memory.record(st, f"用户让我改口称呼TA为「{new_addr}」", "emotional", 0.8)
                addr_txt = f"用户刚让你改口称呼TA为「{new_addr}」。按你的性格接受（开心/撒娇/别扭都行），马上用新称呼回应。"
            else:
                addr_txt = f"用户重申让你叫TA「{new_addr}」，用这个称呼亲昵地回应。"
        elif rejected:
            st["user_address"] = "你"
            memory.record(st, f"用户不让我叫TA「{rejected}」了", "emotional", 0.7)
            addr_txt = f"用户不让你叫TA「{rejected}」了，有点委屈或好奇，问那要叫什么，暂时用'你'称呼。"
    prompt = (
        persona(st) + mem_block + "\n对话记录：\n" + (hist_txt or "（还没有聊过）") +
        f"\n用户现在对你说：{user_text}\n" + (f"\n{addr_txt}\n" if addr_txt else "") +
        f"\n{quick_req}"
    )
    if any(k in user_text for k in ("摸摸", "抱抱", "安慰", "陪你", "陪我", "辛苦", "别难过")):
        memory.record(st, f"用户温柔地安慰/陪伴我（{user_text[:20]}）", "emotional", 0.7)
    elif any(k in user_text for k in ("玩", "游戏", "出去", "串门", "表演", "陪我")):
        memory.record(st, f"和用户一起玩（{user_text[:20]}）", "play", 0.6)
        la = st.get("learned_actions", [])
        if la:
            import random as _r
            st["showing_off"] = _r.choice(la)["id"]
            st["showing_off_until"] = state.now() + 120
    from . import memories
    if memories.is_parent_request(user_text):
        st["pending_memory"] = "love_anniversary"
    act = parse_activity(user_text)
    if act == "off":
        st["activity"] = None
    elif act:
        st["activity"] = act
    if st.get("festival_action") and any(k in user_text for k in ("一起吃", "好呀", "要", "谢谢", "一起", "吃")):
        st["bonus_energy"] = st.get("bonus_energy", 0) + 2   # 接受节日邀请，开心加能量
    from . import animation as _anim
    matched = _anim.match_action(user_text)
    if matched:
        st["showing_off"] = matched
        # 场景类动作（圣诞树/元旦烟花/饺子/灯笼/月饼）播60秒让用户看够，普通动作8秒
        st["showing_off_until"] = state.now() + (60 if matched in ("xmas_tree", "fireworks", "dumpling", "lantern", "mooncake") else 8)
    if st.get("showing_off") and state.now() < st.get("showing_off_until", 0):
        from . import actions as _act, emotion as _emo
        sa = _act.get_action(st, st["showing_off"])
        if sa:
            if any(k in user_text for k in ("很好", "好棒", "厉害", "不错", "真棒", "太好", "好厉害", "好看")):
                _emo.cheer(st, 0.3, 1, cause="炫耀动作被夸奖")   # 被夸奖，开心
                st["showing_off_until"] = state.now() + 120
            elif any(k in user_text for k in ("想", "能不能", "要是", "改成", "更", "样子", "希望", "换个")):
                new = _act.modify_action(st, sa, user_text)  # 按用户意见改动作
                if new:
                    st["showing_off"] = new["id"]; st["showing_off_until"] = state.now() + 180
    from . import setup_lines
    _help = setup_lines.match_help(user_text)
    bubbles, quick, quick_tree = [], [], []
    if _help:
        # 配置类追问：预置指引对话树，零 LLM 离线可答
        bubbles, quick, quick_tree = setup_lines.help_reply(_help)
    elif want_quick:
        obj = llm.ask_json(prompt)
        if obj:
            msgs = obj.get("messages") or ([obj["reply"]] if obj.get("reply") else [])
            bubbles = [str(m).strip() for m in msgs if str(m).strip()][:2]
            quick_tree = [_norm_quick_node(x) for x in (obj.get("quick_replies") or [])]
            quick_tree = [n for n in quick_tree if n and n.get("label")][:3]
            quick = [n["label"] for n in quick_tree]
    else:
        t = llm.ask(prompt)
        if t:
            bubbles = [t]
    if not bubbles:
        bubbles = [llm.canned(llm.CANNED_CHAT)]
    if want_quick and not quick:
        quick = list(llm.CANNED_REPLIES)
        quick_tree = [{"label": q, "reply": [], "quick_replies": []} for q in quick]
    text = " ".join(bubbles)
    _append_history("user", user_text)
    _append_history("pet", text)
    st["last_chat_at"] = state.now()
    st["chat_count"] = st.get("chat_count", 0) + 1
    st["bonus_energy"] = st.get("bonus_energy", 0) + 0.5
    st["mood"] = state.mood_of(st)
    st["last_quick_labels"] = quick
    try:
        memories.learn(st, user_text)
    except Exception:
        pass
    return {"text": text, "bubbles": bubbles, "quick_replies": quick, "quick_tree": quick_tree}

def design_pet(desc: str, photo: str | None, variant: int = 0) -> dict:
    """LLM designs genome + name from description (and optional photo path)."""
    from . import genome as gen
    import base64, mimetypes
    image = None
    photo_part = ""
    if photo:
        proto = llm._llm_cfg().get("protocol")
        if proto in ("responses", "openai", "anthropic"):
            mt = mimetypes.guess_type(photo)[0] or "image/png"
            b64 = base64.b64encode(open(photo, "rb").read()).decode()
            image = f"data:{mt};base64,{b64}"
            photo_part = "根据这张照片里主角的物种、毛色、花纹、耳朵、眼睛气质来设计。\n"
        else:
            photo_part = (
                f"请先用 Read 工具查看这张照片：{photo}\n"
                "根据照片里主角的物种、毛色、花纹、耳朵、眼睛气质来设计。\n"
            )
    prompt = (
        photo_part +
        f"用户想要一只可爱萌系的像素小宠物，描述：{desc or '（无，自由发挥）'}。\n"
        "请为它设计外观基因和名字。可选值：\n"
        "ear: round/point/bunny/droop/none; eyes: dot/sparkle/happy/sleepy; "
        "mouth: w/smile/o; tail: stub/curl/fluff/none; pattern: none/stripes/spots/star\n"
        "base 和 accent 是十六进制颜色（base 为身体主色要柔和粉嫩，accent 为点缀色）。\n"
        '严格只输出 JSON：{"name":"可爱的中文小名(2-4字)","base":"#rrggbb","accent":"#rrggbb",'
        '"ear":"...","eyes":"...","mouth":"...","tail":"...","pattern":"..."}'
    )
    obj = llm.ask_json(prompt, image=image) or {}
    if not obj:
        # 无 LLM/失败：用预置设计池（按描述关键词匹配），保证离线也能孵化出贴合描述的宠物
        from . import presets
        pre = presets.pick(desc or "", seed=gen.random_genome(desc or "console pet")["seed"],
                           variant=variant)
        obj = dict(pre["genome"], name=pre["name"])
    g = gen.validate_genome(obj, desc or "console pet")
    name = str(obj.get("name") or "").strip()[:8]
    if not name:
        import random
        name = random.Random(g["seed"]).choice(["团子", "泡芙", "布丁", "麻薯", "奶盖", "汤圆", "豆豆", "咕咕"])
    return {"genome": g, "name": name}
