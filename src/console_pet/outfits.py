"""节日装扮：以"提示词 + 穿戴规则"保存，适配不同宠物，防穿模/尺寸不合。

每个装扮 = prompt(可移植描述) + rules(锚点/缩放/层级/避让) + draw(参数化绘制原语)。
rules 保证装扮相对宠物体型定位与缩放，避开脸/眼，按正确层级绘制。
"""
from __future__ import annotations
import json
from . import config

# 支持的绘制原语（LLM 生成时只能从中选）
DRAW_PRIMITIVES = ["santa_hat", "antlers", "beanie", "scarf", "holding_bowl",
                   "holding_gift", "aura_snow", "aura_steam", "cape", "glasses",
                   "military_cap", "white_flower", "holding_redpacket", "holding_zongzi",
                   "pumpkin_hat", "witch_hat", "party_hat", "aura_hearts", "sachet"]
ANCHORS = ["head", "neck", "back", "hand", "around", "face"]

# 内置节日装扮（prompt 形式，兼容任意宠物）
BASE_OUTFITS = [
    {"id": "dz_tangyuan", "name": "冬至汤圆", "festival": "dongzhi",
     "prompt": "一碗冒着热气的白汤圆，捧在爪子前，碗沿搭在身前下方，不挡住脸",
     "rules": {"anchor": "hand", "scale": 0.5, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "holding_bowl"},
    {"id": "dz_scarf", "name": "冬至暖围巾", "festival": "dongzhi",
     "prompt": "一条暖橘色针织围巾绕在脖子，尾端垂在身侧，位于脸下方",
     "rules": {"anchor": "neck", "scale": 0.8, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "scarf", "color": "#ff9e6d"},
    {"id": "xmas_hat", "name": "圣诞帽", "festival": "christmas",
     "prompt": "红色圣诞帽，白色绒边，顶端白绒球，戴在头顶，大小适配头部，不遮眼",
     "rules": {"anchor": "head", "scale": 0.7, "layer": "over", "avoid": ["eyes"]},
     "draw": "santa_hat"},
    {"id": "xmas_antlers", "name": "驯鹿角", "festival": "christmas",
     "prompt": "一对棕色驯鹿角从头顶两侧伸出，向上分叉，不遮挡脸",
     "rules": {"anchor": "head", "scale": 0.8, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "antlers"},
    {"id": "xmas_scarf", "name": "圣诞红围巾", "festival": "christmas",
     "prompt": "红白条纹围巾绕脖，尾端垂下，位于脸下方",
     "rules": {"anchor": "neck", "scale": 0.8, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "scarf", "color": "#e63946"},
    {"id": "xmas_gift", "name": "圣诞礼物", "festival": "christmas",
     "prompt": "一个系蝴蝶结的小礼物盒捧在身侧下方，不挡脸",
     "rules": {"anchor": "hand", "scale": 0.5, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "holding_gift"},
    {"id": "military_cap", "name": "军帽", "festival": "memorial",
     "prompt": "一顶军绿色军帽，帽檐端正，帽徽红星，戴在头顶，庄重肃穆，不遮眼",
     "rules": {"anchor": "head", "scale": 0.7, "layer": "over", "avoid": ["eyes"]},
     "draw": "military_cap"},
    {"id": "white_flower", "name": "素菊白花", "festival": "memorial",
     "prompt": "一朵素白菊花佩在胸前，花茎向下，庄严肃穆，用于哀悼纪念",
     "rules": {"anchor": "hand", "scale": 0.6, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "white_flower"},
    {"id": "xmas_snow", "name": "圣诞飘雪", "festival": "christmas",
     "prompt": "身边飘落几片小雪花，环绕但不遮挡身体",
     "rules": {"anchor": "around", "scale": 0.6, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "aura_snow"},
    {"id": "sf_redhat", "name": "新年红帽", "festival": "spring_festival",
     "prompt": "一顶喜庆红色绒线帽戴在头顶，顶端白绒球，贴合头部不遮眼",
     "rules": {"anchor": "head", "scale": 0.7, "layer": "over", "avoid": ["eyes"]},
     "draw": "beanie", "color": "#e63946"},
    {"id": "sf_scarf", "name": "新春红围巾", "festival": "spring_festival",
     "prompt": "大红色围巾绕脖，尾端垂在身侧，位于脸下方",
     "rules": {"anchor": "neck", "scale": 0.8, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "scarf", "color": "#e63946"},
    {"id": "sf_redpacket", "name": "捧红包", "festival": "spring_festival",
     "prompt": "一个金色福字红包捧在爪子前，位于身前下方不挡脸",
     "rules": {"anchor": "hand", "scale": 0.6, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "holding_redpacket"},
    {"id": "db_zongzi", "name": "捧粽子", "festival": "dragon_boat",
     "prompt": "一只竹叶包裹的三角粽捧在爪前，金黄丝线缠绕，不挡脸",
     "rules": {"anchor": "hand", "scale": 0.6, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "holding_zongzi"},
    {"id": "db_sachet", "name": "端午香囊", "festival": "dragon_boat",
     "prompt": "一个红色绣花小香囊佩在胸前，下垂金色流苏，庄重可爱",
     "rules": {"anchor": "hand", "scale": 0.6, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "sachet"},
    {"id": "hw_pumpkin", "name": "南瓜帽", "festival": "halloween",
     "prompt": "一顶橙色南瓜造型帽戴在头顶，刻着三角眼笑脸，不遮眼",
     "rules": {"anchor": "head", "scale": 0.7, "layer": "over", "avoid": ["eyes"]},
     "draw": "pumpkin_hat"},
    {"id": "hw_witch", "name": "巫师帽", "festival": "halloween",
     "prompt": "一顶紫色尖顶巫师帽，帽檐宽，金色帽带，微微歪戴不遮眼",
     "rules": {"anchor": "head", "scale": 0.7, "layer": "over", "avoid": ["eyes"]},
     "draw": "witch_hat"},
    {"id": "vd_hearts", "name": "爱心光环", "festival": "valentine",
     "prompt": "身边飘着粉红小爱心，环绕但不遮挡身体",
     "rules": {"anchor": "around", "scale": 0.6, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "aura_hearts"},
    {"id": "qx_hearts", "name": "七夕星河爱心", "festival": "qixi",
     "prompt": "身边飘着粉红小爱心，环绕但不遮挡身体",
     "rules": {"anchor": "around", "scale": 0.6, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "aura_hearts"},
    {"id": "nd_scarf", "name": "国庆红领巾", "festival": "national_day",
     "prompt": "鲜红色围巾绕脖，尾端垂下，位于脸下方",
     "rules": {"anchor": "neck", "scale": 0.8, "layer": "over", "avoid": ["eyes", "mouth"]},
     "draw": "scarf", "color": "#e63946"},
    {"id": "ny_partyhat", "name": "元旦派对帽", "festival": "new_year",
     "prompt": "一顶粉蓝条纹尖顶派对帽，顶端金色绒球，戴在头顶不遮眼",
     "rules": {"anchor": "head", "scale": 0.7, "layer": "over", "avoid": ["eyes"]},
     "draw": "party_hat"},
]

FESTIVALS = {
    # dates=正式节日（农历节日取近似候选日）；前一天自动视为"前夜预热"，节日过后效果/装扮自动取消
    "dongzhi": {"name": "冬至", "dates": [(12, 21), (12, 22)],
                "greeting": "冬至大如年～记得吃汤圆/饺子，团团圆圆！",
                "action": "dumpling", "invite": "一起趁热吃饺子/汤圆呀"},
    "christmas": {"name": "圣诞节", "dates": [(12, 25)],
                  "greeting": "圣诞快乐！🎄 要不要戴上圣诞帽呀～",
                  "action": "xmas_tree", "invite": "一起装饰圣诞树好不好"},
    "zhongqiu": {"name": "中秋节", "dates": [(9, 15), (9, 16), (9, 17)],
                 "greeting": "中秋快乐～月圆人团圆！",
                 "action": "mooncake", "invite": "一起吃月饼赏月吧"},
    "yuanxiao": {"name": "元宵节", "dates": [(1, 15), (2, 15)],
                 "greeting": "元宵快乐～提灯笼吃汤圆！",
                 "action": "lantern", "invite": "一起提灯笼逛灯会呀"},
    "spring_festival": {"name": "春节", "dates": [(2, 16), (2, 17), (2, 18), (2, 19), (2, 20)],
                 "greeting": "新年快乐！🧨 恭喜发财，红包拿来～",
                 "action": "firecracker", "invite": "一起放鞭炮迎新年呀"},
    "dragon_boat": {"name": "端午节", "dates": [(6, 19), (6, 20), (6, 21)],
                 "greeting": "端午安康～吃粽子赛龙舟！",
                 "action": "zongzi", "invite": "一起吃粽子好不好"},
    "national_day": {"name": "国庆节", "dates": [(10, 1), (10, 2), (10, 3)],
                 "greeting": "国庆快乐！🇨🇳 普天同庆～",
                 "action": "flag", "invite": "一起举红旗庆祝吧"},
    "new_year": {"name": "元旦", "dates": [(1, 1)],
                 "greeting": "元旦快乐！🎆 新的一年一起加油～",
                 "action": "fireworks", "invite": "一起看烟花跨年呀"},
    "halloween": {"name": "万圣节", "dates": [(10, 31)],
                 "greeting": "万圣节快乐！🎃 不给糖就捣蛋～",
                 "action": "pumpkin", "invite": "一起刻南瓜灯好不好"},
    "valentine": {"name": "情人节", "dates": [(2, 14)],
                 "greeting": "情人节快乐～💕 今天也要甜甜的",
                 "action": "hearts", "invite": "送你小心心"},
    "qixi": {"name": "七夕节", "dates": [(8, 19), (8, 20)],
                 "greeting": "七夕快乐～🌌 鹊桥相会，星河滚烫",
                 "action": "hearts", "invite": "一起看星星吧"},
}

def _extras_file():
    return config.DATA_DIR / "outfits.json"

def get_outfits() -> dict:
    merged = {o["id"]: o for o in BASE_OUTFITS}
    f = _extras_file()
    if f.exists():
        try:
            for o in json.loads(f.read_text(encoding="utf-8")):
                if o.get("id") and o.get("draw") in DRAW_PRIMITIVES:
                    merged[o["id"]] = o
        except Exception:
            pass
    return merged

def festival_outfit_tick(st: dict, fest: str | None, eve: bool | None = None) -> str | None:
    """节日装扮穿/脱：前夜+当天自动穿上；节日结束自动收进衣柜（只收自动穿的，手动换的不碰）。
    返回要通知用户的话，无变化返回None。eve=None 时按真实日期判断前夜。"""
    if fest and st.get("outfit_festival") != fest:
        cand = [oid for oid, o in get_outfits().items() if o.get("festival") == fest]
        if cand:
            st["outfit"] = cand[0]
            st["outfit_festival"] = fest
            if eve is None:
                eve = is_festival_eve(fest)
            when = f"明天就是{FESTIVALS[fest]['name']}啦" if eve else f"今天是{FESTIVALS[fest]['name']}"
            return (f"🎀 {when}！{FESTIVALS[fest]['greeting']} "
                    f"我穿上了「{get_outfits()[cand[0]]['name']}」～")
    of = st.get("outfit_festival")
    if of and of != fest:                      # 节日过了（或换了节日）
        o = get_outfits().get(st.get("outfit")) or {}
        if o.get("festival") == of:            # 还穿着那件节日装扮→收起来
            name = o.get("name", "节日装扮")
            st["outfit"] = None
            st["outfit_festival"] = None
            fname = FESTIVALS.get(of, {}).get("name", "节日")
            return f"🎀 {fname}过完啦，我把「{name}」收进衣柜了，平时就轻清爽爽的～"
        st["outfit_festival"] = None           # 已被手动换掉→只清标记
    return None

def festival_today(today=None):
    """今天活跃的节日：正式节日当天优先，其次是前夜（明天是节日→今天预热）。
    today 可注入 datetime.date 便于测试；跨年由日期加法自然处理。"""
    from datetime import date, timedelta
    today = today or date.today()
    md = (today.month, today.day)
    for fid, f in FESTIVALS.items():          # 当天优先（避免撞上别的节日前夜）
        if md in f["dates"]:
            return fid
    tm = today + timedelta(days=1)
    nmd = (tm.month, tm.day)
    for fid, f in FESTIVALS.items():          # 前夜预热
        if nmd in f["dates"]:
            return fid
    return None

def is_festival_eve(fid: str, today=None) -> bool:
    """今天是否是该节日的前夜（明天是节日且今天不是节日本身）。"""
    from datetime import date, timedelta
    today = today or date.today()
    f = FESTIVALS.get(fid)
    if not f:
        return False
    tm = today + timedelta(days=1)
    return (today.month, today.day) not in f["dates"] and (tm.month, tm.day) in f["dates"]

def validate_rules(o: dict) -> bool:
    r = o.get("rules", {})
    return (o.get("draw") in DRAW_PRIMITIVES and r.get("anchor") in ANCHORS
            and 0.3 <= float(r.get("scale", 0.6)) <= 1.0)

def generate_outfits(festival: str, n: int = 3) -> list[dict]:
    """LLM 为某节日生成装扮（prompt+rules+draw，限定原语，校验防穿模）。"""
    from . import llm
    fname = FESTIVALS.get(festival, {}).get("name", festival)
    prim = ", ".join(DRAW_PRIMITIVES)
    prompt = (
        f"为像素宠物设计「{fname}」节日装扮。每个装扮用一句提示词(prompt)描述外观，"
        "并给出穿戴规则(rules)以防穿模/尺寸不合：anchor(head/neck/back/hand/around/face)、"
        "scale(0.3~1.0相对体型)、avoid(避开eyes/mouth)。"
        f"draw 必须从这些原语选：{prim}。装扮要适配不同体型宠物，不遮脸。\\n"
        f"生成{n}个。严格只输出 JSON 数组："
        '[{"id":"英文id","name":"中文名","festival":"' + festival + '","prompt":"描述",'
        '"rules":{"anchor":"head","scale":0.7,"avoid":["eyes"]},"draw":"santa_hat"}]'
    )
    text = llm.ask(prompt) or ""
    import re
    m = re.search(r"\[.*\]", text, re.S)
    try:
        items = json.loads(m.group(0)) if m else []
    except Exception:
        items = []
    f = _extras_file()
    existing = []
    if f.exists():
        try:
            existing = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    seen = {o["id"] for o in existing} | {o["id"] for o in BASE_OUTFITS}
    out = []
    for it in items or []:
        if not it.get("id") or it["id"] in seen or not validate_rules(it):
            continue
        it.setdefault("name", it["id"]); it.setdefault("festival", festival)
        existing.append(it); out.append(it); seen.add(it["id"])
    if out:
        config.ensure_dirs()
        f.write_text(json.dumps(existing, ensure_ascii=False, indent=1), encoding="utf-8")
    return out
