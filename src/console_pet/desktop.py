"""Desktop pet: frameless translucent always-on-top widget.

聊天 UI：宠物上方堆叠多个美观小气泡（每条一个消息，可重叠，宠物一次可连发1~2条）；
输入是一个图标按钮——悬停图标弹出快捷回复（点击直发），点击图标展开输入框。
定位：窗口固定尺寸 + 底部 stretch，宠物位置恒定不跳。心情隐藏，💬 提示有话说。
"""
from __future__ import annotations
import os, random, sys, threading, time

WIN_W, WIN_H = 520, 480

PET_LINES = ["嘿嘿，好舒服～(｡•ᴗ•｡)", "蹭蹭～最喜欢被摸摸了！", "咕噜咕噜……",
             "再摸一下嘛～", "尾巴要摇成螺旋桨啦！", "唔……头顶暖暖的 ☁️"]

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
        txt = open(cfg).read()
        if sni in txt:
            return
        # 在 systemtray 的 extraItems 行追加
        def add(m):
            line = m.group(0)
            return line + "," + sni if sni not in line else line
        txt2 = re.sub(r"extraItems=[^\n]*", add, txt, count=1)
        if txt2 != txt:
            open(cfg, "w").write(txt2)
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
    keyboard: 0=不抢焦点 1=按需(点击可输入)。"""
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
    """拖动快速路径：只改边距，不重设 layer/anchors/size。"""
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
    """0=不抢焦点 1=按需(输入框可打字)。"""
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
        with open(path, "w") as f:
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
                                   QPushButton)
    from . import state, animation, config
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
            self.action = os.environ.get("PET_VOXEL_ACTION", "idle"); self.anim_t = 0.0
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
            self._render()
        def set_action(self, a):
            self.action = a; self.anim_t = 0.0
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
            if self.action in ("turn", "spin") or clip.get("spin"):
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
    if os.environ.get("PET_VOXEL_SCREENSHOT"):
        def _g():
            w.grab().save(os.environ["PET_VOXEL_SCREENSHOT"]); app.quit()
        QTimer.singleShot(1500, _g)
    sys.exit(app.exec())


def main():
    platform_tweaks()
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

    def pixmap_for(st, frame, action, view="front"):
        cfg = config.load_config()
        prog = min(1.0, st["energy"] / max(0.1, cfg["egg_hatch_energy"]))
        from .outfits import get_outfits
        grid = render_pet(st["genome"], st["stage"], frame=frame,
                          accessory=st.get("accessory", "none"), egg_progress=prog, action=action,
                          outfit=get_outfits().get(st.get("outfit")), view=view)
        img = QImage(rgba_bytes(grid), W, H, W * 4, QImage.Format_RGBA8888)
        return QPixmap.fromImage(img.scaled(W * SCALE, H * SCALE,
                                            Qt.KeepAspectRatio, Qt.FastTransformation))

    class BubbleWindow(QWidget):
        """宠物窗口内的气泡子部件：卡片向右下堆叠（前泡显文字，后泡露边缘）+尾巴+爪印。
        交互：鼠标悬停卡片→快捷回复；在卡片上来回摇晃（有幅度）→"扔掉"前卡看下一条。"""
        MIN_STROKE = 16      # 单次摆动最小幅度(px)，更小也算，更灵敏
        NEED_REVS = 2        # 需要 2 次方向反转（→←→ 来回摇）
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setMouseTracking(True)
            self.side = "left"; self.n = 1
            self.bx = 0; self.by = 0; self.bw = 0; self.bh = 0
            self.label = QLabel(self)
            self.label.setWordWrap(True); self.label.setMaximumWidth(220)
            self.label.setStyleSheet("color:#4a3b45; font-size:13px; background:transparent;")
            self.paw = QLabel("🐾", self)
            self.paw.setStyleSheet("font-size:13px; background:transparent;")
            self._throwing = False; self._throw_t = 0.0
            self._throw_timer = QTimer(self); self._throw_timer.timeout.connect(self._throw_step)
            self._reset_shake()
            self.hide()
        def _reset_shake(self):
            self._shake_dir = 0; self._shake_acc = 0; self._shake_revs = 0
            self._shake_last_t = 0.0; self._last_x = None
            self._shake_speed = 0.0; self._stroke_t0 = 0.0
        def _front_rect(self):
            from PySide6.QtCore import QRect
            return QRect(self.bx, self.by, self.bw, self.bh)
        def set_messages(self, msgs, side="left"):
            if os.environ.get("PET_BUBBLE_DEBUG"):
                with open("/tmp/bubble_debug.log", "a") as f:
                    f.write(f"{time.time():.3f} set_messages n={len(msgs)} throwing={self._throwing} msgs={msgs}\n")
            if self._throwing:                     # 新消息到来→取消扔卡动画
                self._throw_timer.stop(); self._throwing = False
                self.label.show(); self.paw.show()
            self._reset_shake()
            msgs = [m for m in msgs if m]          # 过滤空消息，绝不渲染空框
            if not msgs:
                self.hide(); return
            self.side = side; self._msgs = list(msgs); self.n = max(1, min(len(msgs), 3))
            self.label.setText(msgs[-1])
            self.label.adjustSize()
            lw = self.label.width(); lh = self.label.height()
            pad = 12; offx = (self.n - 1) * 10; offy = (self.n - 1) * 7
            self.bw = lw + pad * 2; self.bh = lh + pad * 2
            W = self.bw + offx + 32      # 留足尾巴(13)+爪印，两侧都不裁切
            H = self.bh + offy + 8
            self.setFixedSize(W, H)
            self.bx = 16                 # 固定左边距，容纳左侧爪印/尾巴
            self.by = 0
            self.label.move(self.bx + pad, self.by + pad)
            if side == "left":
                self.paw.move(self.bx - 15, self.by + 2)
            else:
                self.paw.move(self.bx + self.bw + 2, self.by + 2)
            self.update()
        # ---- 悬停→快捷回复 / 摇晃→扔卡 ----
        def enterEvent(self, e):
            if self._front_rect().contains(e.pos()) and self.n >= 1:
                self.parent().on_bubble_enter()
        def leaveEvent(self, e):
            # 短暂划出不立即重置（靠1.2s超时重置），保留摇晃进度
            self.parent().on_bubble_leave()
        def mouseMoveEvent(self, e):
            if self._throwing:
                return
            pos = e.pos()
            if not self.rect().adjusted(-14, -14, 14, 14).contains(pos):  # 整个气泡+宽裕边距，更灵敏
                self._reset_shake()
                return
            self.parent().on_bubble_enter()        # 在卡片上→显示快捷回复
            now = time.time()
            if self._last_x is None:
                self._last_x = pos.x(); self._stroke_t0 = now; self._shake_last_t = now; return
            dx = pos.x() - self._last_x
            self._last_x = pos.x()
            if abs(dx) < 1:
                return
            if now - self._shake_last_t > 1.2:     # 停顿太久→重新计数
                self._shake_dir = 0; self._shake_acc = 0; self._shake_revs = 0; self._stroke_t0 = now
            self._shake_last_t = now
            d = 1 if dx > 0 else -1
            if self._shake_dir == 0:
                self._shake_dir = d; self._shake_acc = abs(dx); self._stroke_t0 = now
            elif d == self._shake_dir:
                self._shake_acc += abs(dx)
            else:
                if self._shake_acc >= self.MIN_STROKE:
                    self._shake_revs += 1
                    dur = max(0.03, now - self._stroke_t0)
                    self._shake_speed = max(self._shake_speed, self._shake_acc / dur)  # px/s
                self._shake_dir = d; self._shake_acc = abs(dx); self._stroke_t0 = now
            if self._shake_revs >= self.NEED_REVS and self._shake_acc >= self.MIN_STROKE:
                dur = max(0.03, now - self._stroke_t0)
                spd = max(self._shake_speed, self._shake_acc / dur)
                self.throw_front(self._shake_dir, max(0.7, min(2.6, spd / 450.0)))  # 方向+速度
        def throw_front(self, direction=-1, speed=1.0):
            if os.environ.get("PET_BUBBLE_DEBUG"):
                with open("/tmp/bubble_debug.log", "a") as f:
                    f.write(f"{time.time():.3f} throw_front n={self.n} dir={direction} spd={speed:.2f}\n")
            if self._throwing:
                return
            self._throwing = True; self._throw_t = 0.0
            self._throw_dir = direction; self._throw_speed = speed   # 往哪晃往哪飞，晃越快飞越快
            self.label.hide(); self.paw.hide()
            self._reset_shake()
            self._throw_timer.start(25)
        def _throw_step(self):
            self._throw_t += 0.08 * getattr(self, "_throw_speed", 1.0)
            if self._throw_t >= 1.0:
                self._throw_timer.stop(); self._throwing = False
                self.label.show(); self.paw.show()
                self.parent()._pop_front_message()
                return
            self.update()
        def paintEvent(self, e):
            from PySide6.QtGui import QPainter, QColor, QPen
            from PySide6.QtCore import QRectF, QPointF
            p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
            for i in range(self.n - 1, 0, -1):           # 后层向右下堆叠，右/下边缘清晰分开
                ox = self.bx + i * 10; oy = self.by + i * 7
                p.setBrush(QColor(255, 240, 245, 220)); p.setPen(QPen(QColor("#ffb3c6"), 1.5))
                p.drawRoundedRect(QRectF(ox, oy, self.bw, self.bh), 13, 13)
            t = self._throw_t if self._throwing else 0.0
            p.save()
            if t > 0:                                    # 前卡被摇飞：左上抛出+旋转+淡出
                cx = self.bx + self.bw / 2; cy = self.by + self.bh / 2
                d = getattr(self, "_throw_dir", -1); sp = getattr(self, "_throw_speed", 1.0)
                p.translate(cx + d * 160 * t * sp, cy - 70 * t)
                p.rotate(d * 20 * t)
                p.translate(-cx, -cy)
                p.setOpacity(1.0 - t)
            p.setBrush(QColor(255, 255, 255, 245)); p.setPen(QPen(QColor("#ffb3c6"), 2))
            p.drawRoundedRect(QRectF(self.bx, self.by, self.bw, self.bh), 13, 13)
            p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 245))
            cy = self.by + self.bh / 2
            if self.side == "left":                       # 尾巴朝右指宠物
                tx = self.bx + self.bw
                p.drawPolygon([QPointF(tx, cy - 8), QPointF(tx + 13, cy), QPointF(tx, cy + 8)])
            else:
                tx = self.bx
                p.drawPolygon([QPointF(tx, cy - 8), QPointF(tx - 13, cy), QPointF(tx, cy + 8)])
            if self._throwing:                            # 飞走的卡片上仍显示文字（含首帧，防空框）
                p.setPen(QColor("#4a3b45"))
                f = p.font(); f.setPointSize(10); p.setFont(f)
                p.drawText(QRectF(self.bx + 12, self.by + 12, self.bw - 24, self.bh - 24),
                           Qt.TextWordWrap, self.label.text())
            if self.n > 1 and not self._throwing:         # 提示：可以摇掉前卡看下一条
                p.setPen(QColor("#c9a0b0"))
                f = p.font(); f.setPointSize(8); p.setFont(f)
                p.drawText(QRectF(self.bx + 6, self.by + self.bh - 15, self.bw - 12, 13),
                           Qt.AlignRight | Qt.AlignVCenter, "↔ 摇一摇扔掉")
            p.restore()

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
            self.setFixedSize(400, 560)
            self.setStyleSheet("background:#fff7fa;")
            self.desc_parts = []; self.photo = None; self.design = None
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
            self.design = self._design_full(" ".join(self.desc_parts), self.photo)
            self._show_design()

        def regen(self):
            if not self._use_regen():
                self._set_clerk("哎呀，今天的小家伙都看够啦～店长要去进货了，明天再来挑吧！(＞人＜)")
                self._update_remain()
                return
            self._set_clerk("好嘞，我再给你介绍一只…")
            QApplication.processEvents()
            self.design = self._design_full(" ".join(self.desc_parts), self.photo)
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

    class IconBtn(QPushButton):
        def __init__(self, win):
            super().__init__(win)
            self.win = win
            self.setFixedSize(56, 56)
            self.setStyleSheet("QPushButton{background:transparent; border:none;}"
                               "QPushButton:hover{background:rgba(255,209,224,120); border-radius:28px;}")
            self._side = None
            self.set_side("right")
        def set_side(self, side):
            if side == self._side:
                return
            self._side = side
            from .sprites import render_chat_icon
            tail = "left" if side == "right" else "right"   # 尖尖朝向宠物
            grid = render_chat_icon(tail)
            img = QImage(rgba_bytes(grid), 16, 16, 64, QImage.Format_RGBA8888)
            pm = QPixmap.fromImage(img.scaled(54, 54, Qt.KeepAspectRatio, Qt.FastTransformation))
            self.setIcon(QIcon(pm)); self.setIconSize(QSize(54, 54))
        def enterEvent(self, e):
            self.win.on_icon_enter()
        def leaveEvent(self, e):
            self.win.on_icon_leave()

    class FlowLayout(QLayout):
        """自动换行布局：每个芯片按文字实际宽度摆放，放不下换行，不截断。"""
        def __init__(self, parent=None, margin=0, spacing=6):
            super().__init__(parent)
            self.setContentsMargins(margin, margin, margin, margin)
            self._spacing = spacing; self._items = []
        def addItem(self, item): self._items.append(item)
        def count(self): return len(self._items)
        def itemAt(self, i): return self._items[i] if 0 <= i < len(self._items) else None
        def takeAt(self, i): return self._items.pop(i) if 0 <= i < len(self._items) else None
        def expandingDirections(self): return Qt.Orientations(0)
        def hasHeightForWidth(self): return True
        def heightForWidth(self, w): return self._do(QRect(0, 0, w, 0), True)
        def setGeometry(self, rect): super().setGeometry(rect); self._do(rect, False)
        def sizeHint(self): return self.minimumSize()
        def minimumSize(self):
            sz = QSize()
            for it in self._items: sz = sz.expandedTo(it.minimumSize())
            m = self.contentsMargins()
            return sz + QSize(m.left() + m.right(), m.top() + m.bottom())
        def _do(self, rect, test):
            m = self.contentsMargins()
            eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
            x, y, lh = eff.x(), eff.y(), 0
            for it in self._items:
                w = it.sizeHint().width(); h = it.sizeHint().height()
                if x + w > eff.right() + 1 and lh > 0:
                    x = eff.x(); y += lh + self._spacing; lh = 0
                if not test: it.setGeometry(QRect(QPoint(x, y), QSize(w, h)))
                x += w + self._spacing; lh = max(lh, h)
            return y + lh - rect.y() + m.bottom()

    class ChipsBox(QWidget):
        def __init__(self, win):
            super().__init__(win)
            self.win = win
            self.lay = FlowLayout(self, margin=0, spacing=6)
        def relayout(self, width):
            self.setFixedWidth(width)
            self.setFixedHeight(max(34, self.lay.heightForWidth(width)))
        def enterEvent(self, e):
            self.win.cancel_hide_chips()
        def leaveEvent(self, e):
            self.win.on_icon_leave()

    class PetWindow(QWidget):
        chat_done = Signal(list, list, list)
        request_done = Signal(str)

        def __init__(self):
            super().__init__()
            self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
            # 不抢焦点由 layer-shell keyboard=0 保证；打字时临时切 keyboard=1
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setFocusPolicy(Qt.StrongFocus)   # 允许打字时激活；平时不抢焦点由 keyboard=0 保证
            if sys.platform == "darwin":
                self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
            scr = QApplication.primaryScreen().availableGeometry()
            self.setFixedSize(scr.width(), scr.height())   # 全屏透明 overlay，宠物在窗口内移动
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
            self._mask_timer = QTimer(self)          # 兜底：定期同步输入区域
            self._mask_timer.timeout.connect(self._update_mask)
            self._mask_timer.start(80)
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
            self.cube_btn.clicked.connect(lambda: __import__("subprocess").Popen(
                [sys.executable, "-c", "from console_pet.desktop import voxel_main; voxel_main()"]))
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
            self.hide_chips_timer.timeout.connect(self.chips.hide)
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
                self.anim.start(80 if self.mode == "lively" else 130)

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
            dt = 0.08 if self.mode == "lively" else 0.13
            st = state.load()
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
            if st and st.get("genome"):
                self.sprite.setPixmap(self._sprite_pm(st, self.action))
            self._raise_controls()

        # ---- 渲染 ----
        def _sprite_pm(self, st, action):
            grid = None
            if action == "night_sleep":
                from .sprites import render_sleep_scene
                grid = render_sleep_scene(st["genome"], self.frame)
            elif action == "xmas_tree":
                from .sprites import render_xmas_scene
                grid = render_xmas_scene(st["genome"], self.frame)
            elif action == "outing_map":
                from .sprites import render_map_scene
                o = st.get("outing") or {}
                dur = max(1.0, o.get("until", 0) - o.get("start", 0))
                prog = (state.now() - o.get("start", 0)) / dur
                grid = render_map_scene(st["genome"], self.frame, o.get("dest", "缓存森林"), prog)
            if grid is not None:
                img = QImage(rgba_bytes(grid), W, H, W * 4, QImage.Format_RGBA8888)
                return QPixmap.fromImage(img.scaled(W * SCALE, H * SCALE,
                                                    Qt.KeepAspectRatio, Qt.FastTransformation))
            return pixmap_for(st, self.frame, action, self.view)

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
            self.sprite.setPixmap(self._sprite_pm(st, action))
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
                if not st:
                    return
                msgs = events.pending(st, "desktop")
                if msgs:
                    self.last_msg = msgs[-1]
                    for m in msgs:                 # 全部入队，不丢失
                        if m.get("text"):
                            self._messages.append(m["text"])
                    self._messages = self._messages[-100:]
                    events.advance(st, "desktop")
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

        def on_bubble_leave(self):
            self.hide_chips_timer.start(450)

        def _pop_front_message(self):
            if os.environ.get("PET_BUBBLE_DEBUG"):
                with open("/tmp/bubble_debug.log", "a") as f:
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
                    emotion.cheer(st, 0.1, 0)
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
                            emotion.cheer(st, 0.05, energy=0)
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
                self.ctx_menu.hide()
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
                b.clicked.connect(lambda: (fn(), self.ctx_menu.hide()))
                lay.addWidget(b)
            btn("🖐 摸摸头", lambda: self.send("摸摸你的头"))
            btn("🧊 3D 预览", lambda: __import__("subprocess").Popen(
                [sys.executable, "-c", "from console_pet.desktop import voxel_main; voxel_main()"]))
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
        with open("/tmp/pet_appid.log", "w") as f:
            f.write(f"desktopFileName={QGuiApplication.desktopFileName()}\n")
            f.write(f"applicationName={QGuiApplication.applicationName()}\n")
            f.write(f"platformName={QGuiApplication.platformName()}\n")
    except Exception as e:
        pass
    use_layer = os.environ.get("QT_WAYLAND_SHELL_INTEGRATION") == "layer-shell"
    if not use_layer:
        setup_kwin_keepabove()
    w = PetWindow()
    if use_layer:
        w.winId()
        configure_layer_shell(w, side_anchor=15, margins=(0, 0, 0, 0))   # 四边锚定=铺满屏幕
    w.show()
    # 任务栏托盘图标（悬浮窗控制）
    from PySide6.QtWidgets import QSystemTrayIcon
    tray = QSystemTrayIcon(QIcon(str(config.DATA_DIR / "icon.png")))
    tray.setToolTip("Console Pet 🐾")
    tmenu = QMenu()
    tmenu.addAction("显示/隐藏宠物", lambda: w.setVisible(not w.isVisible()))
    tmenu.addAction("领养中心", w.open_adopt)
    tmenu.addAction("🧊 3D 预览", lambda: __import__("subprocess").Popen(
        [sys.executable, "-c", "from console_pet.desktop import voxel_main; voxel_main()"]))
    tmenu.addSeparator()
    tmenu.addAction("退出", app.quit)
    tray.setContextMenu(tmenu)
    tray.activated.connect(lambda r: w.show() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.show()
    w._tray = tray
    _pin_tray_to_panel(os.getpid())

    if os.environ.get("PET_BUBBLE_SHOT"):
        def _bs():
            w.bubble_win.set_messages(["嘿嘿，还不错哦～", "就是有点想你了 (｡•́︿•̀｡)", "你在忙什么呀？"], "right")
            w.bubble_win.move(50, 50); w.bubble_win.show()
            QTimer.singleShot(600, lambda: (w.bubble_win.grab().save(os.environ["PET_BUBBLE_SHOT"]), app.quit()))
        QTimer.singleShot(1000, _bs)
    if os.environ.get("PET_DESKTOP_GEOM_TEST"):
        def _geom():
            w.move(50, 50)
            def _b():
                p0 = w.sprite.mapToGlobal(QPoint(0, 0))
                w.enterEvent(None)
                def _a():
                    p1 = w.sprite.mapToGlobal(QPoint(0, 0))
                    ok = (p0.x(), p0.y()) == (p1.x(), p1.y())
                    print(f"sprite before=({p0.x()},{p0.y()}) after=({p1.x()},{p1.y()}) "
                          f"{'✓ 位置不变' if ok else '✗ 偏移'}")
                    app.quit()
                QTimer.singleShot(400, _a)
            QTimer.singleShot(300, _b)
        QTimer.singleShot(1200, _geom)

    if os.environ.get("PET_DESKTOP_WAIT"):
        def _wait():
            w.send("给我讲个长一点的故事吧")
            QTimer.singleShot(300, lambda: (w.grab().save(os.environ["PET_DESKTOP_WAIT"]), app.quit()))
        QTimer.singleShot(1200, _wait)
    if os.environ.get("PET_DESKTOP_ADOPT"):
        def _ad():
            w.open_adopt()
            d = w._adopt_dialog
            d.input.setText("一只薄荷绿的小恐龙，背上有小刺")
            d.generate()
            QTimer.singleShot(800, lambda: (d.grab().save(os.environ["PET_DESKTOP_ADOPT"]), app.quit()))
        QTimer.singleShot(1200, _ad)
    if os.environ.get("PET_DESKTOP_HOVER_TEST"):
        def _mv(gx, gy):
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            ev = QMouseEvent(QEvent.MouseMove, QPointF(gx, gy), QPointF(gx, gy),
                             Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            w.mouseMoveEvent(ev)
        def _seq():
            sp = w.sprite.mapTo(w, QPoint(0, 0))
            cx, cy = sp.x() + w.sprite.width() // 2, sp.y() + w.sprite.height() // 2
            _mv(50, 50)
            def _s1():
                w.grab().save("/tmp/hover_empty.png")
                _mv(cx, cy)
                def _s2():
                    w.grab().save("/tmp/hover_pet.png")
                    _mv(50, 50)
                    def _s3():
                        w.grab().save("/tmp/hover_left.png")
                        app.quit()
                    QTimer.singleShot(1400, _s3)
                QTimer.singleShot(700, _s2)
            QTimer.singleShot(400, _s1)
        QTimer.singleShot(1500, _seq)
    if os.environ.get("PET_DESKTOP_DRAFT_TEST"):
        def _dt():
            w.toggle_input()
            w.input.setText("草稿内容abc")
            print("open: visible=", w.input.isVisible(), "text=", w.input.text(), flush=True)
            w._focus_changed(w.input, None)   # 模拟点击别处失焦
            print("after focus loss: visible=", w.input.isVisible(), "draft=", repr(w._input_draft), flush=True)
            w.toggle_input()                  # 重新打开
            print("reopen: visible=", w.input.isVisible(), "restored=", repr(w.input.text()), flush=True)
            app.quit()
        QTimer.singleShot(1500, _dt)
    if os.environ.get("PET_DESKTOP_MSG_TEST"):
        def _mt():
            for i in range(10):
                w.add_message(f"消息{i+1}", "pet")
            print("total=", len(w._messages), "unread=", w.unread, "front=", w.bubble_win.label.text(), flush=True)
            seen = [w.bubble_win.label.text()]
            for _ in range(9):
                w._pop_front_message()
                seen.append(w.bubble_win.label.text() if w.bubble_win.isVisible() else "(empty)")
            print("shake sequence=", seen, flush=True)
            print("final unread=", w.unread, "visible=", w.bubble_win.isVisible(), flush=True)
            app.quit()
        QTimer.singleShot(1500, _mt)
    if os.environ.get("PET_DESKTOP_QUICK_TEST"):
        def _qt():
            w.send("你在干嘛呀")
            def _done():
                print("typed msgs=", w._messages, "front=", repr(w.bubble_win.label.text()), flush=True)
                w.grab().save("/tmp/quick.png")
                QTimer.singleShot(300, app.quit)
            QTimer.singleShot(7000, _done)
        QTimer.singleShot(1500, _qt)
    if os.environ.get("PET_DESKTOP_TYPE_TEST"):
        def _tt():
            from PySide6.QtTest import QTest
            w.icon.click()
            def _g():
                print("input visible=", w.input.isVisible(), "hasFocus=", w.input.hasFocus(),
                      "windowActive=", w.isActiveWindow(), flush=True)
                w.input.insert("你好呀")   # 模拟输入内容
                print("typed text=", repr(w.input.text()), "focus=", w.input.hasFocus(), flush=True)
                app.quit()
            QTimer.singleShot(800, _g)
        QTimer.singleShot(1500, _tt)
    if os.environ.get("PET_DESKTOP_EDGE_TEST"):
        def _et():
            w.enterEvent(None)
            def _g():
                print("W=", w.width(), "pet_col=", w.pet_col.geometry(),
                      "sprite_w=", w.sprite.width(), "icon=", w.icon.geometry(),
                      "mask_bbox=", w.mask().boundingRect(), flush=True)
                w.grab().save("/tmp/edge.png")
                app.quit()
            QTimer.singleShot(700, _g)
        QTimer.singleShot(1500, _et)
    if os.environ.get("PET_DESKTOP_REHOVER_TEST"):
        def _rh():
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            def mv(x, y):
                ev = QMouseEvent(QEvent.MouseMove, QPointF(x, y), QPointF(x, y),
                                 Qt.NoButton, Qt.NoButton, Qt.NoModifier)
                w.mouseMoveEvent(ev)
            w.enterEvent(None)
            print("hover1: icon=", w.icon.isVisible(), flush=True)
            mv(5, 5)
            def _s2():
                print("left: icon=", w.icon.isVisible(), flush=True)
                w.enterEvent(None)   # 再次碰到宠物
                print("hover2: icon=", w.icon.isVisible(), flush=True)
                app.quit()
            QTimer.singleShot(900, _s2)
        QTimer.singleShot(1500, _rh)
    if os.environ.get("PET_DESKTOP_LEAVE_TEST"):
        def _lt():
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            w.enterEvent(None)
            w.pinned = True   # 即使钉住，移出也应收起按钮
            print("hover: icon=", w.icon.isVisible(), flush=True)
            ev = QMouseEvent(QEvent.MouseMove, QPointF(5, 5), QPointF(5, 5),
                             Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            w.mouseMoveEvent(ev)   # 移到空白处
            def _g():
                from PySide6.QtGui import QCursor
                pos = w.mapFromGlobal(QCursor.pos())
                print("left(pinned): icon=", w.icon.isVisible(), "pet_hover=", w._pet_hover,
                      "cursor_local=", pos, "icon_geom=", w.icon.geometry(),
                      "over_icon=", w.icon.geometry().contains(pos), flush=True)
                app.quit()
            QTimer.singleShot(900, _g)
        QTimer.singleShot(1500, _lt)
    if os.environ.get("PET_DESKTOP_INPUT_TEST"):
        def _it():
            w.enterEvent(None)
            w.icon.click()          # 模拟点击聊天按钮
            def _g():
                print("input visible=", w.input.isVisible(), "geom=", w.input.geometry(),
                      "icon=", w.icon.geometry(), "bubble=", w.bubble_win.isVisible(),
                      "bubble_geom=", w.bubble_win.geometry(), flush=True)
                w.grab().save("/tmp/input_test.png")
                app.quit()
            QTimer.singleShot(600, _g)
        QTimer.singleShot(1500, _it)
    if os.environ.get("PET_DESKTOP_PROACTIVE"):
        def _p():
            from console_pet import events
            events.notify("chat", "爸爸你在忙什么呀？", ["在忙呢", "陪你玩"])
            w.poll_files()
            def _g1():
                print("no-hover: bubble=", w.bubble_win.isVisible(), "icon=", w.icon.isVisible(),
                      "unread=", w.unread, flush=True)
                w._pet_hover_start()
                def _gh():
                    print("hover: bubble=", w.bubble_win.isVisible(), "icon=", w.icon.isVisible(), flush=True)
                    w.grab().save("/tmp/pro_hover.png")
                    w.leaveEvent(None)
                    w.maybe_hide()
                    def _g2():
                        print("after-leave: bubble=", w.bubble_win.isVisible(), "icon=", w.icon.isVisible(), flush=True)
                        app.quit()
                    QTimer.singleShot(900, _g2)
                QTimer.singleShot(500, _gh)
            QTimer.singleShot(500, _g1)
        QTimer.singleShot(1500, _p)
    if os.environ.get("PET_DESKTOP_SHAKE_LAST"):
        def _bmv(x, y):
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            ev = QMouseEvent(QEvent.MouseMove, QPointF(x, y), QPointF(x, y),
                             Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            w.bubble_win.mouseMoveEvent(ev)
        def _seq():
            w._messages = ["最后一条：晚安～"]
            w._show_bubble_side(w._messages)
            bw = w.bubble_win
            import itertools
            xs = itertools.cycle([5, 30, 55, 30])
            t_end = time.time() + 2.5
            def _step():
                if time.time() < t_end:
                    if bw.isVisible():
                        _bmv(bw.bx + next(xs), bw.by + bw.bh // 2)
                    QTimer.singleShot(40, _step)
                else:
                    print("end: visible=", bw.isVisible(), "msgs=", w._messages, flush=True)
                    w.grab().save("/tmp/last_t0.png")
                    def _late():
                        print("late: visible=", bw.isVisible(), flush=True)
                        w.grab().save("/tmp/last_late.png")
                        app.quit()
                    QTimer.singleShot(2200, _late)
            QTimer.singleShot(1200, _step)
        QTimer.singleShot(1000, _seq)
    if os.environ.get("PET_DESKTOP_SHAKE_TEST"):
        def _bmv(x, y):
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            ev = QMouseEvent(QEvent.MouseMove, QPointF(x, y), QPointF(x, y),
                             Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            w.bubble_win.mouseMoveEvent(ev)
        def _seq():
            w._messages = ["第一条：今天天气不错", "第二条：想你了", "第三条：你在忙什么呀？"]
            w.last_quick = ["摸摸头", "我也想你", "在忙呢"]
            w._show_bubble_side(w._messages)
            bw = w.bubble_win
            def _hover():
                _bmv(bw.bx + bw.bw // 2, bw.by + bw.bh // 2)
                w.grab().save("/tmp/shake_hover.png")
                xs = [10, 60, 110, 60, 10, 60, 110, 60, 10, 60, 110]
                def _step(i=0):
                    if i < len(xs):
                        _bmv(bw.bx + xs[i], bw.by + bw.bh // 2)
                        QTimer.singleShot(40, lambda: _step(i + 1))
                    else:
                        def _poll():
                            if bw._throwing:
                                QTimer.singleShot(150, lambda: w.grab().save("/tmp/shake_fly.png"))
                                QTimer.singleShot(700, lambda: (w.grab().save("/tmp/shake_after.png"), app.quit()))
                            else:
                                QTimer.singleShot(30, _poll)
                        _poll()
                QTimer.singleShot(300, _step)
            QTimer.singleShot(1200, _hover)
        QTimer.singleShot(1000, _seq)
    if os.environ.get("PET_DESKTOP_DRAG_TEST"):
        def _drag():
            from PySide6.QtCore import QPointF, QEvent
            from PySide6.QtGui import QMouseEvent
            p0 = w.pet_col.pos()
            sp = w.sprite.mapTo(w, QPoint(0, 0))
            cx, cy = sp.x() + w.sprite.width() // 2, sp.y() + w.sprite.height() // 2
            w._dragging = True
            w._press_pos = QPoint(cx, cy)
            w._drag_off = QPoint(cx, cy) - p0
            ev = QMouseEvent(QEvent.MouseMove, QPointF(cx - 120, cy - 90), QPointF(cx - 120, cy - 90),
                             Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
            w.mouseMoveEvent(ev)
            def _after():
                p1 = w.pet_col.pos()
                print(f"drag pet before=({p0.x()},{p0.y()}) after=({p1.x()},{p1.y()})", flush=True)
            QTimer.singleShot(800, _after)
            QTimer.singleShot(9000, app.quit)
        QTimer.singleShot(2500, _drag)
    if os.environ.get("PET_DESKTOP_CTXMENU"):
        def _cm():
            w._show_ctx_menu(QPoint(w.width() - 100, w.height() - 120))
            QTimer.singleShot(600, lambda: (w.grab().save(os.environ["PET_DESKTOP_CTXMENU"]), app.quit()))
        QTimer.singleShot(1200, _cm)
    if os.environ.get("PET_DESKTOP_VIEW"):
        w.view = os.environ["PET_DESKTOP_VIEW"]
        w._update_labels()
    shot = os.environ.get("PET_DESKTOP_SCREENSHOT")
    if shot:
        if os.environ.get("PET_DESKTOP_HOVER"):
            QTimer.singleShot(2600, lambda: w.enterEvent(None))
        if os.environ.get("PET_DESKTOP_CHAT"):
            def _chat():
                w.enterEvent(None)
                w.add_message("你好呀，今天过得怎么样？", "user")
                w.add_message("嘿嘿，还不错哦～", "pet")
                w.add_message("就是有点想你了 (｡•́︿•̀｡)", "pet")
                w.last_quick = ["摸摸头", "我也想你", "在忙什么呢"]
                w.on_icon_enter()
            QTimer.singleShot(1500, _chat)
        def _grab():
            w.grab().save(shot)
            app.quit()
        QTimer.singleShot(3500, _grab)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
