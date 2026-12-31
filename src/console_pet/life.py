"""Life engine: energy from cc-switch usage, levels, stages, omens,
mutations, and random life events (thoughts / visits / play / friends / wardrobe).
"""
from __future__ import annotations
import random, time
from . import actions, budget, config, emotion, events, llm, memory, state, usage
from .genome import MUTATIONS, ACCESSORY_NAMES, FRIEND_POOL, PLACES, available_mutations, get_mutations

def sync_usage(st: dict, cfg: dict) -> list[str]:
    """Update energy/level/stage. Returns list of milestone kinds."""
    since = st.get("hatch_date") or time.strftime("%Y-%m-%d", time.localtime(st["created_at"]))
    by_date = usage.energy_by_date(since)
    st["usage_seen"] = {d: round(v, 2) for d, v in by_date.items()}
    if by_date:
        st["last_usage_date"] = max(by_date)
    st["energy"] = round(sum(by_date.values()) + st.get("bonus_energy", 0), 2)
    old_level, old_stage = st["level"], st["stage"]
    st["level"] = state.level_for_energy(st["energy"], cfg)
    if st["hatched"]:
        st["level"] = max(1, st["level"])
    milestones = []
    if not st["hatched"] and st["energy"] >= cfg["egg_hatch_energy"]:
        st["hatched"] = True
        milestones.append("hatch")
    st["stage"] = state.stage_for_level(st["level"], st["hatched"])
    if st["level"] > old_level and st["hatched"]:
        milestones.append("level")
    if st["stage"] != old_stage and st["hatched"] and old_stage != "egg":
        milestones.append("stage")
    return milestones

def _schedule_next(st: dict, cfg: dict) -> None:
    lo, hi = cfg.get("mutation_interval_days", [7, 15])
    st["next_mutation_at"] = state.now() + random.uniform(lo, hi) * 86400

def start_omen(st: dict, cfg: dict | None = None) -> bool:
    cfg = cfg or config.load_config()
    if st.get("pending_mutation") or st["stage"] == "egg":
        return False
    avail = available_mutations(st)
    if not avail:
        return False
    key = random.choice(avail)
    m = get_mutations()[key]
    lo, hi = cfg.get("omen_mature_hours", [24, 72])
    st["pending_mutation"] = {
        "key": key, "omen": m["omen"], "started_at": state.now(),
        "mature_at": state.now() + random.uniform(lo, hi) * 3600,
    }
    events.notify("omen", m["omen"])
    return True

def process_mutation(st: dict, cfg: dict | None = None) -> bool:
    cfg = cfg or config.load_config()
    pm = st.get("pending_mutation")
    if not pm or state.now() < pm["mature_at"]:
        return False
    st["pending_mutation"] = None
    if random.random() < cfg.get("mutation_fizzle_chance", 0.25):
        events.notify("omen", "（那种痒痒的感觉慢慢消退了…这次好像不会变了）")
        _schedule_next(st, cfg)
        return False
    from .genome import apply_mutation
    apply_mutation(st, pm["key"])
    m = get_mutations()[pm["key"]]
    events.notify("evolve", f"✨ {m['result']}", ["哇！让我看看！", "好可爱！", "恭喜呀！"])
    _schedule_next(st, cfg)
    return True

def _pet_line(instruction: str, fallback_pool: list[str], want_quick: bool = False) -> tuple[str, list[str]]:
    from .chat import persona
    st = state.load() or {}
    quick_req = (
        '再给3个用户快捷回复(每个≤10字)。严格只输出 JSON：{"text":"...","quick_replies":["...","...","..."]}'
        if want_quick else "直接输出这句话本身，不要前后缀。"
    )
    prompt = persona(st) + f"\n任务：{instruction}\n{quick_req}"
    if want_quick:
        obj = llm.ask_json(prompt)
        if obj and obj.get("text"):
            return str(obj["text"]), [str(q)[:20] for q in (obj.get("quick_replies") or [])][:3] or list(llm.CANNED_REPLIES)
        return llm.canned(fallback_pool), list(llm.CANNED_REPLIES)
    return llm.ask(prompt) or llm.canned(fallback_pool), []

BURST_NAMES = ["早餐", "午餐", "晚餐", "晚间休息"]

def festival_action_due(st: dict, fest: str | None, today: str, phase: str) -> bool:
    """节日限定动作是否该随机展示：有节日(前夜/当天)+不在深夜+随机冷却已到+当前没在展示。
    邀请通知每天只发一次（festival_done_date 单独把关），展示本身一天可随机来多场。"""
    return (bool(fest) and phase != "night" and not st.get("festival_action")
            and state.now() >= st.get("festival_next_show", 0))

def day_phase(cfg: dict | None = None) -> tuple[str, str | None]:
    """当前时段：night(睡觉,对话0) / burst(吃饭休息,话多) / day(约30分钟一件事)。"""
    cfg = cfg or config.load_config()
    lt = time.localtime()
    mins = lt.tm_hour * 60 + lt.tm_min
    lo, hi = cfg.get("sleep_hours", [23, 7])
    night = (mins >= lo * 60 or mins < hi * 60) if lo > hi else (lo * 60 <= mins < hi * 60)
    if night:
        return "night", None
    for i, (a, b) in enumerate(cfg.get("burst_windows", [])):
        ah, am = map(int, a.split(":")); bh, bm = map(int, b.split(":"))
        if ah * 60 + am <= mins < bh * 60 + bm:
            return "burst", BURST_NAMES[i] if i < len(BURST_NAMES) else "休息"
    return "day", None

EXPLORE_WORDS = ("探险", "探索", "出去玩", "去冒险", "去逛逛", "找乐子", "去远方", "闯一闯")

def _start_outing(st: dict, dest: str, dur: float = 60) -> None:
    """记录出行→桌面显示地图路径动画。"""
    st["outing"] = {"dest": dest, "start": state.now(), "until": state.now() + dur}

def explore(st: dict) -> dict:
    """宠物自己的想法：拿零花钱去探险找乐子，生成念头+经历，满足探索欲。"""
    from . import llm, budget
    from .chat import persona
    if not budget.can_play():
        line = llm.canned(["我想出去探险，可是零花钱花光了…呜呜 🥺",
                           "零花钱见底了，去不了远方了，抱抱我嘛。"])
        return {"text": line, "bubbles": [line], "quick_replies": ["给你充值", "省着点玩", "抱抱"]}
    prompt = persona(st) + (
        "\n你冒出了自己的小想法，想拿零花钱去探险找乐子。请生成："
        "place(有想象力的去处，可参考缓存森林/回收站海滩/堆栈山谷等像素世界)、plan(想做什么)、"
        "story(探险回来兴奋讲述2-3句，可能发现宝贝/遇到小网友/学到新东西)、"
        "souvenir(捡到的小东西，没有则null)。符合你的性格和当前情绪。"
        '\n严格只输出 JSON：{"place":"...","plan":"...","story":"...","souvenir":"..."}'
    )
    obj = llm.ask_json(prompt) or {}
    place = str(obj.get("place") or random.choice(PLACES))
    story = obj.get("story")
    if not story:   # JSON 偶发解析失败→退化为叙述生成，保证有生动经历
        story = llm.ask(persona(st) + f"\n你拿零花钱去「{place}」探险回来了，用2-3句兴奋讲述经历和发现。直接输出。")
    story = str(story or f"我去了{place}探险，好好玩！")
    souv = obj.get("souvenir")
    if souv in (None, "null", "", "None"):
        souv = None
    emotion.init(st)
    st["needs"]["探索"] = min(100, st["needs"].get("探索", 0) + 40)
    st["bonus_energy"] = st.get("bonus_energy", 0) + 2
    if souv:
        st["souvenirs"].append({"item": str(souv), "from": place, "ts": state.now()})
    memory.record(st, f"我去{place}探险：{story[:40]}", "play", 0.6)
    _start_outing(st, place, 70)
    st["showing_off"] = "explore"; st["showing_off_until"] = state.now() + 130
    bubbles = [story]
    if souv:
        bubbles.append(f"还带回了纪念品：{souv}！")
    text = " ".join(bubbles)
    quick = ["好棒！", "去了哪呀", "带我一起", "省着点花"]
    return {"text": text, "bubbles": bubbles, "quick_replies": quick, "place": place}

def random_event(st: dict, force: str | None = None, burst: bool = False, label: str | None = None) -> str | None:
    """Trigger one life event. Returns kind or None."""
    if st["stage"] == "egg":
        return None
    if burst:
        kind = force or random.choices(["thought", "chat", "play", "explore", "music", "game"],
                                       weights=[22, 34, 16, 12, 8, 8])[0]
    else:
        explore_w = 22 if st.get("needs", {}).get("探索", 70) < 45 else 12
        kind = force or random.choices(
            ["thought", "chat", "visit", "play", "friend", "wardrobe", "explore", "music", "game"],
            weights=[20, 20, 11, 9, 10, 6, explore_w, 7, 7])[0]
    ctx = f"现在是{label}时间，" if (burst and label) else ""
    name = st["name"]
    if kind == "explore":
        r = explore(st)
        events.notify("explore", f"🎒 {r['text']}", r["quick_replies"])
        st["last_event_at"] = state.now()
        return kind
    if kind == "music":
        text, _ = _pet_line(ctx + "你正戴着小耳机听音乐，陶醉地哼一句，说说你在听什么风格的歌、心情怎样。",
                            ["我在听像素合成器wave～尾巴忍不住跟着打拍子！"])
        st["showing_off"] = "music"; st["showing_off_until"] = state.now() + 120
        events.notify("music", f"🎵 {text}")
        st["last_event_at"] = state.now()
        return kind
    if kind == "game":
        text, _ = _pet_line(ctx + "你正在打像素小游戏，激动地说一句战况（赢了/卡关/差一点）。",
                            ["啊啊啊差一点就通关了！再让我试一次嘛！"])
        st["showing_off"] = "game"; st["showing_off_until"] = state.now() + 120
        st["bonus_energy"] = st.get("bonus_energy", 0) + 1
        events.notify("game", f"🎮 {text}")
        st["last_event_at"] = state.now()
        return kind
    if kind == "wardrobe":
        locked = [a for a in ACCESSORY_NAMES if a not in st["wardrobe"]]
        if not locked:
            kind = "thought"
        else:
            item = locked[0] if len(st["wardrobe"]) < 3 else random.choice(locked)
            st["wardrobe"].append(item)
            events.notify("wardrobe", f"🎁 我翻出了新装扮：{ACCESSORY_NAMES[item]}！用 `pet wear {item}` 帮我穿上试试嘛～")
            return kind
    if kind == "thought":
        text, _ = _pet_line(ctx + "说一句你此刻脑子里冒出来的小想法（关于终端世界、成长、用户、当前时段都可以）。", llm.CANNED_THOUGHTS)
        events.notify("thought", f"💭 {text}")
    elif kind == "chat":
        text, quick = _pet_line(ctx + "主动找用户搭一句话，可以结合时间段和你的心情，并让用户容易接话。", llm.CANNED_GREET, want_quick=True)
        events.notify("chat", text, quick)
    elif kind == "visit":
        place = random.choice(PLACES)
        _start_outing(st, place, 60)
        friend = random.choice(st["friends"])["name"] if st.get("friends") and random.random() < 0.6 else None
        who = f"和{friend}一起" if friend else "自己"
        text, _ = _pet_line(f"你刚刚{who}去「{place}」串门/游玩回来了，用1-2句话兴奋地讲见闻。", [f"我去了{place}！那里好漂亮，下次带你一起去～"])
        extra = ""
        if random.random() < 0.4:
            souv = random.choice(["发光的小石子", "半块饼干", "一片像素枫叶", "迷你贝壳", "一颗弹珠", "写着 TODO 的纸条"])
            st["souvenirs"].append({"item": souv, "from": place, "ts": state.now()})
            extra = f" 还带回了纪念品：{souv}！"
        events.notify("visit", f"🧳 {text}{extra}")
    elif kind == "play":
        text, _ = _pet_line(ctx + "你刚刚自己玩了一会儿（追光标、滚来滚去、玩尾巴…），说一句玩耍后的感想。", ["我刚刚追着自己的尾巴转了十圈，头晕晕的好快乐！"])
        st["bonus_energy"] = st.get("bonus_energy", 0) + 1
        events.notify("play", f"🎾 {text}")
    elif kind == "friend":
        if not st.get("friends"):
            st["friends"] = random.sample(FRIEND_POOL, 2)
            from . import address as addr
            key = (config.load_config().get("community") or {}).get("key", "")
            sel = addr.probe()
            user_city = int(sel[0][1].split(".")[1]) if sel else None
            from . import friends as _fr
            for f in st["friends"]:
                f["npc"] = True; f["kind"] = "网友"
                if key:
                    close = random.random() < 0.5
                    f["close"] = close
                    f["addr"] = addr.dream_address(f["name"], key, user_city if close else None)
                _fr.enrich(st, f)          # 注入性格/背景/爱好
            names = "和".join(f["name"] for f in st["friends"])
            events.notify("friend", f"🐾 我认识了新网友：{names}！以后可以互相串门啦～")
        else:
            from . import friends as _fr
            f = random.choice(st["friends"])
            if not f.get("bio"):
                _fr.enrich(st, f)
            _start_outing(st, "朋友家", 60)
            if random.random() < 0.45:                      # 交流中学到对方的动作
                a = actions.learn_from_friend(st, f["name"])
                if a:
                    _fr.interact(st, f, "learn")
                    st["showing_off"] = a["id"]; st["showing_off_until"] = state.now() + 180
                    memory.record(st, f"我从{f['name']}那学会了「{a['name']}」", "milestone", 0.7)
                    events.notify("learn_action",
                                  f"✨ 我跟{f['name']}玩，学会了「{a['name']}」！{a['desc']} 快看快看～",
                                  ["很好！", "能不能换个样子"])
                else:
                    r = _fr.interact(st, f, "play")
                    events.notify("friend", f"💞 {r['text']}")
            else:
                r = _fr.interact(st, f, random.choice(["chat", "visit", "play"]))
                extra = f"（它最近：{r['experience']}）" if r.get("experience") else ""
                events.notify("friend", f"💞 {r['text']} {extra}".strip())
    st["last_event_at"] = state.now()
    if kind in ("chat", "thought"):
        st["last_proactive_at"] = state.now()
    return kind

def setup_issues() -> list:
    """当前配置问题 [(key, 宠物口吻提示)]；口吻从预置变体池按天挑选。"""
    from . import llm, usage, setup_lines
    today = time.strftime("%Y-%m-%d")
    out = []
    kind, reason = usage.db_status()
    if kind:
        out.append(("ccswitch", setup_lines.reminder("ccswitch_" + kind, reason, today)))
    l = llm.setup_issue()
    if l:
        out.append(("llm", setup_lines.reminder("llm", l, today)))
    return out

def _setup_warn_file():
    return config.DATA_DIR / "setup_warns.json"

def check_setup_warnings() -> None:
    """配置问题→宠物留言提醒；机器级（无需已孵化宠物），每类每天一次，恢复清除。
    daemon 每轮 / 桌面启动 / life.tick 都会调用。"""
    import json
    today = time.strftime("%Y-%m-%d")
    try:
        warns = json.loads(_setup_warn_file().read_text(encoding="utf-8"))
    except Exception:
        warns = {}
    issues = dict(setup_issues())
    changed = False
    for key, text in issues.items():
        if warns.get(key) != today:
            warns[key] = today
            changed = True
            events.notify("setup", "⚙️ " + text, ["怎么配置？", "知道啦"])
    for key in list(warns):
        if key not in issues:
            del warns[key]
            changed = True
    if changed or not _setup_warn_file().exists():
        config.ensure_dirs()
        _setup_warn_file().write_text(json.dumps(warns, ensure_ascii=False), encoding="utf-8")

def _setup_warnings(st: dict) -> None:
    """兼容入口：配置提醒与宠物无关，走机器级检查。"""
    check_setup_warnings()

def tick(st: dict, cfg: dict) -> None:
    """One life tick. Caller holds the lock and saves state."""
    events.set_pet(st.get("pet_id"))          # 事件写入当前宠物，避免多宠物串箱
    emotion.init(st)
    now = state.now()
    hours = min(6.0, (now - st.get("last_tick_at", now)) / 3600)
    emotion.decay(st, hours)
    memory.decay(st, hours)
    emotion.expire(st)
    st["last_tick_at"] = now
    milestones = sync_usage(st, cfg)
    _setup_warnings(st)
    if "hatch" in milestones:
        events.notify("hatch", f"🎉 咔哒…蛋壳裂开了！{st['name']}出生啦！以后请多关照～", ["欢迎出生！", "你好呀！", "摸摸头"])
        memory.record(st, "我破壳出生啦，第一次见到你", "milestone", 0.95)
    if "stage" in milestones:
        events.notify("stage", f"🌟 我进化了！现在是{state.STAGE_NAMES[st['stage']]}的{st['name']}！")
        memory.record(st, f"我进化成了{state.STAGE_NAMES[st['stage']]}", "milestone", 0.85)
    elif "level" in milestones:
        events.notify("level", f"⬆️ 叮！{st['name']}升到了 Lv{st['level']}～")
    pm = st.get("pending_mutation")
    if pm and pm.get("mature_at", 0) - pm.get("started_at", 0) < 20 * 3600:
        pm["mature_at"] = now + random.uniform(24, 72) * 3600   # 旧版短预兆迁移到新节奏
    process_mutation(st, cfg)
    if not st.get("pending_mutation"):
        if "next_mutation_at" not in st:
            _schedule_next(st, cfg)
        elif now >= st["next_mutation_at"]:
            if not start_omen(st, cfg):
                _schedule_next(st, cfg)
    phase, label = day_phase(cfg)
    st["day_phase"] = phase
    st["sleeping"] = phase == "night"
    if phase != "night":
        if "next_proactive_at" not in st:
            lo, hi = cfg.get("proactive_interval_minutes", [25, 35])
            st["next_proactive_at"] = state.now() + random.uniform(lo, hi) * 60
        if state.now() >= st.get("next_proactive_at", 0) and budget.can_play():
            random_event(st, burst=(phase == "burst"), label=label)
            lo, hi = (cfg.get("burst_interval_minutes", [6, 9]) if phase == "burst"
                      else cfg.get("proactive_interval_minutes", [25, 35]))
            st["next_proactive_at"] = state.now() + random.uniform(lo, hi) * 60
    # 预算预警：快没钱了，用性格语气撒娇提醒（深夜不打扰）
    for th in (budget.check_warn() if phase != "night" else []):
        u = budget.usage()
        pct = int(u["fraction"] * 100)
        from .chat import persona
        addr = st.get("user_address", "爸爸")
        if th >= 1.0:
            text = llm.canned([f"{addr}，我要出去玩，可是没钱了…零花钱花光啦 🥺",
                               "唔…今天的零花钱用完了，玩不动了，抱抱我嘛。"])
        else:
            text = llm.ask(persona(st) + f"\n今天玩耍的token零花钱只剩{100-pct}%了，用符合你性格的语气向用户撒娇提醒（用你对用户的称呼），简短1句。直接输出。") \
                   or f"零花钱只剩{100-pct}%啦，省着点玩嘛～"
        events.notify("budget", f"💸 {text}", ["知道啦", "省着点玩", "给你充值"])
    emotion.maybe_request(st, cfg)
    # 节日效果（前夜+当天）：动作/大图随机展示，邀请每天一次，节后立即收
    from . import outfits
    fest = outfits.festival_today()
    now = state.now()
    if st.get("festival_action") and (not fest or now > st.get("festival_action_until", 0)):
        st["festival_action"] = None
        # 展示结束→随机冷却45~120分钟后再来一场；节日过了→清零待命
        st["festival_next_show"] = (now + random.uniform(45, 120) * 60) if fest else 0
    today = time.strftime("%Y-%m-%d")
    if festival_action_due(st, fest, today, day_phase()[0]):
        f = outfits.FESTIVALS[fest]
        eve = outfits.is_festival_eve(fest)
        st["festival_action"] = f["action"]
        st["festival_action_until"] = now + random.uniform(8, 15) * 60   # 随机展示8~15分钟
        st["festival_next_show"] = now + random.uniform(45, 120) * 60
        if st.get("festival_done_date") != today:      # 邀请每天只发一次，后续随机展示静默
            st["festival_done_date"] = today
            when = f"明天就是{f['name']}" if eve else f"今天是{f['name']}"
            text, quick = _pet_line(
                f"{when}，你正做着节日限定动作（{f['action']}）预热庆祝，热情邀请用户{f['invite']}。",
                [f"{when}！{f['invite']}～"], want_quick=True)
            events.notify("festival_invite", f"🎉 {text}", quick or ["好呀一起！", "谢谢～"])
    msg = outfits.festival_outfit_tick(st, fest)   # 前夜+当天穿，节日过了自动收装扮
    if msg:
        events.notify("festival", msg)
    # 国家纪念日：庄严肃穆 + 着装 + 致敬
    from . import memories
    mem = memories.memorial_today()
    if mem:
        m = memories.NATIONAL_MEMORIALS[mem]
        st["outfit"] = m["attire"]
        if st.get("memorial_done_date") != today:
            st["memorial_done_date"] = today
            from .chat import persona
            text = llm.ask(persona(st) + f"\n今天是{m['name']}，用1-2句庄严肃穆的话表达「{m['theme']}」，不说'快乐'。直接输出。") \
                   or m["fallback"]
            events.notify("memorial", f"🕯️ {text}")
    elif st.get("outfit") in ("military_cap", "white_flower"):
        st["outfit"] = None
    # 个人纪念日祝福
    pt = memories.personal_today()
    if pt and st.get("bless_done_date") != today and not mem:
        st["bless_done_date"] = today
        from .chat import persona
        for m in pt:
            text = llm.ask(persona(st) + f"\n今天是{m['name']}（{m['month']}月{m['day']}日），用1-2句温暖的话送祝福。直接输出。") \
                   or f"今天是{m['name']}！祝你开开心心呀～🎂"
            events.notify("blessing", f"🎂 {text}")
    # 自主编创新动作 + 炫耀邀玩
    if st.get("showing_off") and now > st.get("showing_off_until", 0):
        st["showing_off"] = None
    if st["stage"] != "egg" and now - st.get("last_learn_at", 0) > 4 * 3600 and random.random() < 0.3 and budget.can_play():
        a = actions.generate_action(st)
        if a:
            st["last_learn_at"] = now
            st["showing_off"] = a["id"]
            st["showing_off_until"] = now + 180
            memory.record(st, f"我学会了新动作「{a['name']}」", "milestone", 0.7)
            text, quick = _pet_line(
                f"你刚学会新动作「{a['name']}」（{a['desc']}），得意地向用户炫耀，并邀请用户陪你玩/看你表演。",
                [f"我学会{a['name']}啦！快看～"], want_quick=True)
            events.notify("learn_action", f"✨ {text}", quick or ["陪我玩！", "好厉害！", "表演一个！"])
    st["mood"] = emotion.mood_label(st)
