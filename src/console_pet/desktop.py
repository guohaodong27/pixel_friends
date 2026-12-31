"""Desktop pet: frameless translucent always-on-top widget.

聊天 UI：宠物上方堆叠多个美观小气泡（每条一个消息，可重叠，宠物一次可连发1~2条）；
输入是一个图标按钮——悬停图标弹出快捷回复（点击直发），点击图标展开输入框。
定位：窗口固定尺寸 + 底部 stretch，宠物位置恒定不跳。心情隐藏，💬 提示有话说。
"""
from __future__ import annotations
import os, random, sys, tempfile, threading, time

WIN_W, WIN_H = 520, 480

PET_LINES = ["嘿嘿，好舒服～(｡•ᴗ•｡)", "蹭蹭～最喜欢被摸摸了！", "咕噜咕噜……",
             "再摸一下嘛～", "尾巴要摇成螺旋桨啦！", "唔……头顶暖暖的 ☁️"]

def _voxel_argv() -> list:
    """3D 预览子进程命令：冻结后走 exe 的 voxel 子命令（sys.executable 可能是 pf-desktop.exe）。"""
    if getattr(sys, "frozen", False):
        return [sys.executable, "voxel"]
    return [sys.executable, "-c", "from console_pet.desktop import voxel_main; voxel_main()"]

def _win_force_foreground(win):
    """Windows：宠物进程带 NOACTIVATE 无前台权限，弹出的对话框会埋到活动窗口后面。
    AttachThreadInput 绕过前台锁，置前+激活。"""
    import ctypes
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    hwnd = int(win.winId())
    fg = u.GetForegroundWindow()
    if fg == hwnd:
        return
    fg_tid = u.GetWindowThreadProcessId(fg, None)
    cur_tid = k.GetCurrentThreadId()
    attached = False
    if fg_tid and fg_tid != cur_tid:
        attached = bool(u.AttachThreadInput(cur_tid, fg_tid, True))
    try:
        u.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)  # HWND_TOP+NOMOVE+NOSIZE+NOACTIVATE
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
    finally:
        if attached:
            u.AttachThreadInput(cur_tid, fg_tid, False)

def _win_noactivate(win, enable):
    """Windows 等价 layer-shell keyboard=0/1：WS_EX_NOACTIVATE 防抢焦点。
    enable=True 加回 NOACTIVATE（不抢焦点）；False 去掉并置前（输入框可打字）。"""
    import ctypes
    GWL_EXSTYLE, WS_EX_NOACTIVATE = -20, 0x08000000
    HWND_TOPMOST = -1
    SWP = 0x0001 | 0x0002 | 0x0010 | 0x0020   # NOSIZE|NOMOVE|NOACTIVATE|FRAMECHANGED
    u = ctypes.windll.user32
    u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                               ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    hwnd = int(win.winId())
    style = u.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    new = (style | WS_EX_NOACTIVATE) if enable else (style & ~WS_EX_NOACTIVATE)
    if new != style:
        u.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, new)
        u.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP)   # 应用样式并重申真置顶
    if not enable:
        u.SetForegroundWindow(hwnd)

def _single_instance_guard():
    """桌面宠物单实例（Windows 命名互斥体）。返回句柄=首个实例；None=已在运行。
    句柄需存活到进程退出，调用方要持有引用。"""
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    h = k32.CreateMutexW(None, False, "Local\\ConsolePetDesktop.SingleInstance")
    if ctypes.get_last_error() == 183:   # ERROR_ALREADY_EXISTS
        k32.CloseHandle(ctypes.c_void_p(h))
        return None
    return h

def platform_tweaks():
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" and not os.environ.get("QT_QPA_PLATFORM"):
        os.environ["QT_QPA_PLATFORM"] = "wayland"   # 原生 Wayland

def _pin_tray_to_panel(pid):
    """把宠物托盘图标加入 KDE 系统托盘始终显示列表（extraItems），避免被隐藏。"""
    try:
        import re, subprocess
        cfg = os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
        if not os.path.exists(cfg):
            return
        sni = f"org.kde.StatusNotifierItem-{pid}-1"
        txt = open(cfg, encoding="utf-8").read()
        if sni in txt:
            return
        # 在 systemtray 的 extraItems 行追加
        def add(m):
            line = m.group(0)
            return line + "," + sni if sni not in line else line
        txt2 = re.sub(r"extraItems=[^\n]*", add, txt, count=1)
        if txt2 != txt:
            open(cfg, "w", encoding="utf-8").write(txt2)
            script = (
                "function fix(a){ if(a.type==='org.kde.plasma.systemtray'){a.reloadConfig();}"
                " var sub=a.applets(); for(var k=0;k<sub.length;k++) fix(sub[k]); }"
                " var ps=panels(); for(var i=0;i<ps.length;i++){ var ap=ps[i].applets();"
                " for(var j=0;j<ap.length;j++) fix(ap[j]); }"
            )
            subprocess.run(["busctl", "--user", "call", "org.kde.plasmashell", "/PlasmaShell",
                            "org.kde.PlasmaShell", "evaluateScript", "s", script],
                           capture_output=True, timeout=5)
    except Exception:
        pass

_LAYER_LIB = None
def _layer_lib():
    """只加载一次 helper 库（之前每次拖动事件都 dlopen，是卡顿主因之一）。"""
    global _LAYER_LIB
    if _LAYER_LIB is None:
        import ctypes
        libpath = os.path.join(os.path.dirname(__file__), "libpethelper.so")
        if not os.path.exists(libpath):
            return None
        lib = ctypes.CDLL(libpath)
        lib.pet_setup_layer.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 8
        lib.pet_set_margins.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 4
        lib.pet_set_keyboard.argtypes = [ctypes.c_void_p, ctypes.c_int]
        _LAYER_LIB = lib
    return _LAYER_LIB

def _layer_ptr(win):
    import shiboken6
    wh = win.windowHandle()
    if wh is None:
        return None
    return shiboken6.getCppPointer(wh)[0]

def configure_layer_shell(win, side_anchor=10, margins=(30, 30, 30, 30), keyboard=0):
    """用 KDE LayerShellQt 把窗口设为 overlay 层（Wayland 真置顶，凌驾全屏）。需系统 PySide6。
    keyboard: 0=不抢焦点 1=按需(点击可输入)。Windows 走普通置顶窗（main 里设 NOACTIVATE）。"""
    if sys.platform == "win32":
        return False
    try:
        lib = _layer_lib()
        ptr = _layer_ptr(win) if lib else None
        if not ptr:
            return False
        mt, mr, mb, ml = margins
        lib.pet_setup_layer(ptr, 3, side_anchor, keyboard, -1, mt, mr, mb, ml)
        return True
    except Exception:
        return False

def set_layer_margins(win, margins):
    """拖动快速路径：只改边距，不重设 layer/anchors/size。Windows 客户端移动本就生效。"""
    if sys.platform == "win32":
        return False
    try:
        lib = _layer_lib()
        ptr = _layer_ptr(win) if lib else None
        if not ptr:
            return False
        mt, mr, mb, ml = margins
        lib.pet_set_margins(ptr, mt, mr, mb, ml)
        return True
    except Exception:
        return False

def set_layer_keyboard(win, mode):
    """0=不抢焦点 1=按需(输入框可打字)。按后端分派：Windows=WS_EX_NOACTIVATE 切换。"""
    if sys.platform == "win32":
        try:
            _win_noactivate(win, mode == 0)
            return True
        except Exception:
            return False
    try:
        lib = _layer_lib()
        ptr = _layer_ptr(win) if lib else None
        if not ptr:
            return False
        lib.pet_set_keyboard(ptr, mode)
        return True
    except Exception:
        return False

def setup_kwin_keepabove():
    """Wayland(KWin)：加载脚本按 PID 持续置顶宠物（焦点变化时重申 keepAbove）。"""
    if os.environ.get("XDG_SESSION_TYPE") != "wayland":
        return
    import subprocess
    pid = os.getpid()
    script = (
        "var PET_PID = %d;\n"
        "function reassert() {\n"
        "  var cs = workspace.clientList();\n"
        "  for (var i = 0; i < cs.length; i++) {\n"
        "    if (cs[i].pid === PET_PID) { cs[i].keepAbove = true; cs[i].skipTaskbar = true; cs[i].skipPager = true; }\n"
        "  }\n"
        "}\n"
        "workspace.windowAdded.connect(reassert);\n"
        "workspace.windowActivated.connect(reassert);\n"
        "reassert();\n" % pid
    )
    path = "/tmp/console_pet_kwin_%d.js" % pid
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(script)
        subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting",
                        "org.kde.kwin.Scripting", "loadScript", "ss", path, "console-pet-%d" % pid],
                       capture_output=True, timeout=5)
    except Exception:
        pass

def voxel_main():
    """体素 3D 预览：自由 360° 拖动旋转 + 动作动画播放 + 动作选择。"""
    os.environ.pop("QT_WAYLAND_SHELL_INTEGRATION", None)   # 普通窗口（非layer-shell），有标题栏/关闭按钮
    platform_tweaks()
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QImage, QPixmap, QIcon
    from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QVBoxLayout, QHBoxLayout,
                                   QPushButton, QComboBox)
    from . import state, animation, config, actions
    from .voxel import build_voxels, render_voxels
    from .sprites import render_pet, rgba_bytes

    st = state.load()
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(config.DATA_DIR / "icon.png")))
    app.setApplicationName("pet-voxel")

    class VoxelPreview(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowFlags(Qt.Window)                  # 普通窗口，带标题栏关闭按钮
            self.setWindowTitle("🧊 体素 3D · 拖动旋转 · 动作动画")
            self.setFixedSize(460, 540)
            self.setStyleSheet("background:#2b2b3a;")
            self.ay, self.ax, self.px = 0.6, 0.0, 9   # 默认平视，自动一圈转
            self.drag = None
            self.rep = actions.repertoire(st)          # (名称, 动作) 内置+训练包+自创
            init = actions.current_action(st)          # 正在炫耀的动作（含自创配方）
            if init is None:
                env = os.environ.get("PET_VOXEL_ACTION", "idle")
                init = actions.get_action(st, env) or env
            self.action = init; self.anim_t = 0.0
            self.autospin = True
            lay = QVBoxLayout(self)
            self.view = QLabel(); self.view.setAlignment(Qt.AlignCenter)
            lay.addWidget(self.view, 1)
            bar = QHBoxLayout()
            for act in ("idle", "hop", "wave", "wag", "sparkle", "walk", "turn", "rest"):
                b = QPushButton(act); b.setStyleSheet(
                    "QPushButton{background:#3a3a4e;color:#ffd1e0;border:1px solid #555;border-radius:8px;padding:3px 7px;font-size:11px;}"
                    "QPushButton:hover{background:#4a4a60;}")
                b.clicked.connect(lambda _=False, a=act: self.set_action(a))
                bar.addWidget(b)
            lay.addLayout(bar)
            custom = [(n, a) for n, a in self.rep if isinstance(a, dict)]
            if custom:
                crow = QHBoxLayout()
                cl = QLabel("自创/训练:"); cl.setStyleSheet("color:#888;font-size:11px;")
                self.custom_box = QComboBox(); self.custom_box.setStyleSheet(
                    "QComboBox{background:#3a3a4e;color:#ffd1e0;border:1px solid #555;border-radius:8px;padding:2px 6px;font-size:11px;}")
                self.custom_box.addItem("— 选择动作 —")
                for n, a in custom:
                    self.custom_box.addItem(n)
                self._custom = custom
                self.custom_box.currentIndexChanged.connect(self._pick_custom)
                for i, (n, a) in enumerate(custom):       # 初始正在播的自创动作→下拉同步选中
                    if a is self.action:
                        self.custom_box.blockSignals(True)
                        self.custom_box.setCurrentIndex(i + 1)
                        self.custom_box.blockSignals(False)
                        break
                crow.addWidget(cl); crow.addWidget(self.custom_box, 1)
                lay.addLayout(crow)
            else:
                self._custom = []
            ctl = QHBoxLayout()
            self.spin_btn = QPushButton("⏸ 停转"); self.spin_btn.setStyleSheet("color:#aaa;background:#3a3a4e;border-radius:8px;padding:3px;")
            self.spin_btn.clicked.connect(self.toggle_spin)
            tip = QLabel("拖动水平旋转 · 上下翻转(不颠倒) · 滚轮缩放 · 点动作播放")
            tip.setStyleSheet("color:#888;font-size:11px;")
            close_btn = QPushButton("✕ 关闭"); close_btn.setStyleSheet(
                "QPushButton{background:#5a3a4e;color:#ffd1e0;border:1px solid #755;border-radius:8px;padding:3px 10px;}"
                "QPushButton:hover{background:#6a4a5e;}")
            close_btn.clicked.connect(self.close)
            ctl.addWidget(self.spin_btn); ctl.addWidget(tip, 1); ctl.addWidget(close_btn)
            lay.addLayout(ctl)
            self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(60)
            self.setWindowTitle(f"🧊 体素 3D · 正在播放：{self._action_name(self.action)}")
            self._render()
        def _action_name(self, a):
            if isinstance(a, str):
                return a
            for n, x in self.rep:
                if x is a:
                    return n
            return a.get("name", "自创动作")
        def set_action(self, a):
            self.action = a; self.anim_t = 0.0
            self.setWindowTitle(f"🧊 体素 3D · 正在播放：{self._action_name(a)}")
        def _pick_custom(self, idx):
            if idx > 0 and idx - 1 < len(self._custom):
                self.set_action(self._custom[idx - 1][1])
        def toggle_spin(self):
            self.autospin = not self.autospin
            self.spin_btn.setText("⏸ 停转" if self.autospin else "▶ 旋转")
        def _tick(self):
            clip = animation.get_clip(self.action)
            self.anim_t += clip.get("speed", 3) * 0.06
            if self.autospin and self.drag is None:
                self.ay += 0.02
            self._render()
        def _render(self):
            from .voxel_model import build_pet_voxels
            from . import animation
            pose = animation.sample(self.action, self.anim_t)
            extra_yaw = 0.0
            clip = animation.get_clip(self.action)
            if (isinstance(self.action, str) and self.action in ("turn", "spin")) or clip.get("spin"):
                pose = dict(pose); pose["hide_face"] = False    # 3D 转身用平滑旋转，不瞬间遮脸
                extra_yaw = self.anim_t * 1.5                    # 转身过渡动画
            vox, dims, solid = build_pet_voxels(st["genome"], st["stage"],
                                                st.get("accessory", "none"), pose=pose, t=self.anim_t)
            vg = render_voxels(vox, dims, self.ay + extra_yaw, self.ax, self.px, solid=solid)
            img = QImage(rgba_bytes(vg), len(vg[0]), len(vg), len(vg[0]) * 4, QImage.Format_RGBA8888)
            self.view.setPixmap(QPixmap.fromImage(img))
        def mousePressEvent(self, e):
            self.drag = e.position().toPoint()
        def mouseMoveEvent(self, e):
            if self.drag:
                d = e.position().toPoint() - self.drag
                self.ay += d.x() * 0.012          # 水平旋转
                self.ax = max(-1.4, min(1.4, self.ax - d.y() * 0.012))  # 上下翻转，限幅不颠倒
                self.drag = e.position().toPoint()
        def mouseReleaseEvent(self, e):
            self.drag = None
        def wheelEvent(self, e):
            self.px = max(3, min(13, self.px + (1 if e.angleDelta().y() > 0 else -1)))

    w = VoxelPreview(); w.show()
    if sys.platform == "win32":
        _win_force_foreground(w)
    if os.environ.get("PET_VOXEL_SCREENSHOT"):
        def _g():
            w.grab().save(os.environ["PET_VOXEL_SCREENSHOT"]); app.quit()
        QTimer.singleShot(1500, _g)
    sys.exit(app.exec())


def main():
    platform_tweaks()
    _instance_guard = None
    if sys.platform == "win32":
        _instance_guard = _single_instance_guard()   # 单实例：重复启动会出各种诡异 bug
        if _instance_guard is None:
            print("桌面宠物已经在运行啦（单实例），本实例退出。")
            return
    try:
        from PySide6.QtCore import Qt, QTimer, Signal, QPoint, QEvent, QRect, QSize
        from PySide6.QtGui import QAction, QImage, QPixmap, QIcon, QCursor
        from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QVBoxLayout, QHBoxLayout,
                                       QPushButton, QLineEdit, QMenu, QSizePolicy, QFileDialog, QLayout)
    except ImportError:
        print("需要 PySide6：uv tool install -e '.[desktop]'")
        sys.exit(1)

    from . import actions, config, emotion, events, life, state
    from .adoption import SCENE_W, SCENE_H
    from .sprites import render_pet, rgba_bytes, W, H
    from .desktop_widgets import BubbleWindow, IconBtn, FlowLayout, ChipsBox

    SCALE = 5
    WEIGHTS = {
        "happy":   [("idle",12),("blink",3),("look",2),("wag",2),("hop",1),("sparkle",1)],
        "excited": [("idle",8),("blink",3),("wag",2),("look",2),("hop",1),("sparkle",1)],
        "calm":    [("idle",16),("blink",3),("look",1),("wag",1)],
        "sleepy":  [("sleep",10),("lie",5),("idle",4),("blink",2)],
        "lonely":  [("lie",7),("look",3),("idle",5),("turn",2),("blink",2)],
        "curious": [("idle",10),("look",4),("blink",2),("hop",1)],
        "赌气":   [("turn",7),("lie",3),("idle",2),("blink",1)],
        "委屈":   [("lie",7),("look",3),("idle",4),("blink",2)],
        "肃穆":   [("idle",10),("bow",6),("lie",3),("blink",1)],
    }
    DUR = {"idle":(3,6),"blink":(0.3,0.5),"hop":(0.9,1.3),"walk":(2,4),"sleep":(6,12),
           "wave":(1.5,2.5),"wag":(1.5,2.5),"turn":(3,6),"eat":(1.5,2.5),"look":(2,4),
           "lie":(5,9),"sparkle":(1.5,2.5),"stretch":(0.8,1.2),"bow":(3,6),
           "rest":(6,12),"tv":(6,12),"game":(6,12),"room":(6,12),
           "dumpling":(3,5),"xmas_tree":(4,7),"lantern":(3,5),"mooncake":(3,5)}

    PET_BUBBLE = ("background:rgba(255,255,255,242); border:1.5px solid #ffc9d6;"
                  "border-radius:13px; padding:6px 11px; color:#4a3b45; font-size:13px;")
    USER_BUBBLE = ("background:#ffd1e0; border:1.5px solid #ffb3c6;"
                   "border-radius:13px; padding:6px 11px; color:#7a3b52; font-size:13px;")
    CHIP = ("QPushButton{background:#fff0f5; border:1.5px solid #ffb3c6; border-radius:13px;"
            "padding:4px 10px; color:#a04a68; font-size:12px;}"
            "QPushButton:hover{background:#ffd1e0;}")

    def save_cfg(**kw):
        cfg = config.load_config()
        cfg.setdefault("desktop", {}).update(kw)
        config.save_config(cfg)

    _pm_cache = {}   # 渲染字节→QPixmap：画面没变就复用，避免每 tick 重绘整层表面

    def _grid_to_pm(grid):
        b = rgba_bytes(grid)
        pm = _pm_cache.get(b)
        if pm is None:
            if len(_pm_cache) > 16:
                _pm_cache.clear()
            img = QImage(b, W, H, W * 4, QImage.Format_RGBA8888)
            pm = QPixmap.fromImage(img.scaled(W * SCALE, H * SCALE,
                                              Qt.KeepAspectRatio, Qt.FastTransformation))
            _pm_cache[b] = pm
        return pm

    _pm_key_cache = {}   # 输入→QPixmap：输入没变直接复用，连像素绘制都省掉
    _hq_cache = {}       # 高质量场景缓存（QPainter渲染较重，按帧+画质+基因缓存）

    def pixmap_for(st, frame, action, view="front"):
        import json as _json
        akey = action if isinstance(action, str) else _json.dumps(action, sort_keys=True)
        key = (akey, view, round(frame, 2), st.get("stage"), st.get("accessory"),
               st.get("outfit"), round(st.get("energy", 0), 1),
               _json.dumps(st["genome"], sort_keys=True))
        pm = _pm_key_cache.get(key)
        if pm is not None:
            return pm
        cfg = config.load_config()
        prog = min(1.0, st["energy"] / max(0.1, cfg["egg_hatch_energy"]))
        from .outfits import get_outfits
        grid = render_pet(st["genome"], st["stage"], frame=frame,
                          accessory=st.get("accessory", "none"), egg_progress=prog, action=action,
                          outfit=get_outfits().get(st.get("outfit")), view=view)
        pm = _grid_to_pm(grid)
        if len(_pm_key_cache) > 48:
            _pm_key_cache.clear()
        _pm_key_cache[key] = pm
        return pm

    class SceneWidget(QWidget):
        def __init__(self, win, grid, clerk_rect):
            super().__init__(win)
            self.win = win; self.sc = 3
            self.setFixedSize(SCENE_W * self.sc, SCENE_H * self.sc)
            img = QImage(rgba_bytes(grid), SCENE_W, SCENE_H, SCENE_W * 4, QImage.Format_RGBA8888)
            self.pm = QPixmap.fromImage(img.scaled(SCENE_W * self.sc, SCENE_H * self.sc,
                                                   Qt.KeepAspectRatio, Qt.FastTransformation))
            self.clerk = QRect(clerk_rect[0] * self.sc, clerk_rect[1] * self.sc,
                               clerk_rect[2] * self.sc, clerk_rect[3] * self.sc)
            self.bubble = QLabel(self)
            self.bubble.setWordWrap(True); self.bubble.setMaximumWidth(180)
            self.bubble.setStyleSheet("background:rgba(255,255,255,245); border:2px solid #ffb3c6;"
                                      "border-radius:12px; padding:8px 11px; color:#4a3b45; font-size:13px;")
            self.bubble.hide()
            self.setMouseTracking(True)
        def paintEvent(self, e):
            from PySide6.QtGui import QPainter
            QPainter(self).drawPixmap(0, 0, self.pm)
        def mouseMoveEvent(self, e):
            if self.clerk.contains(e.pos()):
                self.bubble.setText(self.win.clerk_current)
                self.bubble.adjustSize()
                self.bubble.move(max(4, self.clerk.x() - 30), max(4, self.clerk.y() - self.bubble.height() - 4))
                self.bubble.show(); self.bubble.raise_()
            else:
                self.bubble.hide()
        def leaveEvent(self, e):
            self.bubble.hide()

    class AdoptionDialog(QWidget):
        adopted = Signal()
        def __init__(self):
            super().__init__()
            from .adoption import render_scene, limit_state, design_full, use_regen
            self._design_full = design_full; self._use_regen = use_regen; self._limit_state = limit_state
            self.setWindowTitle("🏠 领养中心")
            self.setFixedWidth(400); self.setMinimumHeight(480)   # 高度随内容自适应，长lore不裁切
            self.setStyleSheet("background:#fff7fa;")
            self.desc_parts = []; self.photo = None; self.design = None; self._variant = 0
            self.clerk_current = clerk_greet()
            lay = QVBoxLayout(self); lay.setSpacing(6); lay.setContentsMargins(10, 8, 10, 10)
            head = QHBoxLayout()
            title = QLabel("🏠 领养中心")
            title.setStyleSheet("color:#a04a68; font-weight:bold; font-size:15px; background:transparent;")
            close = QPushButton("✕"); close.setFixedSize(26, 26); close.setToolTip("关闭")
            close.setStyleSheet("QPushButton{background:#ffe3ec; border:1.5px solid #ffb3c6; border-radius:13px;"
                                "color:#a04a68; font-size:13px;}"
                                "QPushButton:hover{background:#ffb3c6; color:#fff;}")
            close.clicked.connect(self.close)
            head.addWidget(title); head.addStretch(1); head.addWidget(close)
            lay.addLayout(head)
            grid, clerk_rect = render_scene()
            self.scene = SceneWidget(self, grid, clerk_rect)
            lay.addWidget(self.scene, 0, Qt.AlignCenter)
            self.clerk_line = QLabel(self.clerk_current)
            self.clerk_line.setWordWrap(True)
            self.clerk_line.setStyleSheet("color:#a04a68; font-size:13px; padding:4px 8px;"
                                          "background:#ffe3ec; border-radius:10px;")
            lay.addWidget(self.clerk_line)
            mid = QHBoxLayout()
            self.preview = QLabel(); self.preview.setAlignment(Qt.AlignCenter)
            self.preview.setFixedSize(120, 120); self.preview.hide()
            mid.addWidget(self.preview)
            self.info = QLabel(""); self.info.setWordWrap(True)
            self.info.setStyleSheet("color:#4a3b45; font-size:13px;")
            self.info.hide()
            mid.addWidget(self.info, 1)
            lay.addLayout(mid)
            lay.addStretch(1)
            row = QHBoxLayout()
            self.input = QLineEdit(); self.input.setPlaceholderText("描述想养的宠物（可配合照片）…")
            self.input.setStyleSheet("border:1.5px solid #ffc9d6; border-radius:10px; padding:6px; background:#fff;")
            self.input.returnPressed.connect(self.generate)
            self.cam = QPushButton("📷"); self.cam.setFixedSize(40, 36); self.cam.setStyleSheet(CHIP)
            self.cam.setToolTip("上传照片"); self.cam.clicked.connect(self.upload)
            gen = QPushButton("✨ 介绍"); gen.setStyleSheet(CHIP); gen.clicked.connect(self.generate)
            row.addWidget(self.input, 1); row.addWidget(self.cam); row.addWidget(gen)
            lay.addLayout(row)
            bot = QHBoxLayout()
            self.remain = QLabel(""); self.remain.setStyleSheet("color:#a04a68; font-size:12px;")
            self.regen_btn = QPushButton("🔄 换一个"); self.regen_btn.setStyleSheet(CHIP)
            self.regen_btn.clicked.connect(self.regen)
            self.adopt_btn = QPushButton("🏠 领养它"); self.adopt_btn.setStyleSheet(CHIP)
            self.adopt_btn.setEnabled(False); self.adopt_btn.clicked.connect(self.adopt)
            bot.addWidget(self.remain); bot.addStretch(1); bot.addWidget(self.regen_btn); bot.addWidget(self.adopt_btn)
            lay.addLayout(bot)
            self._update_remain()

        def keyPressEvent(self, e):
            if e.key() == Qt.Key_Escape:
                self.close()
            else:
                super().keyPressEvent(e)

        def _update_remain(self):
            d = self._limit_state()
            self.remain.setText(f"今日可更换 {d['remaining']}/{d['max']} 次")

        def _set_clerk(self, text):
            self.clerk_current = text
            self.clerk_line.setText(text)
            self.clerk_line.setMinimumHeight(self.clerk_line.sizeHint().height())  # 保证完整显示
            self.adjustSize()

        def upload(self):
            path, _ = QFileDialog.getOpenFileName(self, "选择照片", "", "图片 (*.png *.jpg *.jpeg *.webp *.bmp)")
            if path:
                self.photo = path
                self._set_clerk(f"收到照片啦（{os.path.basename(path)}）！我看看…可以再加几句描述，然后点「介绍」。")

        def _show_design(self):
            d = self.design
            grid = render_pet(d["genome"], "baby", 0, "none", 0.0, "idle")
            img = QImage(rgba_bytes(grid), W, H, W * 4, QImage.Format_RGBA8888)
            self.preview.setPixmap(QPixmap.fromImage(img.scaled(112, 112, Qt.KeepAspectRatio, Qt.FastTransformation)))
            self.preview.show()
            self.info.setText(f"<b>{d['name']}</b> · {d['species']}<br>"
                              f"<i>{d['style']}风格 · 原型:{d['base_animal']}</i><br>{d['lore']}")
            self.info.show()
            self.adopt_btn.setEnabled(True)
            self._set_clerk(f"这只是「{d['name']}」，{d['species']}。{d['lore']} 喜欢就领养它吧～")

        def generate(self):
            text = self.input.text().strip()
            if text:
                self.desc_parts.append(text); self.input.clear()
            self._set_clerk("正在孕育中…")
            QApplication.processEvents()
            self.design = self._design_full(" ".join(self.desc_parts), self.photo, variant=self._variant)
            self._show_design()

        def regen(self):
            if not self._use_regen():
                self._set_clerk("哎呀，今天的小家伙都看够啦～店长要去进货了，明天再来挑吧！(＞人＜)")
                self._update_remain()
                return
            self._set_clerk("好嘞，我再给你介绍一只…")
            QApplication.processEvents()
            self._variant += 1   # 离线预置池换一只有变化
            self.design = self._design_full(" ".join(self.desc_parts), self.photo, variant=self._variant)
            self._show_design()
            self._update_remain()

        def adopt(self):
            if not self.design: return
            from .cli import create_pet
            desc = " ".join(self.desc_parts) or self.design["species"]
            create_pet(desc, self.photo, name=self.design["name"], now=True, design=self.design)
            self.adopted.emit()
            self.close()

    def clerk_greet():
        from . import clerk
        return clerk.greet()

    class PetWindow(QWidget):
        chat_done = Signal(list, list, list)
        request_done = Signal(str)

        def __init__(self):
            super().__init__()
            if sys.platform == "win32":
                # Qt.Tool=无任务栏按钮；WA_TranslucentBackground → WS_EX_LAYERED 逐像素 alpha
                self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
            else:
                self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
            # 不抢焦点由 layer-shell keyboard=0 保证；打字时临时切 keyboard=1
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setFocusPolicy(Qt.StrongFocus)   # 允许打字时激活；平时不抢焦点由 keyboard=0 保证
            if sys.platform == "darwin":
                self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
            scr = QApplication.primaryScreen().availableGeometry()
            self.setFixedSize(scr.width(), scr.height())   # 全屏透明 overlay，宠物在窗口内移动
            if sys.platform == "win32":
                self.move(scr.topLeft())   # Windows 需显式铺满屏幕（Wayland 由 layer 四边锚定）
            self.frame = 0
            self.view = "front"
            self.action = "idle"
            self.action_left = 6
            self.drag_pos = None
            self.moved = False
            self.busy = False
            self._waiting = False
            self.hovering = False
            self.pinned = False
            self._pet_hover = False
            self._pet_reaction_until = 0.0
            self._reaction_action = "wag"
            self._last_pet_cheer = 0.0
            self._last_pet_line = 0.0
            self.setMouseTracking(True)   # 无按键也追踪鼠标 → hover=摸摸
            self._debug_bounds = bool(os.environ.get("PET_DEBUG_BOUNDS"))
            self._debug_timer = QTimer(self); self._debug_timer.timeout.connect(self.update)
            if self._debug_bounds:
                self._debug_timer.start(100)
            self._dragging = False
            self._drag_off = QPoint(0, 0)
            self._press_pos = QPoint(0, 0)
            self._pet_x = 0; self._pet_y = 0
            self._last_mask = None
            self._mask_timer = QTimer(self)          # 低频兜底；主路径=事件驱动即时同步
            self._mask_timer.timeout.connect(self._update_mask)
            self._mask_timer.start(500)
            self.last_msg = None
            self.last_quick = []
            self.last_tree = []
            self._input_draft = ""
            self.unread = 0
            self._thinking = None
            self._messages = []
            self.bubble_win = BubbleWindow(self)
            cfg = config.load_config().get("desktop", {})
            self.mode = cfg.get("animation", "lively")
            self.static_pose = cfg.get("static_pose", "idle")

            # 绝对定位：宠物列 + 气泡都是窗口内子部件，拖动=纯客户端移动（零合成器往返）
            self.pet_col = QWidget(self)
            sprite_col = QVBoxLayout(self.pet_col); sprite_col.setContentsMargins(0, 0, 0, 0)
            sprite_col.setSpacing(2)
            self.sprite = QLabel()
            self.sprite.setAlignment(Qt.AlignCenter)
            self.sprite.setAttribute(Qt.WA_TransparentForMouseEvents)
            sprite_col.addWidget(self.sprite)
            self.name = QLabel("")
            self.name.setAlignment(Qt.AlignCenter)
            self.name.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.name.setStyleSheet("color:#ff8fab; font-weight:bold; font-size:12px;"
                                    "background: rgba(255,255,255,180); border-radius:8px; padding:1px 6px;")
            sprite_col.addWidget(self.name, alignment=Qt.AlignCenter)

            # 气泡堆叠区（overlay）
            self.stack = QWidget(self)
            self.stack_lay = QVBoxLayout(self.stack)
            self.stack_lay.setContentsMargins(0, 0, 0, 0)
            self.stack_lay.setSpacing(-3)          # 轻微重叠（层叠感）
            self.stack_lay.addStretch(1)
            self.stack.hide()
            # 输入图标 / 快捷回复 / 输入框
            self.icon = IconBtn(self)
            self.icon.clicked.connect(self.toggle_input)
            self.icon.hide()
            self.cube_btn = QPushButton("🧊", self)
            self.cube_btn.setFixedSize(32, 32)
            self.cube_btn.setStyleSheet("QPushButton{background:#fff0f5; border:1.5px solid #ffb3c6;"
                                        "border-radius:16px; font-size:14px;}"
                                        "QPushButton:hover{background:#ffd1e0;}")
            self.cube_btn.setToolTip("3D 自由旋转预览")
            self.cube_btn.clicked.connect(lambda: __import__("subprocess").Popen(_voxel_argv()))
            self.cube_btn.hide()
            self.chips = ChipsBox(self)
            self.chips.hide()
            self.input = QLineEdit(self)
            self.input.setPlaceholderText("说点什么… (回车发送)")
            self.input.setStyleSheet("border:1.5px solid #ffc9d6; border-radius:12px;"
                                     "padding:5px 9px; background:#fff; color:#4a3b45; font-size:13px;")
            self.input.returnPressed.connect(self.send_input)
            self.input.hide()
            # 💬 未读提示
            self.hint = QLabel(self)
            self.hint.setStyleSheet("background:rgba(255,255,255,240); border:2px solid #ffb3c6;"
                                    "border-radius:11px; padding:1px 8px; color:#a04a68; font-size:13px;")
            self.hint.hide()
            self.big = QLabel(self)               # 宠物有话说的大气泡
            self.big.setWordWrap(True)
            self.big.setMaximumWidth(250)
            self.big.setStyleSheet("background:rgba(255,255,255,245); border:2px solid #ffb3c6;"
                                   "border-radius:16px; padding:10px 14px; color:#4a3b45; font-size:15px;")
            self.big.hide()
            self._build_ctx_menu()
            self.adopt_btn = QPushButton("🏠 去领养中心", self)
            self.adopt_btn.setStyleSheet("QPushButton{background:#ffe3ec; border:2px solid #ffb3c6;"
                                         "border-radius:14px; padding:8px 16px; color:#a04a68; font-size:14px; font-weight:bold;}"
                                         "QPushButton:hover{background:#ffd1e0;}")
            self.adopt_btn.clicked.connect(self.open_adopt)
            self.adopt_btn.hide()
            self._adopt_dialog = None

            self.chat_done.connect(self.on_chat_done)
            self.request_done.connect(lambda t: self.add_message(t, "pet"))
            QApplication.instance().focusChanged.connect(self._focus_changed)

            self.anim = QTimer(self); self.anim.timeout.connect(self.tick_anim)
            self.poll = QTimer(self); self.poll.timeout.connect(self.poll_files); self.poll.start(2000)
            self.life_timer = QTimer(self); self.life_timer.timeout.connect(self.life_tick)
            self.life_timer.start(config.load_config()["tick_seconds"] * 1000)
            self.hide_chips_timer = QTimer(self); self.hide_chips_timer.setSingleShot(True)
            self.hide_chips_timer.timeout.connect(self._hide_chips)
            self.apply_mode()
            self._update_labels()
            self._place_pet(initial=True)

        def open_adopt(self):
            dlg = AdoptionDialog()
            dlg.adopted.connect(self._on_adopted)
            self._adopt_dialog = dlg
            dlg.winId()
            configure_layer_shell(dlg, side_anchor=0, margins=(0, 0, 0, 0), keyboard=1)  # 居中+可输入
            dlg.show()
            if sys.platform == "win32":
                _win_force_foreground(dlg)          # 否则对话框埋在活动窗口后，点不到输入框
                dlg.input.setFocus(Qt.MouseFocusReason)

        def _on_adopted(self):
            self._update_labels()
            self._place_overlays()

        def _place_pet(self, initial=False):
            self.pet_col.adjustSize()
            cw, ch = self.pet_col.width(), self.pet_col.height()
            if initial:
                pos = config.load_config().get("desktop", {}).get("pos")
                if pos:
                    self._pet_x, self._pet_y = pos        # 恢复上次位置
                else:
                    self._pet_x = self.width() - 30 - cw  # 默认右下角
                    self._pet_y = self.height() - 30 - ch
            self._pet_x = max(0, min(self._pet_x, self.width() - cw))
            self._pet_y = max(0, min(self._pet_y, self.height() - ch))
            self.pet_col.move(self._pet_x, self._pet_y)
            self._place_overlays()
            self._place_bubble()
            self._update_mask()

        def _place_bubble(self):
            bw = self.bubble_win
            if not bw.isVisible():
                return
            px, py = self.pet_col.x(), self.pet_col.y()
            x_left = px - bw.width() - 22
            side = "left" if x_left >= 8 else "right"   # 放不下左侧→放右侧
            if side != bw.side and not bw._throwing:
                bw.set_messages(bw._msgs, side)         # 翻转尾巴朝向宠物
            x = x_left if side == "left" else px + self.pet_col.width() + 8
            x = max(8, min(x, self.width() - bw.width() - 8))
            y = py + self.sprite.height() - bw.height() + 12
            y = max(8, min(y, self.height() - bw.height() - 8))
            bw.move(x, y)
            bw.raise_()                  # 气泡(含尾巴)置于宠物之上
            self._raise_controls()

        def _update_mask(self):
            """输入区域=宠物+可见交互部件；其余屏幕区域点击穿透。"""
            from PySide6.QtGui import QRegion
            r = QRegion(self._pet_hit_rect())   # 输入区=悬停判定区，整个范围都灵敏接收鼠标
            for wdg in (self.icon, self.cube_btn, self.chips, self.input,
                        self.big, self.ctx_menu, self.adopt_btn, self.hint, self.stack):
                if wdg.isVisible():
                    r = r.united(wdg.geometry().adjusted(-4, -4, 4, 4))
            if self.bubble_win.isVisible():   # 气泡掩码扩到摇晃判定区，消除死区
                r = r.united(self.bubble_win.geometry().adjusted(-18, -18, 18, 18))
            if r != self._last_mask:
                self._last_mask = r
                self.setMask(r)

        def _place_overlays(self):
            sp = self.sprite.mapTo(self, QPoint(0, 0))
            pt = sp.y(); px = sp.x(); sw = self.sprite.width(); sh = self.sprite.height()
            W = self.width(); H = self.height()
            def clx(x, w): return max(8, min(x, W - w - 8))
            def cly(y, h): return max(8, min(y, H - h - 8))
            # 按钮放在宠物侧边有空位的一侧（右优先，否则左），绝不压宠物/出屏
            right_x = px + sw + 6
            left_x = px - 62
            if right_x + 56 <= W - 8:
                ix = right_x; side = "right"
            elif left_x >= 8:
                ix = left_x; side = "left"
            else:
                ix = clx(px + sw // 2 - 28, 56); side = "right"
            self.icon.set_side(side)
            iy = cly(pt + 4, 56)
            cy_ = cly(pt + 64, 32)
            self.icon.move(ix, iy)
            self.cube_btn.move(ix, cy_)
            # 快捷回复：流式换行不截断；上方有空间放上方，否则放下方
            cw = max(240, sw + 100)
            cx = clx(px - 40, cw)
            self.chips.relayout(cw)
            ch = self.chips.height()
            chip_y = pt - ch - 10 if pt >= 150 else pt + sh + 40
            self.chips.setGeometry(cx, cly(chip_y, ch), cw, ch)
            in_y = pt - 44 if pt >= 150 else pt + sh + 40
            self.input.setGeometry(cx, cly(in_y, 34), sw + 80, 34)
            self.stack.setGeometry(12, 8, W - 24, max(60, pt - 100))
            self.big.adjustSize()
            self.big.move(clx(px + sw // 2 - self.big.width() // 2, self.big.width()),
                          cly(pt - self.big.height() - 16, self.big.height()))
            # 层级强制：宠物在最下，气泡盖宠物，交互控件在最上（不被宠物遮挡）
            self.pet_col.lower()
            if self.bubble_win.isVisible():
                self.bubble_win.raise_()
            self._raise_controls()

        def _raise_controls(self):
            """强制层级：宠物(最下) < 气泡 < 交互控件(最上)，按钮永不被宠物透明矩形遮挡。"""
            self.pet_col.lower()
            if self.bubble_win.isVisible():
                self.bubble_win.raise_()
            for w in (self.icon, self.cube_btn, self.chips,
                      self.input, self.big, self.ctx_menu):
                if w.isVisible():
                    w.raise_()
            self._update_mask()   # 同步输入/绘制掩码，按钮移动后立即不被裁切

        # ---- 动画导演 ----
        def apply_mode(self):
            if self.mode == "static":
                self.anim.stop(); self.action = self.static_pose; self.frame = 0
                self._update_labels()
            else:
                self.anim.start(100 if self.mode == "lively" else 160)

        def pick_action(self):
            st = state.load()
            mood = emotion.mood_label(st) if st else "calm"
            table = [("idle", 8), ("blink", 2), ("look", 1)] if self.mode == "calm" \
                else WEIGHTS.get(mood, WEIGHTS["calm"])
            from . import actions as _act
            rep = _act.repertoire(st) if st else []
            special = [a for _, a in rep if isinstance(a, dict)]
            self.frame = 0.0
            self.view = "front"
            if special and random.random() < 0.15:
                self.action = random.choice(special)
                self.action_left = random.uniform(2.0, 4.0)
                return
            acts, wts = zip(*table)
            self.action = random.choices(acts, wts)[0]
            lo, hi = DUR.get(self.action, (2, 4))
            self.action_left = random.uniform(lo, hi)

        def tick_anim(self):
            from . import animation
            dt = self.anim.interval() / 1000.0   # 时间驱动，帧率变化不影响动画速度
            _now = time.time()                   # 状态缓存1s：动画决策容忍1s陈旧，省掉每tick读盘
            if _now - getattr(self, "_st_cache_t", 0.0) >= 1.0:
                self._st_cache = state.load()
                self._st_cache_t = _now
            st = getattr(self, "_st_cache", None)
            from .life import day_phase
            _night = day_phase()[0] == "night"
            if self._waiting:
                self.action = "room"            # 等 LLM 时回房间
            elif _night:
                self.action = "night_sleep"     # 深夜睡觉场景，主动对话=0
            elif getattr(self, "_pet_reaction_until", 0) > time.time():
                self.action = self._reaction_action   # 被摸摸 → 开心反应
            elif st and st.get("festival_action") and state.now() < st.get("festival_action_until", 0):
                self.action = st["festival_action"]   # 节日限定动作
            elif st and st.get("outing") and state.now() < st["outing"].get("until", 0):
                self.action = "outing_map"        # 出去玩→地图路径动画
            elif st and st.get("showing_off") and state.now() < st.get("showing_off_until", 0):
                so = st["showing_off"]
                self.action = actions.get_action(st, so) or so   # 自创配方 或 内置动作名
            elif st and st.get("activity"):
                self.action = st["activity"]    # 对话设定的活动，保持静态
            else:
                self.action_left -= dt
                if self.action_left <= 0:
                    self.pick_action()
            clip = animation.get_clip(self.action)
            self.frame += clip.get("speed", 3) * dt   # 时间驱动，平滑播放一段动画
            if clip.get("spin"):                       # 旋转：循环视角模拟转身
                self.view = ["front", "side", "back", "side"][int(self.frame) % 4]
            # 事件驱动层级/掩码（在布局变化处更新），这里只按动作自适应帧率降空闲CPU
            slow = self.action in ("idle", "sleep", "night_sleep", "rest", "lie", "room", "outing_map", "blink")
            if st and st.get("genome"):
                fq = round(self.frame * 2) / 2 if slow else self.frame   # 慢动作半帧量化→更多缓存命中
                self._set_sprite(self._sprite_pm(st, self.action, fq))
            want = 200 if slow else (100 if self.mode == "lively" else 160)
            if self.anim.interval() != want:
                self.anim.setInterval(want)

        # ---- 渲染 ----
        def _set_sprite(self, pm):
            cur = self.sprite.pixmap()
            if cur is None or cur.cacheKey() != pm.cacheKey():
                self.sprite.setPixmap(pm)   # 只有画面真的变了才重绘

        def _sprite_pm(self, st, action, frame=None):
            f = self.frame if frame is None else frame
            grid = None
            if action == "night_sleep":
                from .sprites import render_sleep_scene
                grid = render_sleep_scene(st["genome"], f)
            elif action in ("xmas_tree", "fireworks"):
                from . import scene_hq
                import json as _json
                quality = config.load_config().get("scene_quality", "soft")
                scene = "xmas" if action == "xmas_tree" else "new_year"   # 元旦烟花→跨年大图
                key = (scene, int(f), quality, _json.dumps(st["genome"], sort_keys=True))
                pm = _hq_cache.get(key)
                if pm is None:
                    pm = scene_hq.render_scene(st["genome"], scene, int(f), W * SCALE, quality)
                    if len(_hq_cache) > 24:
                        _hq_cache.clear()
                    _hq_cache[key] = pm
                return pm
            elif action == "outing_map":
                from .sprites import render_map_scene
                o = st.get("outing") or {}
                dur = max(1.0, o.get("until", 0) - o.get("start", 0))
                prog = round((state.now() - o.get("start", 0)) / dur * 50) / 50
                grid = render_map_scene(st["genome"], f, o.get("dest", "缓存森林"), prog)
            if grid is not None:
                return _grid_to_pm(grid)
            return pixmap_for(st, f, action, self.view)

        def _update_labels(self):
            st = state.load()
            if not st or not st.get("genome"):
                self.name.setText("还没有宠物")
                self.adopt_btn.adjustSize()
                sp = self.sprite.mapTo(self, QPoint(0, 0))
                self.adopt_btn.move(sp.x() + self.sprite.width() // 2 - self.adopt_btn.width() // 2, sp.y() + 40)
                self.adopt_btn.show(); self.adopt_btn.raise_()
                return
            self.adopt_btn.hide()
            act = st.get("activity")
            fa = st.get("festival_action")
            from .life import day_phase
            if self._waiting:
                action = "room"
            elif day_phase()[0] == "night":
                action = "night_sleep"
            elif fa and state.now() < st.get("festival_action_until", 0):
                action = fa
            elif st.get("showing_off") and state.now() < st.get("showing_off_until", 0):
                action = actions.get_action(st, st["showing_off"]) or self.action
            elif act:
                action = act
            elif self.mode == "static":
                action = self.static_pose
            else:
                action = self.action
            self._set_sprite(self._sprite_pm(st, action))
            from . import net
            self.unread = sum(1 for m in self._messages if m != "…")
            knock_n = len(net.knocks())
            tag = f" 🔔{knock_n}" if knock_n else ""
            if self.unread:
                tag += f" 💬{self.unread}"
            if st.get("pending_request"):
                tag += " ❓"
            if st.get("sleeping"):
                tag += " 💤"
            self.name.setText(f"{st['name']} · Lv{st['level']}{tag}")
            if (knock_n or self.unread) and not self.stack.isVisible():
                self.hint.setText(f"🔔{knock_n}" if knock_n else f"💬{self.unread}")
                self.hint.adjustSize()
                sp = self.sprite.mapTo(self, QPoint(0, 0))
                self.hint.move(sp.x() + self.sprite.width() - self.hint.width() - 4,
                               sp.y() - self.hint.height() + 8)
                self.hint.show(); self.hint.raise_()
            else:
                self.hint.hide()
            self._raise_controls()

        def refresh(self):
            self._update_labels()

        def poll_files(self):
            with state.locked():
                st = state.load()
                machine = False
                if not st:
                    st = events.machine_cursor_st(); machine = True
                msgs = events.pending(st, "desktop")
                if msgs:
                    self.last_msg = msgs[-1]
                    for m in msgs:                 # 全部入队，不丢失
                        if m.get("text"):
                            self._messages.append(m["text"])
                    self._messages = self._messages[-100:]
                    events.advance(st, "desktop")
                    if machine:
                        events.save_machine_cursors(st)
                    else:
                        state.save(st)
            self._update_labels()

        def life_tick(self):
            from .cli import _daemon_alive
            if _daemon_alive():
                return
            def work():
                with state.locked():
                    st = state.load()
                    if st and st.get("genome"):
                        life.tick(st, config.load_config())
                        state.save(st)
            threading.Thread(target=work, daemon=True).start()

        # ---- 气泡堆叠 ----
        def add_message(self, text, who):
            if not text:
                return
            self._messages.append(text)
            self._messages = self._messages[-100:]   # 保留全部消息，晃动可逐条查看
            self._show_bubble_side(self._messages)
            self.icon.show()
            self._update_labels()

        def _show_bubble_side(self, msgs):
            msgs = [m for m in msgs if m]
            if not msgs:
                self.bubble_win.hide(); return
            self.bubble_win.set_messages(msgs, "left")   # 窗口内子部件，宠物左侧
            self.bubble_win.show(); self.bubble_win.raise_()
            self._place_bubble()
            self._raise_controls()
            self._update_mask()

        def _clear_thinking(self):
            if self._messages and self._messages[-1] == "…":
                self._messages.pop()

        def show_chat(self):
            self.stack.show(); self.icon.show(); self.cube_btn.show()
            self._place_overlays()
            self.stack.raise_(); self.icon.raise_(); self.cube_btn.raise_()

        def hide_chat(self):
            self.stack.hide(); self.icon.hide(); self.chips.hide(); self.input.hide()
            self.cube_btn.hide(); self.big.hide()
            self.bubble_win.hide()
            if hasattr(self, "ctx_menu"):
                self.ctx_menu.hide()
            self._pet_hover = False
            self._set_keyboard(0)
            self._update_mask()

        def _hide_chips(self):
            self.chips.hide()
            self._update_mask()

        # ---- 图标 / 快捷回复 / 输入 ----
        def rebuild_chips(self):
            while self.chips.lay.count():
                item = self.chips.lay.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            st = state.load()
            if st and st.get("pending_request"):
                for label, ok in (("答应你！", True), ("这次不行哦", False)):
                    btn = QPushButton(label); btn.setStyleSheet(CHIP)
                    btn.clicked.connect(lambda _=False, a=ok: self.answer(a))
                    self.chips.lay.addWidget(btn)
            else:
                for q in self.last_quick[:3]:
                    if q in ("答应你！", "这次不行哦"):
                        continue   # 需求专用选项，无需求时不显示
                    btn = QPushButton(q); btn.setStyleSheet(CHIP)
                    btn.clicked.connect(lambda _=False, t=q: self.quick_click(t))
                    self.chips.lay.addWidget(btn)
            self.chips.relayout(self.chips.width() if self.chips.width() > 0 else 260)

        def on_icon_enter(self):
            self.rebuild_chips()
            self.chips.show(); self.chips.raise_()
            self.hide_chips_timer.stop()
            self._update_mask()

        def cancel_hide_chips(self):
            self.hide_chips_timer.stop()

        def on_icon_leave(self):
            self.hide_chips_timer.start(450)

        # ---- 气泡卡片交互：悬停→快捷回复；摇掉前卡→看下一条 ----
        def on_bubble_enter(self):
            st = state.load()
            key = (bool(st and st.get("pending_request")), tuple(self.last_quick[:3]))
            if key != getattr(self, "_chips_key", None) or not self.chips.isVisible():
                self.rebuild_chips()
                self._chips_key = key
            bw = self.bubble_win
            cw = min(self.width() - 16, max(240, bw.width() + 80))
            self.chips.relayout(cw)
            ch = self.chips.height()
            self.chips.setGeometry(max(8, min(bw.x(), self.width() - cw - 8)),
                                   max(4, bw.y() - ch - 6), cw, ch)
            self.chips.show(); self.chips.raise_()
            self.hide_chips_timer.stop()
            self._update_mask()

        def on_bubble_leave(self):
            self.hide_chips_timer.start(450)

        def _pop_front_message(self):
            if os.environ.get("PET_BUBBLE_DEBUG"):
                with open(os.path.join(tempfile.gettempdir(), "bubble_debug.log"), "a", encoding="utf-8") as f:
                    f.write(f"{time.time():.3f} pop msgs={self._messages}\n")
            if self._messages:
                self._messages.pop()
            if self._messages:
                self._show_bubble_side(self._messages)
            else:
                self.bubble_win.hide()
            self._update_labels()

        def _set_keyboard(self, mode):
            set_layer_keyboard(self, mode)

        def _hide_input(self, save=True):
            if save:
                self._input_draft = self.input.text()   # 保存草稿，下次打开还在
            self.input.hide()
            self._set_keyboard(0)
            self._update_mask()

        def _focus_changed(self, old, new):
            # 输入框失焦（点击别处）→收起并保存草稿；点聊天按钮本身交给 toggle 处理
            if self.input.isVisible() and new is not self.input and new is not self.icon:
                self._hide_input(save=True)
            self.maybe_hide()

        def toggle_input(self):
            if self.input.isVisible():
                self._hide_input(save=True)    # 收起→保存草稿
            else:
                self.chips.hide()
                self.input.setText(self._input_draft)   # 恢复上次草稿
                self.input.show(); self.input.raise_()
                self._set_keyboard(1)          # 展开→允许键盘输入
                self.activateWindow()
                self.input.setFocus(Qt.MouseFocusReason)
                self.input.activateWindow()
                self.input.setCursorPosition(len(self.input.text()))
            self._update_mask()

        def send_input(self):
            text = self.input.text().strip()
            if text:
                self._input_draft = ""         # 已发送→清空草稿
                self.input.clear()
                self._hide_input(save=False)
                self.send(text)

        def send(self, text):
            if self.busy:
                return
            self.busy = True
            from . import animation
            matched = animation.match_action(text)
            if matched:                          # 说到动作→立即表演，无需进房间准备
                self._waiting = False
                self.action = matched; self.frame = 0.0
            else:
                self._waiting = True
                self.action = "room"
            self.chips.hide(); self.big.hide()
            # 不回显用户输入，思考占位→宠物回应作为最后一条（历史仍记录用户的话）
            self._messages.append("…")
            self._show_bubble_side(self._messages)
            def work():
                from .chat import reply
                from . import life
                with state.locked():
                    st = state.load()
                    if any(k in text for k in life.EXPLORE_WORDS):
                        r = life.explore(st)          # 宠物自己去探险找乐子
                    else:
                        r = reply(st, text, want_quick=True)
                    state.save(st)
                self.chat_done.emit(r["bubbles"], r["quick_replies"], r.get("quick_tree", []))
            threading.Thread(target=work, daemon=True).start()

        def on_chat_done(self, bubbles, quick, tree):
            self.busy = False
            self._waiting = False
            self._clear_thinking()
            self.last_quick = quick
            self.last_tree = tree or []
            self._chips_key = None
            for b in bubbles:
                self.add_message(b, "pet")
            self._update_labels()
            QTimer.singleShot(1200, self.maybe_hide)

        def quick_click(self, label):
            """点快捷回复：优先用上一次LLM预生成的回应，零延迟；无预生成才实时调用。"""
            node = next((n for n in self.last_tree if n.get("label") == label), None)
            if not (node and node.get("reply")):
                self.send(label)
                return
            # 快捷回复不回显用户点击，直接显示宠物预生成回应→最后一条始终是宠物的话
            for b in node["reply"]:
                self.add_message(b, "pet")
            self.last_quick = [n["label"] for n in node.get("quick_replies", [])]
            self.last_tree = node.get("quick_replies", [])
            self._chips_key = None
            def work():
                with state.locked():
                    st = state.load()
                    from .chat import _append_history
                    _append_history("user", label)
                    _append_history("pet", " ".join(node["reply"]))
                    st["last_chat_at"] = state.now()
                    st["chat_count"] = st.get("chat_count", 0) + 1
                    st["bonus_energy"] = st.get("bonus_energy", 0) + 0.5
                    from . import emotion
                    from .chat import note_reply_choice
                    note_reply_choice(st, label)          # 记住用户常点哪类回复
                    st["last_quick_labels"] = self.last_quick
                    emotion.cheer(st, 0.1, 0, cause="用户点快捷回复陪我")
                    state.save(st)
            threading.Thread(target=work, daemon=True).start()
            self.rebuild_chips()
            if self.last_quick:
                self.chips.show(); self.chips.raise_()
            self._update_labels()

        def answer(self, accept):
            def work():
                with state.locked():
                    st = state.load()
                    if not st.get("pending_request"):
                        return   # 需求已过期/不存在→静默，不弹"没有待回应需求"
                    from .chat import note_reply_choice
                    note_reply_choice(st, "答应你！" if accept else "这次不行哦")
                    line = emotion.respond(st, accept)
                    state.save(st)
                self.request_done.emit(line)
            threading.Thread(target=work, daemon=True).start()

        def maybe_hide(self):
            if not self.hovering and not self.pinned and not self.input.hasFocus() and not self.busy:
                self.hide_chat()

        def _pet_hit_rect(self):
            # 悬停判定区：整个宠物列(含名字)+宽裕边距，比精灵矩形更大更好碰
            return self.pet_col.geometry().adjusted(-20, -20, 20, 20)

        def _over_pet(self, pos):
            if pos is None:
                return True
            return self._pet_hit_rect().contains(pos)

        def _toggle_debug(self):
            self._debug_bounds = not getattr(self, "_debug_bounds", False)
            if self._debug_bounds:
                self._debug_timer.start(100)
            else:
                self._debug_timer.stop()
            self.update()

        def paintEvent(self, e):
            if not getattr(self, "_debug_bounds", False):
                return
            from PySide6.QtGui import QPainter, QColor, QPen
            p = QPainter(self)
            f = p.font(); f.setPointSize(8); p.setFont(f)
            def box(rect, color, label):
                p.setPen(QPen(QColor(color), 1.5, Qt.DashLine)); p.setBrush(Qt.NoBrush)
                p.drawRect(rect)
                p.setPen(QColor(color)); p.drawText(rect.x() + 2, rect.y() + 10, label)
            box(self._pet_hit_rect(), "#00e676", "hover判定")
            box(self.mask().boundingRect(), "#e040fb", "input掩码")
            box(self.pet_col.geometry(), "#40c4ff", "pet_col")
            sp = self.sprite.mapTo(self, QPoint(0, 0))
            box(QRect(sp.x(), sp.y(), self.sprite.width(), self.sprite.height()), "#ffee58", "sprite")
            if self.bubble_win.isVisible():
                box(self.bubble_win.geometry(), "#ff80ab", "bubble")
            for w, name in ((self.icon, "icon"), (self.input, "input"), (self.chips, "chips")):
                if w.isVisible():
                    box(w.geometry(), "#ffab40", name)
            p.end()

        def show_big(self, text):
            self._show_bubble_side([text])

        def enterEvent(self, e):
            self.hovering = True
            if self._over_pet(e.pos() if e else None):
                self._pet_hover_start()

        def _pet_hover_start(self):
            if self._pet_hover:
                return
            self._pet_hover = True
            st = state.load()
            if not st:
                return
            # 悬停宠物 → 显示对话按钮（只有悬停才显示选项）
            self.icon.show()
            self._place_overlays()
            self.icon.raise_()
            # 宠物有话说 → 大气泡
            if st.get("pending_request"):
                self.show_big("❓ " + st["pending_request"]["text"])
                self.last_quick = ["答应你！", "这次不行哦"]
            elif self.last_msg:
                self.last_quick = self.last_msg.get("quick_replies") or []
                self._show_bubble_side(self._messages)
                self.last_msg = None
            elif self._messages:
                self._show_bubble_side(self._messages)
            else:
                self.bubble_win.hide()
            self._update_labels()
            self._pet_react()          # hover = 摸摸

        def _pet_hover_end(self):
            self._pet_hover = False
            QTimer.singleShot(600, self._maybe_hide_options)

        def _maybe_hide_options(self):
            # 鼠标移出宠物→收起按钮（钉住只保留气泡，不再保留按钮）
            if self._pet_hover or self.input.hasFocus():
                return
            pos = self.mapFromGlobal(QCursor.pos())
            for wdg in (self.icon, self.cube_btn, self.chips, self.input):
                if wdg.isVisible() and wdg.geometry().contains(pos):
                    return   # 鼠标在按钮/快捷回复上 → 保留，方便点击
            self.icon.hide(); self.cube_btn.hide(); self.chips.hide()
            self._update_mask()

        def _pet_react(self):
            """被摸摸：开心小动作 + 心情上升（节流）+ 偶尔撒娇一句（本地，不耗 token）"""
            now = time.time()
            self._pet_reaction_until = now + 1.8
            self._reaction_action = random.choice(["wag", "wag", "hop", "sparkle", "wave"])
            self.frame = 0.0
            if now - self._last_pet_cheer > 20:
                self._last_pet_cheer = now
                def work():
                    with state.locked():
                        st = state.load()
                        if st:
                            emotion.cheer(st, 0.05, energy=0, cause="被摸摸")
                            st["pet_count"] = st.get("pet_count", 0) + 1
                            state.save(st)
                threading.Thread(target=work, daemon=True).start()
            if now - self._last_pet_line > 90 and random.random() < 0.5:
                self._last_pet_line = now
                self.show_big(random.choice(PET_LINES))

        def leaveEvent(self, e):
            self.hovering = False
            if self._pet_hover:
                self._pet_hover_end()
            QTimer.singleShot(600, self._maybe_hide_options)   # 离开窗口也收按钮
            QTimer.singleShot(600, self.maybe_hide)

        # ---- 交互（layer-shell 用边距拖动）----
        def mousePressEvent(self, e):
            if e.button() == Qt.LeftButton:
                self._press_pos = e.pos()
                self._drag_off = e.pos() - self.pet_col.pos()
                self._dragging = self._over_pet(e.pos())   # 按在宠物上才拖
                self.ctx_menu.hide(); self._update_mask()
            elif e.button() == Qt.RightButton:
                self._show_ctx_menu(e.pos())

        def mouseMoveEvent(self, e):
            if not (e.buttons() & Qt.LeftButton):
                over = self._over_pet(e.pos())
                if over and not self._pet_hover:
                    self._pet_hover_start()
                elif not over and self._pet_hover:
                    self._pet_hover_end()
            if getattr(self, "_dragging", False) and (e.buttons() & Qt.LeftButton):
                np = e.pos() - self._drag_off            # 纯客户端移动，零合成器往返
                cw, ch = self.pet_col.width(), self.pet_col.height()
                self._pet_x = max(0, min(np.x(), self.width() - cw))
                self._pet_y = max(0, min(np.y(), self.height() - ch))
                self.pet_col.move(self._pet_x, self._pet_y)
                self._place_overlays()
                self._place_bubble()
                self._update_mask()

        def mouseReleaseEvent(self, e):
            if e.button() == Qt.LeftButton:
                moved = (e.pos() - self._press_pos).manhattanLength() >= 5
                was_drag = self._dragging and moved
                self._dragging = False
                if was_drag:
                    save_cfg(pos=[self._pet_x, self._pet_y])   # 记住位置
                elif not moved:
                    self.pinned = not self.pinned   # 点击（非拖动）→ 钉住/收起
                    if self.pinned:
                        self.enterEvent(e)
                    else:
                        self.maybe_hide()

        def _build_ctx_menu(self):
            from PySide6.QtWidgets import QFrame
            self.ctx_menu = QFrame(self)
            self.ctx_menu.setStyleSheet(
                "QFrame#ctxm {background:rgba(255,255,255,245); border:2px solid #ffb3c6; border-radius:12px;}")
            self.ctx_menu.setObjectName("ctxm")
            lay = QVBoxLayout(self.ctx_menu); lay.setContentsMargins(6, 6, 6, 6); lay.setSpacing(2)
            def btn(text, fn):
                b = QPushButton(text)
                b.setStyleSheet("QPushButton{background:transparent; border:none; color:#4a3b45;"
                                "font-size:12px; padding:5px 10px; text-align:left; border-radius:7px;}"
                                "QPushButton:hover{background:#ffe3ec;}")
                b.clicked.connect(lambda: (fn(), self.ctx_menu.hide(), self._update_mask()))
                lay.addWidget(b)
            btn("🖐 摸摸头", lambda: self.send("摸摸你的头"))
            btn("🧊 3D 预览", lambda: __import__("subprocess").Popen(_voxel_argv()))
            btn("✨ 特写", self._cycle_closeup)
            btn("🔄 视角", self._cycle_view)
            btn("🎬 动画模式", self._cycle_anim)
            btn("🎀 装扮", self._cycle_wear)
            btn("🐞 调试边界", self._toggle_debug)
            btn("✕ 退出", QApplication.quit)
            self.ctx_menu.hide()

        def _show_ctx_menu(self, pos):
            self.ctx_menu.adjustSize()
            mw = self.ctx_menu.width(); mh = self.ctx_menu.height()
            x = max(4, min(pos.x() - mw - 8, self.width() - mw - 4))
            y = max(4, min(pos.y() - mh // 2, self.height() - mh - 4))
            self.ctx_menu.move(x, y)
            self.ctx_menu.show(); self.ctx_menu.raise_()
            self._update_mask()

        def _cycle_closeup(self):
            from .sprites import render_closeup
            order = ["face", "eyes", "wings"]
            self._cu_idx = (getattr(self, "_cu_idx", -1) + 1) % 3
            st = state.load()
            grid = render_closeup(st["genome"], order[self._cu_idx])
            img = QImage(rgba_bytes(grid), 64, 64, 64 * 4, QImage.Format_RGBA8888)
            self.big.setPixmap(QPixmap.fromImage(img.scaled(220, 220, Qt.KeepAspectRatio, Qt.FastTransformation)))
            self.big.setStyleSheet("background:transparent; border:none;")
            self.big.show(); self.big.raise_()
            self._update_mask()

        def _cycle_view(self):
            order = ["front", "back", "side"]
            self.view = order[(order.index(self.view) + 1) % 3]
            self._update_labels()

        def _cycle_anim(self):
            order = ["lively", "calm", "static"]
            self.mode = order[(order.index(self.mode) + 1) % 3]
            save_cfg(animation=self.mode); self.apply_mode()

        def _cycle_wear(self):
            st = state.load()
            ward = st.get("wardrobe", ["none"])
            cur = st.get("accessory", "none")
            nxt = ward[(ward.index(cur) + 1) % len(ward)] if cur in ward else ward[0]
            with state.locked():
                s2 = state.load(); s2["accessory"] = nxt; state.save(s2)
            self._update_labels()

        def contextMenuEvent(self, e):
            self._show_ctx_menu(e.pos())

    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(config.DATA_DIR / "icon.png")))
    app.setApplicationName("pet-desktop")
    app.setDesktopFileName("pet-desktop")   # Wayland app_id，供 KWin 规则匹配
    app.setQuitOnLastWindowClosed(True)
    try:
        from PySide6.QtGui import QGuiApplication
        with open(os.path.join(tempfile.gettempdir(), "pet_appid.log"), "w", encoding="utf-8") as f:
            f.write(f"desktopFileName={QGuiApplication.desktopFileName()}\n")
            f.write(f"applicationName={QGuiApplication.applicationName()}\n")
            f.write(f"platformName={QGuiApplication.platformName()}\n")
    except Exception as e:
        pass
    from . import compositor
    backend = compositor.detect()
    if backend == "wayland":
        setup_kwin_keepabove()
    w = PetWindow()
    if backend == "layer-shell":
        w.winId()
        configure_layer_shell(w, side_anchor=15, margins=(0, 0, 0, 0))   # 四边锚定=铺满屏幕
    elif backend == "x11":
        w.winId()
        compositor.x11_keep_above(w)
    elif backend == "windows":
        w.winId()
        _win_noactivate(w, True)   # 平时不抢焦点；打字时 _set_keyboard(1) 临时解除
    w.show()
    # 任务栏托盘图标（悬浮窗控制）
    from PySide6.QtWidgets import QSystemTrayIcon
    tray = QSystemTrayIcon(QIcon(str(config.DATA_DIR / "icon.png")))
    tray.setToolTip("Console Pet 🐾")
    tmenu = QMenu()
    tmenu.addAction("显示/隐藏宠物", lambda: w.setVisible(not w.isVisible()))
    tmenu.addAction("领养中心", w.open_adopt)
    tmenu.addAction("🧊 3D 预览", lambda: __import__("subprocess").Popen(_voxel_argv()))
    tmenu.addSeparator()
    tmenu.addAction("退出", app.quit)
    tray.setContextMenu(tmenu)
    tray.activated.connect(lambda r: w.show() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.show()
    w._tray = tray
    _pin_tray_to_panel(os.getpid())

    QTimer.singleShot(2500, lambda: threading.Thread(
        target=life.check_setup_warnings, daemon=True).start())   # 首启即提醒配置（无需宠物）
    def _first_run_guide():
        if not state.load():
            iss = life.setup_issues()
            if iss:
                w.show_big("⚙️ " + iss[0][1])   # 未孵化时直接可见的配置指引（一次性）
    QTimer.singleShot(3200, _first_run_guide)
    from .desktop_debug import install_hooks
    install_hooks(w, app)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
