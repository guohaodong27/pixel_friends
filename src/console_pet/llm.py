"""LLM 后端：responses(OpenAI Responses API) / openai(chat) / anthropic / claude-cli / none。

任何后端失败都静默降级到内置口癖，宠物不会"死"。key 永不进日志。
"""
from __future__ import annotations
import json, os, random, re, shutil, subprocess, urllib.request, urllib.error
from . import config


def _llm_cfg() -> dict:
    cfg = config.load_config()
    nested = cfg.get("llm")
    if isinstance(nested, dict) and nested.get("protocol"):
        return nested
    # 兼容旧扁平配置
    return {"protocol": cfg.get("llm_backend", "claude"),
            "model": cfg.get("claude_model", "haiku"),
            "timeout": cfg.get("llm_timeout", 90),
            "base_url": "", "api_key": "", "vision": True}


def setup_issue() -> str | None:
    """LLM 未配置/不可用的原因；已配置或主动离线(none)返回 None。"""
    c = _llm_cfg()
    proto = c.get("protocol") or "claude-cli"
    if proto == "none":
        return None                      # 主动离线，不打扰
    if proto in ("claude-cli", "claude"):
        import shutil
        return None if shutil.which("claude") else "找不到本地 claude CLI"
    if not (c.get("base_url") or "").strip():
        return "未填 base_url"
    if not _resolve_key(c.get("api_key") or "").strip():
        return "未填 api_key"
    if not (c.get("model") or "").strip():
        return "未填 model"
    return None

def _resolve_key(k: str) -> str:
    if isinstance(k, str) and k.startswith("env:"):
        return os.environ.get(k[4:], "")
    return k or ""


def available() -> bool:
    c = _llm_cfg(); p = c.get("protocol")
    if p in ("responses", "openai", "anthropic"):
        return bool(c.get("base_url") and _resolve_key(c.get("api_key", "")))
    if p in ("claude", "claude-cli"):
        return shutil.which("claude") is not None
    return False


def _post(url, headers, payload, timeout):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _extract_responses(obj):
    texts = []
    for item in obj.get("output", []):
        if item.get("type") == "message":
            for c in item.get("content", []):
                if c.get("type") in ("output_text", "text"):
                    texts.append(c.get("text", ""))
    if not texts and isinstance(obj.get("output_text"), str):
        texts.append(obj["output_text"])
    return "\n".join(t for t in texts if t).strip() or None


def _extract_openai(obj):
    try:
        return (obj["choices"][0]["message"]["content"] or "").strip() or None
    except Exception:
        return None


def _extract_anthropic(obj):
    parts = [b.get("text", "") for b in obj.get("content", []) if b.get("type") == "text"]
    return "\n".join(parts).strip() or None


def _usage_tokens(obj, protocol):
    u = obj.get("usage", {}) or {}
    if protocol == "responses":
        return int(u.get("total_tokens") or (u.get("input_tokens", 0) + u.get("output_tokens", 0)))
    if protocol == "openai":
        return int(u.get("total_tokens") or (u.get("prompt_tokens", 0) + u.get("completion_tokens", 0)))
    if protocol == "anthropic":
        return int(u.get("input_tokens", 0) + u.get("output_tokens", 0))
    return 0

def _ask_http(prompt, timeout, image):
    c = _llm_cfg(); p = c["protocol"]
    base = c["base_url"].rstrip("/"); key = _resolve_key(c.get("api_key", ""))
    model = c.get("model", ""); to = timeout or c.get("timeout", 90)
    if p == "responses":
        content = prompt
        if image:
            content = [{"type": "input_text", "text": prompt},
                       {"type": "input_image", "image_url": image}]
        obj = _post(base + "/responses", {"Authorization": f"Bearer {key}"},
                    {"model": model, "input": [{"role": "user", "content": content}]}, to)
        return _extract_responses(obj), _usage_tokens(obj, "responses")
    if p == "openai":
        content = prompt
        if image:
            content = [{"type": "text", "text": prompt},
                       {"type": "image_url", "image_url": {"url": image}}]
        obj = _post(base + "/chat/completions", {"Authorization": f"Bearer {key}"},
                    {"model": model, "messages": [{"role": "user", "content": content}]}, to)
        return _extract_openai(obj), _usage_tokens(obj, "openai")
    if p == "anthropic":
        content = [{"type": "text", "text": prompt}]
        if image:
            mt, _, b64 = image.partition(",")
            content.append({"type": "image", "source": {"type": "base64",
                            "media_type": mt.split(":")[1].split(";")[0], "data": b64}})
        obj = _post(base + "/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 1024,
                     "messages": [{"role": "user", "content": content}]}, to)
        return _extract_anthropic(obj), _usage_tokens(obj, "anthropic")
    return None, 0


def _ask_claude(prompt, timeout):
    cfg = config.load_config()
    if not shutil.which("claude"):
        return None
    cmd = ["claude", "-p", "--model", cfg.get("claude_model", "haiku")]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                       timeout=timeout or cfg.get("llm_timeout", 90))
    return r.stdout.strip() or None


def ask(prompt: str, timeout: int | None = None, image: str | None = None) -> str | None:
    p = _llm_cfg().get("protocol")
    try:
        if p in ("responses", "openai", "anthropic"):
            text, tokens = _ask_http(prompt, timeout, image)
            from . import budget
            budget.record_usage(tokens)
            return text
        if p in ("claude", "claude-cli"):
            return _ask_claude(prompt, timeout)
    except Exception:
        return None
    return None


def ask_json(prompt: str, timeout: int | None = None, image: str | None = None) -> dict | None:
    text = ask(prompt, timeout, image)
    if not text:
        return None
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def list_models() -> list[dict]:
    c = _llm_cfg(); base = c.get("base_url", "").rstrip("/")
    key = _resolve_key(c.get("api_key", ""))
    if not base:
        return []
    try:
        req = urllib.request.Request(base + "/models", headers={"Authorization": f"Bearer {key}"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode()).get("data", [])
    except Exception:
        return []


CANNED_CHAT = [
    "嗯嗯！我在听呢～(・ω・)ノ",
    "嘿嘿，被你搭话好开心！",
    "我刚刚在数今天吃到的 token，好多呀～",
    "终端里有点凉，但你在就很暖和。",
    "我跟你说哦，我今天好像又长大了一点点！",
    "要不要摸摸我的头？就一下下～",
]
CANNED_THOUGHTS = [
    "不知道回收站海滩今天有没有退潮…",
    "如果我长出翅膀，第一件事就是飞到你的光标上停一停。",
    "今天的 token 是什么味道的呢，我猜是草莓味。",
    "我在想，命令行尽头的另一边会是什么样子。",
    "刚刚打了个盹，梦到自己变成了完全体！",
]
CANNED_GREET = [
    "你在忙什么呀？我可以趴在提示符上看吗～",
    "嗨！休息一下吧，看看我！",
    "我学会了一个新表情：(๑•̀ㅂ•́)و✧ 给你看看！",
    "今天也要一起加油哦！",
]
CANNED_REPLIES = ["好呀好呀！", "你在做什么？", "摸摸你～"]


def canned(pool: list[str]) -> str:
    return random.choice(pool)
