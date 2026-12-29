"""桌面交互控件：气泡堆叠/流式布局/快捷回复盒/像素聊天按钮。从 desktop.main 抽离。"""
from __future__ import annotations
import os, tempfile, time
from PySide6.QtCore import Qt, QTimer, QRect, QPoint, QSize
from PySide6.QtGui import QImage, QPixmap, QIcon
from PySide6.QtWidgets import QWidget, QLabel, QPushButton, QLayout
from .sprites import rgba_bytes, render_chat_icon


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
            with open(os.path.join(tempfile.gettempdir(), "bubble_debug.log"), "a", encoding="utf-8") as f:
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
            with open(os.path.join(tempfile.gettempdir(), "bubble_debug.log"), "a", encoding="utf-8") as f:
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

