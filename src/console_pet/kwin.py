"""KWin 窗口规则安装：让宠物窗口在 Wayland 下真置顶 + 不抢焦点。

关键：wmclass=pet-desktop 子串匹配（窗口 app_id）+ keepabove 强制。
acceptfocus 用"初始应用"(rule=1)，强制(rule=2)会导致 Qt 窗口不映射。
"""
from __future__ import annotations
import configparser, os, subprocess
from pathlib import Path

RULE_DESC = "console-pet"
RULE_FIELDS = {
    "Description": RULE_DESC,
    "wmclass": "pet-desktop", "wmclassmatch": "2",
    "keepabove": "true", "keepaboverule": "2",
    "acceptfocus": "false", "acceptfocusrule": "1",
    "fsplevel": "3", "fsplevelrule": "2",
    "skiptaskbar": "true", "skiptaskbarrule": "2",
    "skippager": "true", "skippagerrule": "2",
    "skipswitcher": "true", "skipswitcherrule": "2",
}

def install_rule() -> bool:
    if os.environ.get("XDG_SESSION_TYPE") != "wayland":
        return False
    path = Path.home() / ".config/kwinrulesrc"
    cp = configparser.ConfigParser()
    cp.optionxform = str
    if path.exists():
        cp.read(path)
    # 查找已有 console-pet 规则
    found = None
    for sec in cp.sections():
        if cp.get(sec, "Description", fallback="") == RULE_DESC:
            found = sec
            break
    if not cp.has_section("General"):
        cp.add_section("General")
    if found is None:
        idx = 1
        while cp.has_section(str(idx)):
            idx += 1
        found = str(idx)
        cp.add_section(found)
        ids = [s for s in cp.sections() if s != "General"]
        cp.set("General", "count", str(len(ids)))
        cp.set("General", "rules", ",".join(ids))
    for k, v in RULE_FIELDS.items():
        cp.set(found, k, v)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        cp.write(f)
    try:
        subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/KWin",
                        "org.kde.KWin", "reconfigure"], capture_output=True, timeout=5)
    except Exception:
        pass
    return True
