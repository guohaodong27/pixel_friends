"""动作包（训练计划）：预置动作分包，可下载扩展；自创动作为用户本地，可向官方仓库发起 PR/MR。"""
from __future__ import annotations
import json, os, subprocess, time
from . import config

# 内置训练计划包（pose 配方格式，与自创动作一致）
BUILTIN_PACKAGES = {
    "basic": {"name": "基础训练", "desc": "入门小动作：挥手、摇尾、蹦跳",
              "actions": [
                  {"name": "打招呼", "desc": "挥挥小手", "eyes": "happy", "mouth": "w",
                   "dy": [0, 0], "dx": [0, 0], "sy": [1, 1], "props": ["arm"]},
                  {"name": "摇尾巴", "desc": "开心摇尾", "eyes": "happy", "mouth": "smile",
                   "dy": [0, 1], "dx": [0, 0], "sy": [1, 1], "props": [], "tail_dx": 2},
                  {"name": "小蹦跳", "desc": "原地蹦一下", "eyes": "sparkle", "mouth": "o",
                   "dy": [0, -3, -4, -1], "dx": [0, 0, 0, 0], "sy": [1, 1, 1, 0.9], "props": []},
              ]},
    "dance": {"name": "舞蹈包", "desc": "扭扭跳跳的舞步",
              "actions": [
                  {"name": "左右摇摆", "desc": "跟着节奏摇摆", "eyes": "happy", "mouth": "w",
                   "dy": [0, 1, 0, 1], "dx": [-2, 0, 2, 0], "sy": [1, 0.95, 1, 0.95], "props": []},
                  {"name": "旋转跳", "desc": "转圈蹦高撒星", "eyes": "sparkle", "mouth": "o",
                   "dy": [0, -3, -4, -1], "dx": [-2, 0, 2, 0], "sy": [1, 1, 1, 0.9], "props": ["stars"]},
              ]},
    "cute": {"name": "卖萌包", "desc": "眨眨眼、冒爱心",
              "actions": [
                  {"name": "眨眨眼", "desc": "俏皮眨眼", "eyes": "happy", "mouth": "w",
                   "dy": [0, 0], "dx": [0, 0], "sy": [1, 1], "props": ["stars"], "eye_shift": 2},
                  {"name": "爱心满满", "desc": "冒出小爱心", "eyes": "sparkle", "mouth": "smile",
                   "dy": [0, -2], "dx": [0, 0], "sy": [1, 1.05], "props": ["stars", "arm"]},
              ]},
}

def _pkg_dir():
    return config.DATA_DIR / "action_packages"

def installed_names() -> list[str]:
    if not _pkg_dir().exists():
        return []
    return [p.stem for p in _pkg_dir().glob("*.json")]

def list_packages() -> list[dict]:
    inst = set(installed_names())
    out = []
    for pid, p in BUILTIN_PACKAGES.items():
        out.append({"id": pid, "name": p["name"], "desc": p["desc"],
                    "count": len(p["actions"]), "installed": pid in inst, "source": "内置"})
    for pid in inst - set(BUILTIN_PACKAGES):
        try:
            p = json.loads((_pkg_dir() / f"{pid}.json").read_text(encoding="utf-8"))
            out.append({"id": pid, "name": p.get("name", pid), "desc": p.get("desc", ""),
                        "count": len(p.get("actions", [])), "installed": True, "source": "已下载"})
        except Exception:
            pass
    return out

def install_package(pid: str) -> dict | None:
    config.ensure_dirs()
    _pkg_dir().mkdir(parents=True, exist_ok=True)
    if pid in BUILTIN_PACKAGES:
        data = BUILTIN_PACKAGES[pid]
    else:
        url = config.load_config().get("action_repo", {}).get("index_url", "")
        if not url:
            return None
        import urllib.request
        try:
            with urllib.request.urlopen(f"{url.rstrip('/')}/{pid}.json", timeout=30) as r:
                data = json.loads(r.read().decode())
        except Exception:
            return None
    (_pkg_dir() / f"{pid}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data

def installed_actions() -> list[dict]:
    out = []
    for pid in installed_names():
        try:
            p = json.loads((_pkg_dir() / f"{pid}.json").read_text(encoding="utf-8"))
            for a in p.get("actions", []):
                a = dict(a); a["package"] = pid
                out.append(a)
        except Exception:
            pass
    return out
