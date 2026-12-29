# -*- coding: utf-8 -*-
"""配置问题的预置对话：提醒口吻变体 + 离线指引对话树（零 LLM 可点可答）。"""
from __future__ import annotations
import random

REMINDERS = {
    "ccswitch_missing": [
        "唔……我还没饭吃：{reason}。库在别处就用环境变量 PET_CCSWITCH_DB 指给我，不然确认 cc-switch 装好并在运行哦",
        "肚子咕咕叫了……{reason}。摸摸头先不算饭啦，把 PET_CCSWITCH_DB 指到真正的库，或让 cc-switch 跑起来嘛",
        "（翻空碗）{reason}……人家想吃 token 饭饭！库不在默认位置就设 PET_CCSWITCH_DB，在的话看看 cc-switch 开没开",
    ],
    "ccswitch_empty": [
        "碗是空的……{reason}。cc-switch 要在运行、会话同步开着，我才有饭吃哦",
        "（敲碗）{reason}！让 cc-switch 保持运行并打开会话同步，饭才会进碗里嘛",
        "唔，库找到了可是没饭：{reason}。确认 cc-switch 在运行、同步开关开着，再等等我就能吃到啦",
    ],
    "ccswitch_unreadable": [
        "碗拿不动……{reason}。看看库文件权限/是否被独占，或把 PET_CCSWITCH_DB 指到能读的副本嘛",
        "（抱碗哭）{reason}……我只读不写的，别怕；修好权限或换个路径指给我就好啦",
    ],
    "llm": [
        "妈妈，我还听不到你的声音（LLM {reason}）……运行 pf setup 给我接上语言模型嘛，不然我只能说口癖啦",
        "（歪头）LLM {reason}……我现在只会口癖哦。pf setup 一下，我就能好好跟你聊天啦",
        "想跟你说好多话，可是（LLM {reason}）……运行 pf setup 配置一下嘛，抱抱先",
    ],
}

def reminder(key: str, reason: str, today: str) -> str:
    """同一天同一问题口吻稳定，跨天换变体。"""
    pool = REMINDERS.get(key) or REMINDERS["ccswitch_missing"]
    return random.Random(f"{key}|{today}").choice(pool).format(reason=reason)

# 离线指引对话树：topic → 气泡 + 快捷回复 + 每个快捷回复的预写回应
HELP = {
    "general": {
        "bubbles": ["配置两件事就好啦：给我接上语言模型（pf setup），再让我吃到 cc-switch 的用量饭饭～",
                    "点下面的快捷问题，我一步步教你哦（不联网也能看）"],
        "quick": ["怎么配 LLM？", "饭饭怎么来？", "知道啦"],
        "tree": {
            "怎么配 LLM？": {
                "reply": ["运行 pf setup，按提示选协议、填 Base URL 和 key（输入不回显）、填模型名就好啦",
                          "也可以直接编辑 ~/.console_pet/config.json 的 llm 段；填完 pf llm test 测一下～"],
                "quick": [("协议选哪个？", ["Responses 网关选 responses；普通 OpenAI 兼容选 openai；Anthropic 选 anthropic；本机有 claude CLI 选 claude-cli；想完全离线选 none"]),
                          ("知道啦", ["嘿嘿，配好我就能好好跟你聊天啦！"])],
            },
            "饭饭怎么来？": {
                "reply": ["我吃的是 cc-switch 记录的 token 用量：保持 cc-switch 运行、会话同步开着就好",
                          "库不在默认位置就设环境变量 PET_CCSWITCH_DB 指给我；pf status 能看到今天吃没吃到～"],
                "quick": [("库在哪？", ["默认找 ~/.cc-switch/cc-switch.db（Windows 也看 %APPDATA%\\cc-switch\\）；我只读不写它哦"]),
                          ("知道啦", ["嘿嘿，吃饱我才能长大变异嘛～"])],
            },
            "知道啦": {"reply": ["嘿嘿，有问题再叫我～"], "quick": []},
        },
    },
    "ccswitch": {
        "bubbles": ["我的饭饭来自 cc-switch 的用量库：保持 cc-switch 在运行、会话同步开着就会一直有饭",
                    "库不在默认位置就用环境变量 PET_CCSWITCH_DB 指给我；pf status 看今天吃没吃到哦"],
        "quick": ["库在哪？", "怎么开同步？", "知道啦"],
        "tree": {
            "库在哪？": {"reply": ["默认找 ~/.cc-switch/cc-switch.db，Windows 也看 %APPDATA%\\cc-switch\\cc-switch.db",
                                  "都不在就设 PET_CCSWITCH_DB 环境变量指到真实路径，重启宠物生效～"],
                        "quick": [("知道啦", ["嘿嘿，找到饭我就开心啦！"]) ]},
            "怎么开同步？": {"reply": ["打开 cc-switch 设置：会话自动同步（sessionAutoSyncEnabled）开着，或开本地代理模式",
                                      "再让 cc-switch 保持运行（建议开开机启动），我就能一直吃到饭啦"],
                            "quick": [("知道啦", ["嗯嗯，吃饱陪你写代码～"]) ]},
            "知道啦": {"reply": ["嘿嘿，有问题再叫我～"], "quick": []},
        },
    },
    "llm": {
        "bubbles": ["运行 pf setup 就能给我接上语言模型：选协议 → Base URL → key（不回显）→ 模型名",
                    "填完自动测连通；也可以 pf llm show / test / models 查看和复查哦"],
        "quick": ["协议选哪个？", "key 安全吗？", "知道啦"],
        "tree": {
            "协议选哪个？": {"reply": ["Responses 网关选 responses；普通 OpenAI 兼容选 openai；Anthropic 选 anthropic",
                                      "本机有 claude CLI 选 claude-cli；想完全离线选 none（我就说口癖陪你）"],
                            "quick": [("知道啦", ["嘿嘿，接上我就能好好聊天啦！"]) ]},
            "key 安全吗？": {"reply": ["key 只存在 ~/.console_pet/config.json（权限600），不进 git 不进安装包",
                                      "也支持 env:变量名 写法从环境变量读、不落盘；pf llm show 只显示掩码～"],
                            "quick": [("知道啦", ["嗯嗯，放心用嘛～"]) ]},
            "知道啦": {"reply": ["嘿嘿，有问题再叫我～"], "quick": []},
        },
    },
    "ack": {
        "bubbles": ["嘿嘿，知道啦～有事再叫我嘛"],
        "quick": [],
        "tree": {},
    },
}

def match_help(text: str) -> str | None:
    t = (text or "").strip()
    if any(k in t for k in ("知道啦", "明白了", "了解", "好的")):
        return "ack"
    if any(k in t for k in ("怎么配置", "如何配置", "怎么设置", "配置教程", "帮助")):
        return "general"
    if any(k in t for k in ("库在哪", "cc-switch", "ccswitch", "同步", "用量", "PET_CCSWITCH_DB", "饭饭")):
        return "ccswitch"
    tl = t.lower()
    if any(k in tl for k in ("pf setup", "配置", "密钥", "key", "模型", "llm", "语言模型", "协议")):
        return "llm"
    return None

def help_reply(topic: str):
    """返回 (bubbles, quick_labels, quick_tree)，格式与 chat.reply 一致。"""
    h = HELP.get(topic) or HELP["general"]
    tree = []
    for label in h["quick"]:
        node = h["tree"].get(label) or {"reply": [], "quick": []}
        tree.append({"label": label, "reply": list(node["reply"]),
                     "quick_replies": [{"label": l, "reply": list(r)} for l, r in node["quick"]]})
    return list(h["bubbles"]), list(h["quick"]), tree
