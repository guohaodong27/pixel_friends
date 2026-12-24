"""虚拟朋友：有性格、背景、经历和互动历史，不只是名字。"""
from __future__ import annotations
import random, time
from . import state, llm

# 每个物种的性格底色与背景（LLM 失败时的兜底，保证有深度）
FRIEND_LORE = {
    "字节鼠": {"personality": {"好奇": 0.8, "活泼": 0.7, "胆小": 0.4},
               "bio": "住在缓存洞里，收集掉落的字节当粮食，梦想攒够一整个 GB。",
               "interests": ["收集亮晶晶的字节", "打洞", "囤粮"]},
    "像素喵": {"personality": {"独立": 0.7, "温柔": 0.5, "慵懒": 0.8},
               "bio": "在终端里出生，喜欢趴在温暖的进程上晒太阳，尾巴扫过会留下像素涟漪。",
               "interests": ["晒太阳", "追光标", "梳理像素毛"]},
    "缓存龟": {"personality": {"沉稳": 0.9, "温柔": 0.7, "慢热": 0.6},
               "bio": "背壳刻着 LRU，记得每一个被遗忘的数据，慢慢爬过日志湖。",
               "interests": ["回忆旧数据", "慢爬", "看湖"]},
    "泡芙鸟": {"personality": {"活泼": 0.9, "黏人": 0.7, "乐观": 0.8},
               "bio": "圆滚滚飞不高，叫声像奶油泡泡，总在彩虹管道边唱歌。",
               "interests": ["唱歌", "收集羽毛", "蹦蹦跳"]},
    "补丁熊": {"personality": {"温柔": 0.9, "害羞": 0.6, "可靠": 0.8},
               "bio": "身上每块补丁都是一次被修复的故事，会给朋友缝补心情。",
               "interests": ["缝补丁", "拥抱", "听故事"]},
}
DEFAULT_LORE = {"personality": {"温柔": 0.6, "好奇": 0.6}, "bio": "住在像素世界角落的小伙伴。",
                "interests": ["散步", "发呆"]}


def _lore(f: dict) -> dict:
    return FRIEND_LORE.get(f["name"], DEFAULT_LORE)


def enrich(st: dict, f: dict) -> None:
    """给朋友注入性格/背景/爱好（LLM 生成独特设定，失败用物种兜底）。"""
    base = _lore(f)
    f.setdefault("personality", dict(base["personality"]))
    f.setdefault("interests", list(base["interests"]))
    f.setdefault("relationship", 30)
    f.setdefault("history", [])
    f.setdefault("experiences", [])
    f.setdefault("mood", "平静")
    f.setdefault("met_at", state.now())
    if f.get("bio"):
        return
    prompt = (
        f"为像素世界的虚拟宠物朋友设计设定。名字：{f['name']}，物种：{f['species']}。"
        f"参考底色：{base['bio']}。请生成它独特的背景故事(bio，1-2句，有经历感)、"
        f"3个爱好(interests)、当前心情(mood)。要可爱、有性格、像真实存在的小伙伴。"
        '\n严格只输出 JSON：{"bio":"...","interests":["..."],"mood":"..."}'
    )
    obj = llm.ask_json(prompt) or {}
    f["bio"] = str(obj.get("bio") or base["bio"])
    if obj.get("interests"):
        f["interests"] = [str(x) for x in obj["interests"]][:3]
    f["mood"] = str(obj.get("mood") or "平静")


def persona(f: dict) -> str:
    pers = "、".join(f"{k}{v:.1f}" for k, v in f.get("personality", {}).items())
    interests = "、".join(f.get("interests", []))
    return (
        f"你是像素世界的虚拟宠物「{f['name']}」（{f['species']}）。背景：{f.get('bio','')}。"
        f"性格：{pers}。爱好：{interests}。当前心情：{f.get('mood','平静')}。"
        f"你和用户的宠物是网友，说话符合你的性格，可爱简短，像真实的小伙伴。"
    )


def get(st: dict, name: str) -> dict | None:
    return next((f for f in st.get("friends", []) if f["name"] == name), None)


def interact(st: dict, f: dict, kind: str = "chat") -> dict:
    """与朋友互动：记录历史、提升亲密度、生成符合性格的回应与它的经历。"""
    f.setdefault("history", [])
    f.setdefault("experiences", [])
    f["relationship"] = min(100, f.get("relationship", 30) + random.randint(3, 8))
    f["last_interact"] = state.now()
    task = {
        "chat": "你和朋友的宠物刚聊完天，用1-2句符合你性格的话回应，并分享一件你最近的小经历。",
        "visit": "朋友的宠物来你家串门，你开心地招待，用1-2句符合性格的话欢迎并分享你的爱好。",
        "play": "你和朋友的宠物一起玩耍，用1-2句符合性格的话描述你们玩了什么、你的感受。",
        "learn": "你教了朋友的宠物一个你的拿手本领，用1-2句符合性格的话讲解并鼓励它。",
    }.get(kind, "你和朋友的宠物互动，用1-2句符合性格的话回应。")
    prompt = persona(f) + f"\n任务：{task}\n严格只输出 JSON：{{\"text\":\"...\",\"experience\":\"它提到的一件自己的小经历\"}}"
    obj = llm.ask_json(prompt) or {}
    text = str(obj.get("text") or f"{f['name']}开心地和你待了一会儿。")
    exp = obj.get("experience")
    if exp:
        f["experiences"].append({"ts": state.now(), "note": str(exp)})
        f["experiences"] = f["experiences"][-20:]
    f["history"].append({"ts": state.now(), "kind": kind, "note": text[:60]})
    f["history"] = f["history"][-30:]
    return {"text": text, "experience": exp, "relationship": f["relationship"]}


def summary(f: dict) -> str:
    pers = "、".join(f.get("personality", {}).keys())
    return (f"{f['name']}（{f['species']}）｜性格:{pers}｜亲密度:{f.get('relationship',0)}\n"
            f"  背景：{f.get('bio','')}\n"
            f"  爱好：{'、'.join(f.get('interests',[]))}｜心情:{f.get('mood','')}\n"
            f"  互动{len(f.get('history',[]))}次｜经历{len(f.get('experiences',[]))}件")
