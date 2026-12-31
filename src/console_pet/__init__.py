__version__ = "0.1.2.1"


def _init_stdio():
    """Windows 中文 locale 控制台默认 GBK：像素画/emoji 输出会 UnicodeEncodeError。
    统一切 UTF-8（控制台代码页 + 流重配置）；pythonw 无 stdout 时跳过。"""
    import sys
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            ctypes.windll.kernel32.SetConsoleCP(65001)
        except Exception:
            pass
    for _s in (sys.stdout, sys.stderr):
        if _s is not None:
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

_init_stdio()
