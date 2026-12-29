"""高质量场景渲染（QPainter 抗锯齿 + 柔光团 + 漂浮元素，B+C 融合）。

质量门控 scene_quality：
- "soft"（默认）：高超采样抗锯齿 + 平滑下采样，颗粒柔和、边缘羽化融入桌面；
- "crisp"：低采样 + 最近邻，保留复古硬像素颗粒。
礼物/圣诞树为精细绘制（雪帽树冠/发光彩灯/放射星芒/缎带蝴蝶结礼物）。
"""
from __future__ import annotations
import math, random
from PySide6.QtCore import Qt, QRectF, QPointF, QSize
from PySide6.QtGui import (QImage, QPainter, QColor, QPolygonF, QRadialGradient,
                           QLinearGradient, QPen, QPixmap)
from . import sprites

QUALITY = {"soft": 3, "crisp": 1}     # 超采样倍率


def _c(h: str, a: int = 255) -> QColor:
    r, g, b = sprites._rgb(h)
    return QColor(r, g, b, a)


def _glow(p: QPainter, cx, cy, rx, ry, color, peak):
    """柔光团：椭圆径向渐变（半透明，边缘羽化）。"""
    p.save()
    p.translate(cx, cy); p.scale(rx, ry)
    g = QRadialGradient(0, 0, 1.0)
    c = sprites._rgb(color)
    g.setColorAt(0.0, QColor(c[0], c[1], c[2], peak))
    g.setColorAt(0.55, QColor(c[0], c[1], c[2], int(peak * 0.45)))
    g.setColorAt(1.0, QColor(c[0], c[1], c[2], 0))
    p.setBrush(g); p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(0, 0), 1.0, 1.0)
    p.restore()


def _light(p: QPainter, cx, cy, r, color):
    c = sprites._rgb(color)
    g = QRadialGradient(cx, cy, r * 2.4)
    g.setColorAt(0, QColor(c[0], c[1], c[2], 230))
    g.setColorAt(0.4, QColor(c[0], c[1], c[2], 110))
    g.setColorAt(1, QColor(c[0], c[1], c[2], 0))
    p.setBrush(g); p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(cx, cy), r * 2.4, r * 2.4)
    p.setBrush(QColor(c[0], c[1], c[2], 255))
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.setBrush(QColor(255, 255, 255, 210))
    p.drawEllipse(QPointF(cx - r * 0.3, cy - r * 0.3), r * 0.3, r * 0.3)


def _tree(p: QPainter, cx, base_y, h, f):
    tw = h * 0.06
    p.setPen(Qt.NoPen)
    p.setBrush(_c("#7a4a26"))
    p.drawRoundedRect(QRectF(cx - tw, base_y - h * 0.12, tw * 2, h * 0.12), tw * 0.4, tw * 0.4)
    p.setBrush(_c("#8f5a30"))
    p.drawRect(QRectF(cx - tw * 0.3, base_y - h * 0.12, tw * 0.2, h * 0.12))
    tiers = 5
    for i in range(tiers):
        ty = base_y - h * 0.10 - (h * 0.78) * (i / tiers)
        half = h * (0.34 - 0.052 * i); th = h * 0.20
        p.setBrush(_c("#3a9d5d"))
        p.drawPolygon(QPolygonF([QPointF(cx - half, ty), QPointF(cx + half, ty), QPointF(cx, ty - th)]))
        p.setBrush(_c("#2f7a45"))
        p.drawPolygon(QPolygonF([QPointF(cx - half, ty), QPointF(cx, ty), QPointF(cx, ty - th)]))
        p.setBrush(QColor(235, 244, 255, 235))      # 雪帽
        p.drawPolygon(QPolygonF([QPointF(cx - half * 0.55, ty - th * 0.5),
                                 QPointF(cx + half * 0.55, ty - th * 0.5), QPointF(cx, ty - th)]))
        p.setPen(QPen(_c("#256b3a"), max(1, h * 0.008)))
        p.drawLine(QPointF(cx - half, ty), QPointF(cx + half, ty)); p.setPen(Qt.NoPen)
    rnd = random.Random(7)
    cols = ["#ff5a6e", "#ffd166", "#7fb5ff", "#ff8fab", "#9be89b"]
    for i in range(14):
        t = i / 14
        ly = base_y - h * 0.12 - h * 0.72 * t
        spread = h * (0.30 - 0.05 * (i // 3))
        lx = cx + rnd.uniform(-spread, spread)
        col = cols[i % len(cols)]
        if (f + i) % 3 == 0:
            col = "#ffffff"
        _light(p, lx, ly, h * 0.018, col)
    sy = base_y - h * 0.10 - h * 0.78 - h * 0.02
    star = "#ffd166" if f % 2 else "#fff3c4"
    _light(p, cx, sy, h * 0.03, star)
    p.setPen(QPen(QColor(255, 240, 180, 170), max(1, h * 0.01)))
    for ang in range(0, 360, 45):
        a = math.radians(ang); L = h * 0.065
        p.drawLine(QPointF(cx + math.cos(a) * h * 0.03, sy + math.sin(a) * h * 0.03),
                   QPointF(cx + math.cos(a) * L, sy + math.sin(a) * L))
    p.setPen(Qt.NoPen)


def _gift(p: QPainter, cx, cy, w, h, body, ribbon):
    x0, y0 = cx - w / 2, cy - h
    rb = _c(ribbon)
    p.setBrush(_c(body)); p.drawRoundedRect(QRectF(x0, y0, w, h), w * 0.06, w * 0.06)
    p.setBrush(_c(sprites.mix(body, "#ffffff", 0.25)))
    p.drawRoundedRect(QRectF(x0, y0, w * 0.5, h), w * 0.06, w * 0.06)
    p.setBrush(_c(sprites.shade(body, 0.78)))
    p.drawRoundedRect(QRectF(x0, y0 + h * 0.6, w, h * 0.4), w * 0.06, w * 0.06)
    rw = w * 0.16
    p.setBrush(rb)
    p.drawRect(QRectF(cx - rw / 2, y0, rw, h))
    p.drawRect(QRectF(x0, cy - h * 0.5 - rw / 2, w, rw))
    p.setBrush(_c(sprites.mix(ribbon, "#ffffff", 0.3)))
    p.drawRect(QRectF(cx - rw / 2, y0, rw * 0.33, h))
    by = y0
    for sgn in (-1, 1):
        p.setBrush(rb)
        ex = cx + sgn * w * 0.12
        p.drawEllipse(QRectF(ex - w * 0.12, by - h * 0.22, w * 0.24, h * 0.24))
        p.setBrush(_c(sprites.shade(ribbon, 0.8)))
        p.drawEllipse(QRectF(ex - w * 0.06, by - h * 0.14, w * 0.12, h * 0.12))
    p.setBrush(_c(sprites.mix(ribbon, "#ffffff", 0.2)))
    p.drawEllipse(QRectF(cx - rw * 0.5, by - h * 0.10, rw, h * 0.14))
    p.setBrush(QColor(255, 255, 255, 70))
    p.drawRoundedRect(QRectF(x0 + w * 0.1, y0 + h * 0.1, w * 0.2, h * 0.15), w * 0.03, w * 0.03)


def _pet_image(genome, size, frame):
    grid = sprites.render_pet(genome, "baby", frame, "none", 0.0, "idle")
    img = QImage(sprites.rgba_bytes(grid), sprites.W, sprites.H, sprites.W * 4, QImage.Format_RGBA8888)
    return img.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def render_scene(genome: dict, scene: str, frame: int, size: int, quality: str = "soft") -> QPixmap:
    """渲染高质量场景为 QPixmap（size×size）。scene 目前支持 xmas。"""
    ss = QUALITY.get(quality, 3)
    R = size * ss
    img = QImage(R, R, QImage.Format_RGBA8888); img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, ss > 1)
    p.setRenderHint(QPainter.SmoothPixmapTransform, ss > 1)
    f = int(frame)
    # B+C 柔光团底
    _glow(p, R * 0.46, R * 0.52, R * 0.40, R * 0.42, "#2b3a67", 150)
    _glow(p, R * 0.46, R * 0.60, R * 0.30, R * 0.26, "#3a4f8a", 70)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(232, 240, 255, 150))
    p.drawEllipse(QRectF(R * 0.12, R * 0.74, R * 0.70, R * 0.18))
    p.setBrush(QColor(245, 250, 255, 120))
    p.drawEllipse(QRectF(R * 0.18, R * 0.76, R * 0.58, R * 0.12))
    if scene == "xmas":
        _tree(p, R * 0.38, R * 0.80, R * 0.62, f)
        _gift(p, R * 0.20, R * 0.86, R * 0.13, R * 0.11, "#e63946", "#ffd166")
        _gift(p, R * 0.33, R * 0.88, R * 0.16, R * 0.13, "#7fb5ff", "#fff3c4")
        _gift(p, R * 0.47, R * 0.86, R * 0.11, R * 0.10, "#3a9d5d", "#ff8fab")
    pet = _pet_image(genome, int(R * 0.26), f)
    p.drawImage(QPointF(R * 0.60, R * 0.56), pet)
    rnd = random.Random(3)
    for i in range(40):
        sx = rnd.uniform(0.05, 0.95) * R
        sy = (rnd.uniform(0, 1) * R + f * ss * 4) % R
        rr = rnd.uniform(1.2, 2.6) * ss
        p.setBrush(QColor(255, 255, 255, rnd.randint(120, 230)))
        p.drawEllipse(QPointF(sx, sy), rr, rr)
    p.end()
    filt = Qt.SmoothTransformation if ss > 1 else Qt.FastTransformation
    return QPixmap.fromImage(img.scaled(size, size, Qt.KeepAspectRatio, filt))
