"""高质量像素场景：细像素格(64×64)最近邻放大保持像素画质感 + 柔光团羽化背景(B+C)。

质量门控 scene_quality 控制像素粗细（不是平滑度）：
- "soft"（默认）：64×64 细像素，细节丰富但仍清晰像素颗粒；
- "crisp"：降采样到 32×32 粗像素，复古大块像素。
元素一律最近邻放大（像素画），只有柔光团背景用平滑径向渐变（氛围光，边缘羽化融入桌面）。
"""
from __future__ import annotations
import math, random
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (QImage, QPainter, QColor, QRadialGradient, QPixmap)
from . import sprites
from .sprites import Canvas, _star, shade, mix

BASE = 64                      # 细节像素网格基准
QUALITY_RES = {"soft": 64, "crisp": 32}


def _c(h, a=255):
    r, g, b = sprites._rgb(h)
    return QColor(r, g, b, a)


def render_xmas_pixels(g: dict, frame: int = 0) -> list:
    """64×64 精细像素圣诞场景：雪帽树冠/发光彩灯/星芒/缎带蝴蝶结礼物/宠物/飘雪。"""
    cv = Canvas(BASE, BASE)
    f = int(frame)
    base = g["base"]; accent = g["accent"]
    # 地面雪堆
    cv.rect(0, 52, 63, 63, "#e8f0ff"); cv.rect(0, 52, 63, 53, "#d4e2f5")
    cv.ellipse(32, 58, 30, 6, "#f4f8ff")
    # ---- 圣诞树（左中，5层雪帽树冠）----
    tx = 24
    cv.rect(tx - 2, 48, tx + 2, 54, "#7a4a26"); cv.rect(tx - 1, 48, tx, 54, "#8f5a30")  # 树干纹理
    tiers = [(48, 16), (40, 14), (32, 12), (24, 10), (16, 8)]   # (底y, 半宽)
    for ti, (by, half) in enumerate(tiers):
        for row in range(8):
            ww = half - row
            yy = by - row
            cv.rect(tx - ww, yy, tx + ww, yy, "#3a9d5d" if row % 2 else "#2f8a4f")
            cv.rect(tx - ww, yy, tx - ww + max(1, ww // 2), yy, "#2f7a45")   # 左暗面
        # 雪帽（层顶白边）
        top = by - 7
        cv.rect(tx - half + 2, top, tx + half - 2, top, "#f4f8ff")
        cv.rect(tx - half + 4, top - 1, tx + half - 4, top - 1, "#ffffff")
    # 彩灯（沿树闪烁）
    lights = [(tx - 8, 44, "#ff5a6e"), (tx + 6, 42, "#ffd166"), (tx - 5, 36, "#7fb5ff"),
              (tx + 7, 38, "#ff8fab"), (tx - 3, 28, "#9be89b"), (tx + 4, 30, "#ffd166"),
              (tx - 6, 22, "#ff5a6e"), (tx + 2, 20, "#7fb5ff"), (tx, 12, "#ff8fab"),
              (tx - 9, 46, "#ffd166"), (tx + 9, 46, "#9be89b")]
    for i, (lx, ly, col) in enumerate(lights):
        cv.px(lx, ly, "#ffffff" if (f + i) % 3 == 0 else col)
        cv.px(lx, ly - 1, mix(col, "#ffffff", 0.5))            # 灯光上晕
    # 树顶星（十字+斜芒，闪烁）
    sy = 8
    star = "#ffd166" if f % 2 else "#fff3c4"
    _star(cv, tx, sy, star)
    for dx, dy in ((-2, -2), (2, -2), (-2, 2), (2, 2), (-3, 0), (3, 0), (0, -3), (0, 3)):
        cv.px(tx + dx, sy + dy, mix(star, "#ffffff", 0.4))
    # ---- 礼物（十字缎带+蝴蝶结+明暗）----
    def gift(cx, by, w, h, body, ribbon):
        x0, x1 = cx - w // 2, cx + w // 2
        y0, y1 = by - h, by
        cv.rect(x0, y0, x1, y1, body)
        cv.rect(x0, y0, x0 + w // 3, y1, mix(body, "#ffffff", 0.22))   # 左亮
        cv.rect(x0, y1 - h // 3, x1, y1, shade(body, 0.78))            # 底暗
        rw = max(1, w // 6)
        cv.rect(cx - rw, y0, cx + rw, y1, ribbon)                      # 竖缎带
        cv.rect(x0, (y0 + y1) // 2 - rw, x1, (y0 + y1) // 2 + rw, ribbon)  # 横缎带
        cv.rect(cx - rw, y0, cx - rw + 1, y1, mix(ribbon, "#ffffff", 0.3))
        # 蝴蝶结（两环+结）
        cv.ellipse(cx - w // 4, y0 - 2, w // 5, 2, ribbon)
        cv.ellipse(cx + w // 4, y0 - 2, w // 5, 2, ribbon)
        cv.px(cx, y0 - 1, mix(ribbon, "#ffffff", 0.2)); cv.px(cx, y0 - 2, ribbon)
        cv.px(x0 + 1, y0 + 1, "#ffffff")                               # 高光
    gift(11, 60, 12, 10, "#e63946", "#ffd166")
    gift(24, 61, 14, 12, "#7fb5ff", "#fff3c4")
    gift(37, 60, 10, 9, "#3a9d5d", "#ff8fab")
    # ---- 宠物（右，基因色像素团子）----
    px, py = 50, 44 + (1 if f % 2 else 0)
    cv.ellipse(px, py, 8, 8, shade(base, 0.6)); cv.ellipse(px, py, 7, 7, base)
    cv.ellipse(px, py + 2, 5, 4, mix(base, "#ffffff", 0.5))            # 肚皮
    cv.px(px - 5, py - 7, accent); cv.px(px - 4, py - 8, accent)       # 耳
    cv.px(px + 5, py - 7, accent); cv.px(px + 4, py - 8, accent)
    cv.px(px - 3, py - 2, "#3a2e39"); cv.px(px + 3, py - 2, "#3a2e39")  # 眼
    cv.px(px - 3, py - 3, "#ffffff"); cv.px(px + 3, py - 3, "#ffffff")
    cv.px(px, py + 1, "#ff9eb5")                                     # 嘴
    cv.px(px - 5, py + 1, "#ff9eb5"); cv.px(px + 5, py + 1, "#ff9eb5")  # 腮红
    cv.rect(px - 9, py - 1, px - 11, py - 2, base)                   # 伸手向树
    cv.px(px - 12, py - 3, "#e63946" if f % 2 else "#ffd166")        # 手中挂饰
    # ---- 飘雪 ----
    rnd = random.Random(3)
    for i in range(46):
        sx = rnd.randint(1, 62); sy = (rnd.randint(0, 51) + f * 2) % 52
        cv.px(sx, sy, "#ffffff")
    return cv.g


def _downsample(grid, factor):
    return [[grid[y * factor][x * factor] for x in range(len(grid[0]) // factor)]
            for y in range(len(grid) // factor)]


def _glow_bg(size, frame):
    """柔光团背景：平滑椭圆径向渐变（氛围光，边缘羽化），无硬矩形。"""
    img = QImage(size, size, QImage.Format_RGBA8888); img.fill(Qt.transparent)
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing)
    for cx, cy, rx, ry, col, peak in ((0.46, 0.52, 0.42, 0.44, "#2b3a67", 150),
                                      (0.46, 0.60, 0.32, 0.28, "#3a4f8a", 70)):
        p.save(); p.translate(size * cx, size * cy); p.scale(size * rx, size * ry)
        g = QRadialGradient(0, 0, 1.0); c = sprites._rgb(col)
        g.setColorAt(0, QColor(c[0], c[1], c[2], peak))
        g.setColorAt(0.55, QColor(c[0], c[1], c[2], int(peak * 0.45)))
        g.setColorAt(1, QColor(c[0], c[1], c[2], 0))
        p.setBrush(g); p.setPen(Qt.NoPen); p.drawEllipse(QPointF(0, 0), 1.0, 1.0); p.restore()
    p.end()
    return img


def render_scene(genome: dict, scene: str, frame: int, size: int, quality: str = "soft") -> QPixmap:
    res = QUALITY_RES.get(quality, 64)
    grid = render_xmas_pixels(genome, frame)
    if res < BASE:
        grid = _downsample(grid, BASE // res)
    n = len(grid)
    pix = QImage(sprites.rgba_bytes(grid), n, n, n * 4, QImage.Format_RGBA8888)
    pix = pix.scaled(size, size, Qt.KeepAspectRatio, Qt.FastTransformation)   # 最近邻=像素画
    bg = _glow_bg(size, frame)
    p = QPainter(bg); p.drawImage(0, 0, pix); p.end()
    return QPixmap.fromImage(bg)
