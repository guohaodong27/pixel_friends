"""合成器后端探测与置顶适配。

主平台：KDE Wayland（wlr-layer-shell overlay，真置顶/不抢焦点/失焦不灰）。
回退：X11（_NET_WM_STATE_ABOVE 普通置顶窗）；其它平台尽力而为。
layer-shell 依赖 KDE LayerShellQt（libpethelper.so），非 KDE Wayland 不保证。
"""
from __future__ import annotations
import os, subprocess, sys


def detect() -> str:
    """返回当前桌面后端：windows / layer-shell / wayland / x11 / other。"""
    if sys.platform == "win32":
        return "windows"
    if os.environ.get("QT_WAYLAND_SHELL_INTEGRATION") == "layer-shell":
        return "layer-shell"
    st = os.environ.get("XDG_SESSION_TYPE", "")
    if st == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if st == "x11" or os.environ.get("DISPLAY"):
        return "x11"
    return "other"


def x11_keep_above(win) -> bool:
    """X11：用 _NET_WM_STATE_ABOVE 置顶普通窗口。"""
    try:
        wid = str(int(win.winId()))
        subprocess.run(["xprop", "-id", wid, "-f", "_NET_WM_STATE", "32a",
                        "-set", "_NET_WM_STATE", "_NET_WM_STATE_ABOVE"],
                       capture_output=True, timeout=3)
        return True
    except Exception:
        return False


def describe() -> str:
    return {
        "windows": "Windows · 全屏分层透明窗（原生置顶/点击穿透）",
        "layer-shell": "KDE Wayland · layer-shell overlay（完整体验）",
        "wayland": "Wayland · KWin keepAbove（非 KDE 不保证置顶）",
        "x11": "X11 · 普通置顶窗（回退）",
        "other": "未知平台 · 尽力而为",
    }[detect()]
