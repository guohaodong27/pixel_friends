"""高质量像素场景：手绘感圣诞树(可识别锥形+不规则边缘) + 真实基因宠物 + 柔光团羽化背景(B+C)。

质量门控 scene_quality 控制像素粗细：soft=64细像素 / crisp=降采样32粗像素。
元素一律像素格最近邻放大（像素画），仅柔光团背景用平滑径向渐变（氛围光，边缘羽化融入桌面）。
圣诞树：层叠锥形轮廓(一眼可识别)+手绘bumps边缘/微歪/乱序彩球/垂枝尖/斑块明暗/雪块。
"""
from __future__ import annotations
import math, random
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QImage, QPainter, QColor, QRadialGradient, QPixmap
from . import sprites
from .sprites import Canvas, shade, mix

BASE = 64
QUALITY_RES = {"soft": 64, "crisp": 32}


def _c(h, a=255):
    r, g, b = sprites._rgb(h)
    return QColor(r, g, b, a)


def _blit(src, dst, ox, oy, scale=1.0):
    """把像素网格（如真实基因宠物）最近邻贴入场景网格。"""
    n = len(dst)
    for y in range(len(src)):
        for x in range(len(src[0])):
            c = src[y][x]
            if c is None:
                continue
            for dy in range(int(y * scale), int((y + 1) * scale)):
                for dx in range(int(x * scale), int((x + 1) * scale)):
                    X, Y = ox + dx, oy + dy
                    if 0 <= X < n and 0 <= Y < n:
                        dst[Y][X] = c


def _hand_tree(cv, cx, base_y, height, seed, snow=0.45, fullness=1.0, lean=0.05, f=0):
    """手绘圣诞树：锥形轮廓(可识别)+不规则边缘/微歪/乱序彩球/垂枝尖/雪块。
    结构由seed固定（帧间稳定），仅彩灯/星/雪随f动画。"""
    rnd = random.Random(seed)
    apex = base_y - height
    maxhalf = height * 0.40 * fullness
    greens = ["#2f7a45", "#3a9d5d", "#2f8a4f", "#4cb86a", "#256b3a", "#37905a"]
    edge_l, edge_r = {}, {}
    for row in range(height + 1):
        t = row / height; y = apex + row
        half = maxhalf * t
        cxr = cx + int(lean * row)
        nl = rnd.uniform(-1.3, 1.3); nr = rnd.uniform(-1.3, 1.3)
        if rnd.random() < 0.22:
            nl -= rnd.uniform(1, 2.5)
        if rnd.random() < 0.22:
            nr += rnd.uniform(1, 2.5)
        L = int(cxr - half + nl); R = int(cxr + half + nr)
        edge_l[y] = L; edge_r[y] = R
        base = rnd.choice(greens[:3])
        cv.rect(L, y, R, y, base)
        mid = (L + R) // 2
        cv.rect(L, y, mid - 1, y, shade(base, 0.82))
        if rnd.random() < 0.4:
            cv.rect(R - 2, y, R, y, mix(base, "#ffffff", 0.15))
        if rnd.random() < 0.3:
            cv.px(rnd.randint(L, R), y, rnd.choice(greens))
    for frac in (0.28, 0.52, 0.76, 1.0):       # 层底垂枝尖
        y = apex + int(height * frac)
        if y not in edge_l:
            continue
        L, R = edge_l[y], edge_r[y]
        for k in range(L, R + 1, 2):
            if rnd.random() < 0.5:
                for dy in range(1, rnd.randint(1, 3) + 1):
                    cv.px(k, y + dy, shade("#2f7a45", 0.9))
    if snow > 0:                               # 不规则雪块
        for row in range(2, height, 2):
            y = apex + row
            if y not in edge_l:
                continue
            L, R = edge_l[y], edge_r[y]
            if rnd.random() < snow and R - L >= 5:
                sx = rnd.randint(L + 1, R - 2); w = rnd.randint(2, 4)
                cv.rect(sx, y, sx + w, y, "#f4f8ff"); cv.px(sx + 1, y - 1, "#ffffff")
    cols = ["#ff5a6e", "#ffd166", "#7fb5ff", "#ff8fab", "#9be89b", "#ffa94d"]
    for i in range(9):                         # 乱序彩球
        t = rnd.uniform(0.15, 0.95); y = apex + int(height * t)
        if y not in edge_l:
            continue
        L, R = edge_l[y], edge_r[y]
        if R - L < 3:
            continue
        x = rnd.randint(L + 1, R - 1); col = cols[i % len(cols)]
        cv.px(x, y - 1, col); cv.px(x - 1, y, col); cv.px(x, y, col)
        cv.px(x + 1, y, col); cv.px(x, y + 1, col)
        cv.px(x - 1, y - 1, mix(col, "#ffffff", 0.55)); cv.px(x, y - 2, "#ffd166")
    for i in range(14):                        # 彩灯（闪烁）
        t = rnd.uniform(0.1, 0.95); y = apex + int(height * t)
        if y not in edge_l:
            continue
        L, R = edge_l[y], edge_r[y]
        if R - L < 2:
            continue
        x = rnd.randint(L, R); c = cols[rnd.randint(0, len(cols) - 1)]
        cv.px(x, y, "#ffffff" if (f + i) % 4 == 0 else c)
    for dy in range(7):                        # 微弯树干
        s = int(lean * (height + dy) * 0.3)
        cv.rect(cx - 2 + s, base_y + dy, cx + 2 + s, base_y + dy, "#7a4a26")
        cv.px(cx - 1 + s, base_y + dy, "#8f5a30")
    sx = cx + rnd.randint(-1, 1); sy = apex - 2   # 树顶大星（闪烁+光芒）
    col = "#ffd166" if f % 2 else "#fff3c4"
    cv.rect(sx - 1, sy - 3, sx + 1, sy + 3, col); cv.rect(sx - 3, sy - 1, sx + 3, sy + 1, col)
    cv.px(sx, sy, "#ffffff")
    for dx, dy in ((-2, -2), (2, -2), (-2, 2), (2, 2), (-4, 0), (4, 0), (0, -4)):
        cv.px(sx + dx, sy + dy, mix(col, "#ffffff", 0.35))


def _gift(cv, cx, by, w, h, body, ribbon):
    x0, x1 = cx - w // 2, cx + w // 2; y0, y1 = by - h, by
    cv.rect(x0, y0, x1, y1, body)
    cv.rect(x0, y0, x0 + w // 3, y1, mix(body, "#ffffff", 0.22))
    cv.rect(x0, y1 - h // 3, x1, y1, shade(body, 0.78))
    rw = max(1, w // 6)
    cv.rect(cx - rw, y0, cx + rw, y1, ribbon)
    cv.rect(x0, (y0 + y1) // 2 - rw, x1, (y0 + y1) // 2 + rw, ribbon)
    cv.ellipse(cx - w // 4, y0 - 2, w // 5, 2, ribbon)
    cv.ellipse(cx + w // 4, y0 - 2, w // 5, 2, ribbon)
    cv.px(cx, y0 - 1, mix(ribbon, "#ffffff", 0.2)); cv.px(x0 + 1, y0 + 1, "#ffffff")


def render_xmas_pixels(g: dict, frame: int = 0) -> list:
    """64×64 手绘像素圣诞场景：手绘树+真实基因宠物(wave)+缎带礼物+飘雪。"""
    cv = Canvas(BASE, BASE)
    f = int(frame)
    cv.ellipse(32, 60, 31, 6, "#e8f0ff"); cv.ellipse(32, 59, 28, 4, "#f4f8ff")   # 雪堆
    _hand_tree(cv, 24, 52, 46, seed=101, snow=0.45, fullness=1.0, lean=0.05, f=f)
    _gift(cv, 9, 60, 11, 9, "#e63946", "#ffd166")
    _gift(cv, 40, 61, 12, 10, "#7fb5ff", "#fff3c4")
    pet = sprites.render_pet(g, "baby", f, "none", 0.0, "wave")   # 真实基因宠物
    _blit(pet, cv.g, 40, 32)
    rnd = random.Random(3)
    for i in range(34):                                            # 飘雪
        cv.px(rnd.randint(1, 62), (rnd.randint(0, 51) + f * 2) % 52, "#ffffff")
    return cv.g


# 3×5 像素数字字体（年份横幅用）
_DIGITS = {
    "0": ("111", "101", "101", "101", "111"), "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "011", "001", "111"),
    "4": ("101", "101", "111", "001", "001"), "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"), "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "111"),
}


def _year_banner(cv, x0, y0, text, f):
    """金色年份横幅（3×5 像素数字），金/暖白交替闪烁 + 两侧小星光。"""
    col = "#ffd166" if f % 2 else "#fff3c4"
    for i, ch in enumerate(text):
        rows = _DIGITS.get(ch)
        if not rows:
            continue
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit == "1":
                    cv.px(x0 + i * 4 + rx, y0 + ry, col)
    cv.px(x0 - 2, y0 + 1, "#ffffff" if f % 2 else "#ffd166")
    cv.px(x0 + len(text) * 4 + 1, y0 + 3, "#ffd166" if f % 2 else "#ffffff")


def _firework(cv, cx, cy, f, seed, cols, ground=52):
    """一朵烟花的完整生命周期：升空(尾迹)→爆闪→径向绽放→闪烁消散，按seed错峰循环。"""
    rnd = random.Random(seed)
    ph = (f + seed) % 9
    if ph <= 1:                                   # 火箭升空 + 尾迹
        y = int(ground - (ground - cy) * (ph + 1) / 3)
        cv.px(cx, y, "#fff3c4")
        cv.px(cx, y + 1, mix(cols[0], "#ffffff", 0.3))
        cv.px(cx, y + 2, shade(cols[0], 0.7))
        return
    if ph == 2:                                   # 爆闪白心
        cv.px(cx, cy, "#ffffff")
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cv.px(cx + dx, cy + dy, "#fff3c4")
        return
    r = ph - 2                                    # 1..6 绽放→消散
    fade = ph >= 7
    for i in range(12):                           # 12 根径向火花（微抖动，手绘感）
        ang = math.tau * i / 12 + rnd.uniform(-0.12, 0.12)
        rr = r * 1.6 + rnd.uniform(-0.4, 0.4)
        x = cx + math.cos(ang) * rr
        y = cy + math.sin(ang) * rr * 0.92
        c = cols[i % len(cols)]
        if fade:
            if (i + f) % 2:
                continue
            c = shade(c, 0.65)
        elif (i + f) % 4 == 0:
            c = "#ffffff"
        cv.px(x, y, c)
        if 2 <= ph <= 5:                          # 内层拖尾火花
            cv.px(cx + math.cos(ang) * (rr - 2), cy + math.sin(ang) * (rr - 2) * 0.92,
                  mix(c, "#ffffff", 0.25))
        if ph in (3, 4, 5):                       # 盛放期：半步错位第二圈，更饱满
            a2 = ang + math.tau / 24
            cv.px(cx + math.cos(a2) * rr * 0.72, cy + math.sin(a2) * rr * 0.72 * 0.92,
                  cols[(i + 1) % len(cols)])
    if ph in (3, 4):
        cv.px(cx, cy, mix(cols[0], "#ffffff", 0.5))


def _skyline(cv, f, seed=77):
    """城市天际线剪影：错落楼体+亮窗(偶尔眨眼)+天线航空灯闪烁。结构由seed固定。"""
    rnd = random.Random(seed)
    x = 0
    while x < BASE:
        w = rnd.randint(5, 9); h = rnd.randint(7, 16)
        top = 63 - h
        body = "#232a4d" if rnd.random() < 0.5 else "#1d2340"
        cv.rect(x, top, x + w - 1, 63, body)
        cv.rect(x, top, x + w - 1, top, mix(body, "#ffffff", 0.12))   # 楼顶亮边
        if rnd.random() < 0.3:                                        # 天线+航空灯
            ax = x + w // 2
            cv.rect(ax, top - 3, ax, top - 1, "#3a4166")
            cv.px(ax, top - 4, "#ff6b6b" if (f + seed) % 2 else "#8a2f3a")
        for wy in range(top + 2, 62, 3):
            for wx in range(x + 1, x + w - 1, 2):
                if rnd.random() < 0.4:                                # 亮窗（判定序固定→帧间稳定）
                    c = "#ffd166" if rnd.random() < 0.8 else "#fff3c4"
                    if (wx + wy + f) % 9 == 0:
                        c = shade(c, 0.55)                            # 偶尔眨一下
                    cv.px(wx, wy, c)
        x += w + rnd.randint(0, 2)


def render_newyear_pixels(g: dict, frame: int = 0) -> list:
    """64×64 元旦跨年场景：夜空星月+年份横幅+三朵错峰烟花+城市天际线+真实基因宠物(wave)+彩纸。"""
    from datetime import date
    cv = Canvas(BASE, BASE)
    f = int(frame)
    rnd = random.Random(5)                                            # 星星闪烁
    for i in range(18):
        x = rnd.randint(1, 62); y = rnd.randint(1, 30)
        if (i + f) % 5:
            cv.px(x, y, "#fff3c4" if (i + f) % 3 else "#ffffff")
    cv.ellipse(7, 6, 3, 3, "#fff3c4")                                 # 圆月+环形山
    cv.px(6, 5, "#e8d9a0"); cv.px(8, 7, "#e8d9a0"); cv.px(6, 8, "#efe2b0")
    d = date.today()
    _year_banner(cv, 25, 3, str(d.year + (1 if d.month == 12 else 0)), f)   # 跨年倒计时年份
    _firework(cv, 12, 17, f, seed=11, cols=("#ff6b6b", "#ffd166", "#fff3c4"))
    _firework(cv, 52, 15, f, seed=23, cols=("#7fb5ff", "#ff8fab", "#fff3c4"))
    _firework(cv, 32, 27, f, seed=37, cols=("#9dffb0", "#c39bff", "#ffd166"))
    _skyline(cv, f)
    cv.ellipse(32, 62, 31, 4, "#2a3052"); cv.ellipse(32, 61, 28, 3, "#343b63")  # 前景广场
    pet = sprites.render_pet(g, "baby", f, "none", 0.0, "wave")       # 真实基因宠物招手跨年
    _blit(pet, cv.g, 36, 34)
    rnd = random.Random(9)                                            # 彩纸飘落
    cols = ("#ff8fab", "#ffd166", "#7fb5ff", "#9dffb0")
    for i in range(12):
        cv.px(rnd.randint(2, 61), (rnd.randint(0, 45) + f) % 46, cols[i % 4])
    return cv.g


def _downsample(grid, factor):
    return [[grid[y * factor][x * factor] for x in range(len(grid[0]) // factor)]
            for y in range(len(grid) // factor)]


def _glow_bg(size, frame, scene="xmas"):
    img = QImage(size, size, QImage.Format_RGBA8888); img.fill(Qt.transparent)
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing)
    if scene == "new_year":                       # 跨年夜：深紫夜空+暖紫氛围光
        blobs = ((0.50, 0.46, 0.44, 0.46, "#312a5e", 150),
                 (0.50, 0.60, 0.34, 0.30, "#5a3a7a", 70))
    else:
        blobs = ((0.46, 0.52, 0.42, 0.44, "#2b3a67", 150),
                 (0.46, 0.60, 0.32, 0.28, "#3a4f8a", 70))
    for cx, cy, rx, ry, col, peak in blobs:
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
    grid = render_newyear_pixels(genome, frame) if scene == "new_year" else render_xmas_pixels(genome, frame)
    if res < BASE:
        grid = _downsample(grid, BASE // res)
    n = len(grid)
    pix = QImage(sprites.rgba_bytes(grid), n, n, n * 4, QImage.Format_RGBA8888)
    pix = pix.scaled(size, size, Qt.KeepAspectRatio, Qt.FastTransformation)   # 最近邻=像素画
    bg = _glow_bg(size, frame, scene)
    p = QPainter(bg); p.drawImage(0, 0, pix); p.end()
    return QPixmap.fromImage(bg)
