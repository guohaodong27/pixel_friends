"""宠物玩耍的每日 token 预算（零花钱）。从 LLM 响应体 usage 统计。

默认每日 10M token；接近限额时宠物用符合性格的语气提醒用户（"爸爸，我要出去玩，没钱了"）。
"""
from __future__ import annotations
import json, time
from . import config

def _file():
    return config.DATA_DIR / "budget.json"

def _today() -> str:
    return time.strftime("%Y-%m-%d")

def _load() -> dict:
    d = {"date": _today(), "tokens": 0, "calls": 0, "warned": []}
    if _file().exists():
        try:
            d.update(json.loads(_file().read_text(encoding="utf-8")))
        except Exception:
            pass
    if d.get("date") != _today():
        d = {"date": _today(), "tokens": 0, "calls": 0, "warned": []}
    return d

def _save(d: dict) -> None:
    config.ensure_dirs()
    _file().write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

def limit() -> int:
    return int(config.load_config().get("budget", {}).get("daily_tokens", 10_000_000))

def record_usage(tokens: int) -> None:
    if tokens <= 0:
        return
    d = _load()
    d["tokens"] += int(tokens)
    d["calls"] += 1
    _save(d)

def usage() -> dict:
    d = _load()
    lim = limit()
    d["limit"] = lim
    d["remaining"] = max(0, lim - d["tokens"])
    d["fraction"] = min(1.0, d["tokens"] / lim) if lim else 1.0
    return d

def can_play() -> bool:
    return usage()["remaining"] > 0

def check_warn() -> list[float]:
    """返回新跨过的预警阈值（0.8/0.95/1.0）。"""
    d = _load()
    lim = limit()
    frac = d["tokens"] / lim if lim else 1.0
    crossed = []
    for th in (0.8, 0.95, 1.0):
        if frac >= th and th not in d.get("warned", []):
            d.setdefault("warned", []).append(th)
            crossed.append(th)
    if crossed:
        _save(d)
    return crossed
