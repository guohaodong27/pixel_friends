"""领养中心店员 NPC：通过对话/照片帮用户领养宠物。"""
from __future__ import annotations
from . import llm

CLERK_NAME = "小领"
PERSONA = (
    "你是「领养中心」的店员小领，热情、可爱、有点俏皮。"
    "你的工作是帮来访者领养一只像素小宠物：通过他们的描述或照片，了解他们想要什么样的小伙伴。"
    "你会自然地追问细节（毛色、耳朵、眼睛、尾巴、性格），给出建议，语气亲切。"
    "你不直接生成图像（系统会生成），你负责沟通和确认。说话简短1~2句，中文，偶尔颜文字。"
)
GREET_FALLBACK = "欢迎来到领养中心！我是店员小领～想要什么样的小伙伴呀？描述一下，或者给我看张照片都行 (・ω・)ノ"
REPLY_FALLBACK = ["嗯嗯，我记下来啦～还有别的想法吗？", "听起来好可爱！毛色或耳朵有什么偏好吗？", "好主意！要不要再说说它的性格？"]

def greet() -> str:
    return llm.ask(PERSONA + "\n任务：说一句欢迎来访者来到领养中心的话，并问他们想要什么样的宠物（可描述或给照片）。直接输出。") \
           or GREET_FALLBACK

def reply(history: list, user_text: str, has_photo: bool) -> str:
    hist = "\n".join(f"{'来访者' if w=='user' else '小领'}：{t}" for w, t in history[-8:])
    prompt = (PERSONA + "\n对话记录：\n" + (hist or "（刚开始）") +
              f"\n来访者现在说：{user_text}\n" + ("（已收到一张照片，可据此讨论外观）" if has_photo else "") +
              "\n用1~2句回应，自然引导补充描述或确认领养。直接输出。")
    return llm.ask(prompt) or llm.canned(REPLY_FALLBACK)
