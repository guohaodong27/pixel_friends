"""Procedural pixel-art renderer: genome -> 32x32 pixel grid.

Same style as pokemon-colorscripts (chunky pixels), rendered in-terminal
with truecolor half-blocks and on-desktop with nearest-neighbor scaling.
"""
from __future__ import annotations

W = H = 32
Grid = list  # list[list[str|None]]

STAGE_SIZE = {"egg": 0.8, "baby": 0.78, "child": 0.9, "teen": 1.0, "adult": 1.08}

def _rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)

def _hex(r: int, g: int, b: int) -> str:
    return "#%02x%02x%02x" % (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))

def shade(h: str, f: float) -> str:
    r, g, b = _rgb(h)
    return _hex(int(r * f), int(g * f), int(b * f))

def mix(h: str, other: str, t: float) -> str:
    r1, g1, b1 = _rgb(h); r2, g2, b2 = _rgb(other)
    return _hex(int(r1 + (r2 - r1) * t), int(g1 + (g2 - g1) * t), int(b1 + (b2 - b1) * t))

class Canvas:
    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.g: Grid = [[None] * w for _ in range(h)]

    def px(self, x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < self.w and 0 <= y < self.h and c is not None:
            self.g[y][x] = c

    def ellipse(self, cx, cy, rx, ry, c, clip=None):
        if rx <= 0 or ry <= 0:
            return
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    if clip and not self.inside_body(x, y, *clip):
                        continue
                    self.px(x, y, c)

    def ring(self, cx, cy, rx, ry, c):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if 0.55 <= d <= 1.35:
                    self.px(x, y, c)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1):
                self.px(x, y, c)

    def inside_body(self, x, y, cx, cy, rx, ry):
        return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0

def _star(cv, cx, cy, c):
    cv.px(cx, cy - 1, c); cv.px(cx, cy + 1, c)
    cv.px(cx - 1, cy, c); cv.px(cx + 1, cy, c); cv.px(cx, cy, c)



def render_sleep_scene(g: dict, frame: int = 0) -> Grid:
    """夜间睡眠场景：小床 + 窗户(月亮星星) + 打呼噜气泡，呼吸起伏。"""
    cv = Canvas()
    base = g["base"]; accent = g["accent"]
    outline = shade(base, 0.55)
    dark = "#3a2e39"
    f = int(frame)
    # 窗户（左上）：夜色 + 月牙 + 闪烁星星
    cv.rect(2, 2, 11, 11, "#8b6f5a")
    cv.rect(3, 3, 10, 10, "#2b3a67")
    cv.rect(6, 3, 7, 10, "#8b6f5a"); cv.rect(3, 6, 10, 7, "#8b6f5a")
    cv.px(4, 4, "#fff3c4"); cv.px(5, 4, "#fff3c4"); cv.px(4, 5, "#fff3c4")
    cv.px(9, 4, "#ffffff" if f % 2 else "#ffd166")
    cv.px(4, 9, "#ffd166" if f % 2 else "#ffffff")
    cv.px(9, 9, "#ffffff")
    # 床：床头板/床尾板/床架/被子/枕头
    cv.rect(2, 17, 3, 27, "#8b6f5a")
    cv.rect(28, 21, 29, 27, "#8b6f5a")
    cv.rect(3, 24, 28, 26, "#a0785a")
    cv.rect(4, 22, 27, 23, mix(accent, "#ffffff", 0.35))
    cv.rect(4, 20, 8, 21, "#ffffff")
    cv.px(2, 28, "#6b4f3a"); cv.px(29, 28, "#6b4f3a")
    # 躺着的宠物（呼吸起伏）
    br = 0.5 if f % 2 else 0
    bx, by = 16, 20.5
    cv.ellipse(bx, by, 7, 3.5 + br, base)
    cv.ellipse(bx - 5, by - 0.5, 3, 2.5, base)
    cv.rect(bx - 7, by - 1, bx - 5, by - 1, dark); cv.rect(bx - 4, by - 1, bx - 2, by - 1, dark)  # 闭眼横线
    cv.px(bx - 7, by - 3, outline); cv.px(bx - 4, by - 3, outline)
    cv.ellipse(bx + 2, by + 0.5, 5, 2.5 + br, mix(accent, "#ffffff", 0.35))
    cv.px(bx + 7, by - 1, accent)
    # 呼噜气泡（右上，Z z 交替）
    cv.rect(23, 3, 29, 3, "#ffffff"); cv.rect(22, 4, 30, 11, "#ffffff")
    cv.rect(23, 12, 29, 12, "#ffffff")
    cv.px(21, 12, "#ffffff"); cv.px(20, 14, "#ffffff")
    zc = "#9aa0c0"
    if f % 2:
        cv.rect(24, 6, 27, 6, zc); cv.px(26, 7, zc); cv.px(25, 8, zc); cv.rect(24, 9, 27, 9, zc)
        cv.px(28, 8, zc); cv.px(29, 9, zc)
    else:
        cv.rect(24, 5, 27, 5, zc); cv.px(26, 6, zc); cv.px(25, 7, zc); cv.rect(24, 8, 27, 8, zc)
        cv.px(28, 9, zc)
    return cv.g

def render_xmas_scene(g: dict, frame: int = 0) -> Grid:
    """圣诞场景：大圣诞树(彩灯 ornaments+树顶星)+宠物挂装饰+树下礼物+飘雪。"""
    cv = Canvas()
    f = int(frame)
    base = g["base"]; accent = g["accent"]
    cv.rect(0, 0, 32, 24, "#2b3a67"); cv.rect(0, 0, 32, 8, "#22305a")   # 夜空
    cv.rect(0, 24, 32, 32, "#e8f0ff"); cv.rect(0, 24, 32, 25, "#d4e2f5")  # 雪地
    for sx, sy in ((3, 4), (9, 2), (15, 6), (22, 3), (28, 5), (6, 12), (25, 11), (13, 10), (19, 8)):
        cv.px(sx, (sy + f) % 24, "#ffffff")                            # 飘雪
    # 大圣诞树（左）
    tx = 11
    cv.rect(tx - 1, 22, tx + 1, 25, "#8b5a2b")
    for i, w in enumerate((7, 6, 5, 4)):
        yy = 22 - i * 4
        for row in range(4):
            ww = w - row
            cv.rect(tx - ww, yy - row, tx + ww, yy - row, "#3a9d5d" if row % 2 else "#2f8a4f")
    _star(cv, tx, 5, "#ffd166" if f % 2 else "#fff3c4")                 # 树顶星闪
    for ox, oy, c in ((tx - 3, 18, "#e63946"), (tx + 2, 16, "#ffd166"), (tx - 2, 13, "#7fb5ff"),
                      (tx + 3, 20, "#ff8fab"), (tx, 10, "#e63946"), (tx - 4, 21, "#ffd166")):
        cv.px(ox, oy, c if (f + ox) % 3 else "#ffffff")                # 彩灯闪烁
    # 树下礼物
    cv.rect(3, 26, 7, 29, "#e63946"); cv.rect(5, 26, 5, 29, "#ffd166"); cv.px(5, 25, "#ffd166")
    cv.rect(9, 27, 13, 30, "#7fb5ff"); cv.rect(11, 27, 11, 30, "#fff3c4")
    cv.rect(14, 26, 18, 29, "#3a9d5d"); cv.rect(16, 26, 16, 29, "#ff8fab"); cv.px(16, 25, "#ff8fab")
    # 宠物（右）挂装饰
    px, py = 25, 18 + (1 if f % 2 else 0)
    cv.ellipse(px, py, 5, 5, shade(base, 0.6))
    cv.ellipse(px, py, 4.3, 4.3, base)
    cv.px(px - 3, py - 4, accent); cv.px(px + 3, py - 4, accent)
    cv.px(px - 2, py - 1, "#3a2e39"); cv.px(px + 2, py - 1, "#3a2e39")
    cv.px(px - 2, py - 2, base); cv.px(px + 2, py - 2, base)
    cv.px(px, py + 1, "#ff9eb5")
    cv.px(px - 3, py + 1, "#ff9eb5"); cv.px(px + 3, py + 1, "#ff9eb5")
    cv.rect(px - 5, py - 2, px - 7, py - 3, base)                      # 伸手向树
    cv.px(px - 8, py - 3, "#e63946" if f % 2 else "#ffd166")           # 手中挂饰
    return cv.g

def render_chat_icon(tail: str = "left", shape: str = "ellipse") -> Grid:
    """像素风聊天按钮：椭圆气泡+三个点+实心三角尖尖，朝向宠物。"""
    cv = Canvas(16, 16)
    out, fill, dot = "#ff8fab", "#fff5f8", "#a04a68"
    if shape == "cloud":
        bumps = ((8, 7, 5.2, 3.6), (5, 5.5, 2.6, 2.6), (8, 4.5, 3, 3), (11, 5.5, 2.6, 2.6))
        for cx, cy, rx, ry in bumps:
            cv.ellipse(cx, cy, rx, ry, out)
        for cx, cy, rx, ry in bumps:
            cv.ellipse(cx, cy, rx - 1, ry - 1, fill)
    elif shape == "circle":
        cv.ellipse(8, 7, 5.5, 5.5, out); cv.ellipse(8, 7, 4.5, 4.5, fill)
    else:  # ellipse 椭圆
        cv.ellipse(8, 7, 6.5, 4.8, out); cv.ellipse(8, 7, 5.5, 3.8, fill)
    for dx in (6, 8, 10):
        cv.px(dx, 7, dot)
    # 尖尖：从气泡底部宽基逐渐收细到尖端（实心三角，有过渡）
    rows = [(11, 4, 8), (12, 3, 5), (13, 2, 2)]   # 短尾：宽基快速收尖
    if tail == "right":
        rows = [(y, 15 - x1, 15 - x0) for (y, x0, x1) in rows]
    for y, x0, x1 in rows:
        cv.rect(x0, y, x1, y, fill)
    for i, (y, x0, x1) in enumerate(rows):
        if i > 0:                       # 基部不描边，与气泡自然相连
            cv.px(x0, y, out)
        cv.px(x1, y, out)
    return cv.g

# 地图地点坐标（像素世界）
MAP_LOCS = {
    "家": (5, 26), "缓存森林": (9, 7), "回收站海滩": (25, 6), "堆栈山谷": (27, 17),
    "日志湖": (18, 11), "像素草原": (13, 20), "临时文件市集": (22, 24),
    "彩虹管道": (26, 11), "朋友家": (16, 8), "隔壁终端的猫窝": (20, 19),
}

def _map_path(home, dest, t):
    """home→dest 的弯曲路径采样（二次贝塞尔），t∈[0,1]。"""
    mx = (home[0] + dest[0]) / 2 + 4
    my = (home[1] + dest[1]) / 2 - 3
    x = (1-t)**2*home[0] + 2*(1-t)*t*mx + t*t*dest[0]
    y = (1-t)**2*home[1] + 2*(1-t)*t*my + t*t*dest[1]
    return x, y

def render_map_scene(g: dict, frame: int = 0, dest: str = "缓存森林", progress: float = 0.0) -> Grid:
    """出行地图： parchment 底图 + 地点 + 虚线路径 + 宠物沿路移动，表示出去玩了。"""
    cv = Canvas()
    base = g["base"]; accent = g["accent"]
    cv.rect(0, 0, 32, 32, "#f5e6c8")
    cv.rect(0, 0, 32, 1, "#d9c9a8"); cv.rect(0, 31, 32, 31, "#d9c9a8")
    cv.rect(0, 0, 1, 32, "#d9c9a8"); cv.rect(31, 0, 31, 32, "#d9c9a8")
    for x in range(5, 32, 6):                       # 经纬网格
        for y in range(2, 31):
            cv.px(x, y, "#e8d8b8")
    for y in range(5, 31, 6):
        for x in range(2, 31):
            cv.px(x, y, "#e8d8b8")
    home = MAP_LOCS["家"]
    dx, dy = MAP_LOCS.get(dest, MAP_LOCS["缓存森林"])
    for name, (lx, ly) in MAP_LOCS.items():         # 其它地点淡点
        if name not in ("家", dest):
            cv.px(lx, ly, "#c8b898"); cv.px(lx+1, ly, "#c8b898")
    # 家（小房子）
    cv.rect(3, 25, 7, 28, "#c86b4a"); cv.rect(4, 26, 6, 27, "#fff3c4")
    for i, w in enumerate((3, 2, 1)):
        cv.rect(5 - w, 24 - i, 5 + w, 24 - i, "#e07a5f")
    cv.px(5, 27, "#8b5a2b")
    # 目的地（旗标）
    cv.rect(dx, dy - 3, dx, dy, "#8b5a2b")
    cv.rect(dx + 1, dy - 3, dx + 3, dy - 2, "#e63946")
    cv.ellipse(dx, dy + 1, 2, 1, "#3a9d5d")
    # 虚线路径
    for i in range(0, 21):
        t = i / 20
        if i % 2 == 0:
            px, py = _map_path(home, (dx, dy), t)
            cv.px(px, py, "#a0522d")
    # 宠物沿路移动
    t = max(0.0, min(1.0, progress))
    px, py = _map_path(home, (dx, dy), t)
    bob = 1 if frame % 2 else 0
    cv.ellipse(px, py - bob, 2.6, 2.6, shade(base, 0.6))
    cv.ellipse(px, py - bob, 2, 2, base)
    cv.px(px - 1.5, py - 2 - bob, accent); cv.px(px + 1.5, py - 2 - bob, accent)
    cv.px(px - 1, py - bob, "#3a2e39"); cv.px(px + 1, py - bob, "#3a2e39")
    cv.px(px, py + 1 - bob, "#ff9eb5")
    # 指南针
    cv.ring(28, 4, 2, 2, "#a0522d"); cv.px(28, 3, "#e63946"); cv.px(28, 5, "#a0522d")
    return cv.g

def render_side(g, stage, frame=0, accessory="none", action="idle"):
    """侧面轮廓：单眼、鼻突、尾巴在后、翅膀在背。"""
    cv = Canvas()
    if stage == "egg":
        render_egg(cv, g, 0.5, frame)
        return cv.g
    s = STAGE_SIZE.get(stage, 1.0)
    po = pose_for(action, frame) if isinstance(action, str) else pose_from_recipe(action, frame)
    base = g["base"]; accent = g["accent"]; outline = shade(base, 0.55)
    belly = mix(base, "#ffffff", 0.55); dark = "#3a2e39"
    feats = set(g.get("features", []))
    b = po["dy"]
    cx, cy = 15, 19 + b
    rx, ry = 9 * s, 9 * s * po["sy"]
    top = cy - ry
    # 翅膀（背侧，左）
    wf = -1 if int(frame) % 2 else 0
    if "wings_angel" in feats:
        cv.ellipse(cx - rx + 1, cy - 4 + wf, 3.5, 5.5, "#d8d8e8")
        cv.ellipse(cx - rx + 1, cy - 4 + wf, 2.7, 4.5, "#ffffff")
    elif "wings_small" in feats:
        cv.ellipse(cx - rx + 1, cy - 3 + wf, 2.8, 2.4, "#d8d8e8")
        cv.ellipse(cx - rx + 1, cy - 3 + wf, 2.0, 1.7, "#ffffff")
    # 尾巴（后侧左）
    tail = g.get("tail", "stub")
    if tail == "fluff":
        cv.ellipse(cx - rx - 1, cy + 1, 4, 4, outline); cv.ellipse(cx - rx - 1, cy + 1, 3.2, 3.2, mix(base, "#ffffff", 0.35))
    elif tail == "curl":
        cv.ellipse(cx - rx - 1, cy, 3, 3, outline); cv.ellipse(cx - rx - 1, cy, 2.2, 2.2, accent)
    elif tail == "stub":
        cv.ellipse(cx - rx - 1, cy + 3, 2.2, 2.2, outline); cv.ellipse(cx - rx - 1, cy + 3, 1.5, 1.5, base)
    # 耳（后侧）
    ear = g.get("ear", "round")
    if ear == "bunny":
        cv.ellipse(cx - 2, top - 3, 2.2, 4.5, outline); cv.ellipse(cx - 2, top - 3, 1.5, 3.6, base)
    elif ear == "point":
        for i in range(5):
            cv.rect(cx - 2 - i * 0.3, top - 4 + i, cx - 2 + i * 0.3, top - 4 + i, base)
    elif ear == "round":
        cv.ellipse(cx - 2, top - 1, 2.8, 2.8, outline); cv.ellipse(cx - 2, top - 1, 2, 2, base)
    elif ear == "droop":
        cv.ellipse(cx - rx + 2, cy - 4, 2.5, 4, outline); cv.ellipse(cx - rx + 2, cy - 4, 1.8, 3.2, shade(base, 0.9))
    # 身体
    cv.ellipse(cx, cy, rx + 1, ry + 1, outline)
    cv.ellipse(cx, cy, rx, ry, base)
    cv.ellipse(cx + rx * 0.3, cy + ry * 0.45, rx * 0.5, ry * 0.5, belly)
    # 鼻突（前侧右）
    cv.ellipse(cx + rx - 1, cy - 1, 2.5, 2, base)
    cv.px(cx + rx + 1, cy - 1, dark)
    # 单眼（前侧）
    ex = cx + rx * 0.35
    ey = cy - 3
    if po["eyes"] in ("closed", "sleepy") or frame == 1:
        cv.rect(ex - 1, ey, ex + 1, ey, dark)
    elif po["eyes"] == "happy":
        cv.px(ex - 1, ey, dark); cv.px(ex, ey - 1, dark); cv.px(ex + 1, ey, dark)
    else:
        cv.rect(ex - 1, ey - 1, ex, ey + 1, dark); cv.px(ex - 1, ey - 1, "#ffffff")
    cv.ellipse(ex + 2, ey + 3, 1.5, 1.2, mix("#ff9eb5", base, 0.25))
    # 脚
    cv.ellipse(cx + 2, cy + ry - 0.5, 2.5, 1.6, outline)
    cv.ellipse(cx - 3, cy + ry - 0.5, 2.5, 1.6, outline)
    if "back_stripes" in feats:
        for yy in (top + 2, top + 4):
            cv.rect(cx - 3, yy, cx + 2, yy, shade(accent, 0.85))
    return cv.g

def draw_outfit(cv, cx, cy, rx, ry, top, s, base, accent, dark, outfit, frame):
    """按装扮规则参数化绘制：相对体型定位缩放，避开脸/眼，防穿模。"""
    if not outfit:
        return
    kind = outfit.get("draw")
    sc = float(outfit.get("rules", {}).get("scale", 0.6))
    col = outfit.get("color", accent)
    ey, edx = cy - 3, 4.2 * s
    if kind == "santa_hat":
        w = rx * 0.75 * sc + 2
        cv.rect(cx - w, top + 1, cx + w, top + 2, "#ffffff")          # 白绒边
        tipx, tipy = cx + w * 0.6, top - 5 * sc - 1
        for i in range(int(5 * sc) + 2):                              # 红帽身
            ww = w * (1 - i / (5 * sc + 2))
            cv.rect(cx - ww + i * 0.3, top - i, cx + ww * 0.4 + i * 0.3, top - i, "#e63946")
        cv.ellipse(tipx, tipy, 1.6, 1.6, "#ffffff")                   # 绒球
    elif kind == "antlers":
        for sgn in (-1, 1):
            ax = cx + sgn * rx * 0.5
            cv.rect(ax, top - 4 * sc, ax, top, "#8b5a2b")
            cv.px(ax + sgn, top - 3 * sc, "#8b5a2b"); cv.px(ax + sgn * 2, top - 4 * sc, "#8b5a2b")
            cv.px(ax, top - 4 * sc, "#a0673a")
    elif kind == "beanie":
        cv.ellipse(cx, top - 1, rx * 0.7 * sc + 1, 3 * sc + 1, col)
        cv.rect(cx - rx * 0.7 * sc - 1, top + 1, cx + rx * 0.7 * sc + 1, top + 1, shade(col, 0.8))
        cv.ellipse(cx, top - 3 * sc - 1, 1.4, 1.4, "#ffffff")
    elif kind == "scarf":
        ny = cy + ry * 0.25
        for x in range(int(cx - rx), int(cx + rx) + 1):
            for yy in (ny, ny + 1):
                if cv.inside_body(x, yy, cx, cy, rx, ry):
                    cv.px(x, yy, col if yy == ny else shade(col, 0.82))
        cv.rect(cx + rx * 0.4, ny + 2, cx + rx * 0.4 + 1, ny + 4, col)
    elif kind == "holding_bowl":
        bx, by = cx + rx * 0.55, cy + ry * 0.5
        cv.ellipse(bx, by, 3.5 * sc + 1, 2 * sc + 1, "#ffffff")
        cv.ellipse(bx, by - 1, 3 * sc + 0.5, 1.2, "#f0f0f5")
        for dx in (-1.5, 0, 1.5):
            cv.ellipse(bx + dx, by - 1.5, 1, 1, "#fff8e7")
        if frame % 2:                                                  # 热气
            cv.px(bx - 1, by - 4, "#e8e8f0"); cv.px(bx + 1, by - 5, "#e8e8f0")
    elif kind == "holding_gift":
        bx, by = cx + rx * 0.55, cy + ry * 0.5
        w = 3 * sc + 1
        cv.rect(bx - w, by - w, bx + w, by + w, "#e63946")
        cv.rect(bx, by - w, bx, by + w, "#ffd166"); cv.rect(bx - w, by, bx + w, by, "#ffd166")
        cv.px(bx - 1, by - w - 1, "#ffd166"); cv.px(bx + 1, by - w - 1, "#ffd166")
    elif kind == "aura_snow":
        for dx, dy in ((-rx - 2, top + 2), (rx + 2, top + 4), (-rx - 1, cy), (rx + 1, cy - 3)):
            yy = dy + (frame % 2)
            cv.px(cx + dx, yy, "#ffffff"); cv.px(cx + dx - 1, yy, "#dff1ff"); cv.px(cx + dx + 1, yy, "#dff1ff")
    elif kind == "aura_steam":
        for i, dx in enumerate((-2, 0, 2)):
            yy = top - 2 - i - (frame % 2)
            cv.px(cx + dx, yy, "#e8e8f0"); cv.px(cx + dx, yy - 1, "#f5f5fa")
    elif kind == "cape":
        for sgn in (-1, 1):
            cv.rect(cx + sgn * rx, cy - 2, cx + sgn * (rx + 2), cy + ry - 2, col)
    elif kind == "glasses":
        for ex in (cx - edx, cx + edx):
            cv.ring(ex, ey, 2.6, 2.4, "#5a4a42")
        cv.rect(cx - 1, ey, cx + 1, ey, "#5a4a42")
    elif kind == "military_cap":
        w = rx * 0.7 * sc + 2
        cv.ellipse(cx, top - 1, w, 3 * sc + 1, "#4a5d3a")          # 军绿帽身
        cv.rect(cx - w, top + 1, cx + w, top + 1, "#3a4a2e")        # 帽檐
        cv.rect(cx - w * 0.5, top + 2, cx + w * 0.5, top + 2, "#2e3a24")
        cv.px(cx, top - 1, "#e63946"); cv.px(cx - 1, top - 1, "#e63946"); cv.px(cx + 1, top - 1, "#e63946")
        cv.px(cx, top - 2, "#ffd166")                               # 红星帽徽
    elif kind == "white_flower":
        fx, fy = cx - rx * 0.5, cy - 1
        for dx, dy in ((-2,0),(2,0),(0,-2),(0,2),(-1,-1),(1,-1),(-1,1),(1,1)):
            cv.px(fx + dx, fy + dy, "#ffffff")
        cv.ellipse(fx, fy, 1.2, 1.2, "#f5f5dc")
        cv.px(fx, fy, "#ffd166")
        cv.rect(fx, fy + 2, fx, fy + 4, "#6b8e5a")                  # 花茎
    elif kind == "holding_redpacket":
        bx, by = cx + rx * 0.55, cy + ry * 0.5
        w = 3 * sc + 1
        cv.rect(bx - w, by - w - 1, bx + w, by + w, "#e63946")
        cv.rect(bx - w, by - w - 1, bx + w, by - w, "#c1121f")
        cv.ellipse(bx, by - 1, 1.4, 1.4, "#ffd166"); cv.px(bx, by - 1, "#fff3c4")
    elif kind == "holding_zongzi":
        bx, by = cx + rx * 0.55, cy + ry * 0.5
        for i, w in enumerate((3, 2, 1)):
            cv.rect(bx - w, by - i, bx + w, by - i, "#6b8e5a" if i % 2 else "#5a7d4a")
        cv.px(bx, by - 3, "#fff8e7"); cv.rect(bx - 2, by - 1, bx + 2, by - 1, "#ffd166")
    elif kind == "pumpkin_hat":
        w = rx * 0.7 * sc + 1
        cv.ellipse(cx, top - 1, w, 3 * sc + 1, "#ff9e6d")
        cv.rect(cx, top - 3 * sc - 2, cx, top - 1, "#6b8e5a")
        cv.px(cx - 2, top - 1, "#3a2e39"); cv.px(cx + 2, top - 1, "#3a2e39")
        cv.px(cx, top, "#3a2e39")
    elif kind == "witch_hat":
        w = rx * 0.8 * sc + 1
        cv.rect(cx - w, top + 1, cx + w, top + 2, "#5a3a6e")        # 帽檐
        for i in range(int(6 * sc) + 2):                            # 尖帽身
            ww = w * (1 - i / (6 * sc + 2))
            cv.rect(cx - ww + i * 0.4, top - i, cx + ww * 0.3 + i * 0.4, top - i, "#6b4a8e")
        cv.rect(cx - w * 0.5, top, cx + w * 0.5, top, "#ffd166")    # 帽带
    elif kind == "party_hat":
        w = rx * 0.5 * sc + 1
        for i in range(int(5 * sc) + 2):
            ww = w * (1 - i / (5 * sc + 2))
            c = "#ff8fab" if i % 2 else "#7fb5ff"
            cv.rect(cx - ww, top - i, cx + ww, top - i, c)
        cv.ellipse(cx, top - 5 * sc - 1, 1.3, 1.3, "#ffd166")
    elif kind == "aura_hearts":
        for dx, dy in ((-rx - 2, top + 2), (rx + 2, top + 3), (-rx - 1, cy), (rx + 1, cy - 3)):
            yy = dy - (frame % 2); c = "#ff8fab"
            cv.px(cx + dx - 1, yy, c); cv.px(cx + dx + 1, yy, c)
            cv.rect(cx + dx - 1, yy + 1, cx + dx + 1, yy + 1, c); cv.px(cx + dx, yy + 2, c)
    elif kind == "sachet":
        bx, by = cx - rx * 0.5, cy + ry * 0.3
        cv.ellipse(bx, by, 2 * sc + 1, 2.5 * sc + 1, "#e63946")
        cv.rect(bx - 1, by - 2 * sc - 2, bx + 1, by - 2 * sc - 1, "#ffd166")
        cv.px(bx, by, "#ffd166"); cv.rect(bx, by + 2 * sc + 1, bx, by + 3 * sc + 2, "#ffd166")

def render_egg(cv: Canvas, g: dict, progress: float, frame: int):
    dx = 1 if frame else 0
    cx, cy = 16 + dx, 18
    outline = shade(g["accent"], 0.7)
    cv.ellipse(cx, cy, 9, 11, outline)
    cv.ellipse(cx, cy, 8, 10, "#fff8e7")
    cv.ellipse(cx - 3, cy - 4, 2, 2, mix(g["accent"], "#ffffff", 0.4))
    cv.ellipse(cx + 3, cy + 2, 1.6, 1.6, mix(g["accent"], "#ffffff", 0.4))
    cv.ellipse(cx - 1, cy + 5, 1.2, 1.2, mix(g["accent"], "#ffffff", 0.4))
    cv.px(cx - 3, cy - 7, "#ffffff"); cv.px(cx - 2, cy - 7, "#ffffff")
    if progress > 0.35:
        crack = shade(g["accent"], 0.55)
        pts = [(cx - 6, cy), (cx - 4, cy - 1), (cx - 2, cy + 1), (cx, cy - 1), (cx + 2, cy + 1), (cx + 4, cy - 1), (cx + 6, cy)]
        for x, y in pts:
            cv.px(x, y, crack)
        if progress > 0.7:
            for x, y in [(cx - 2, cy + 2), (cx - 1, cy + 3), (cx + 2, cy + 2), (cx + 3, cy + 3)]:
                cv.px(x, y, crack)
            _star(cv, cx + 7, cy - 8, "#ffd166")


# ---------------- actions & poses ----------------
ACTIONS = ["idle", "blink", "hop", "walk", "sleep", "wave", "wag", "turn",
           "eat", "look", "lie", "sparkle", "stretch", "rest", "tv", "game", "room",
           "dumpling", "xmas_tree", "lantern", "mooncake", "bow",
           "gift", "balloon", "book", "cake", "snowman", "cookie",
           "firecracker", "redpacket", "couplet", "zongzi", "dragonboat", "flag",
           "fireworks", "pumpkin", "hearts", "music", "think", "hug", "explore"]

PROP_KEYS = ["arm", "zzz", "stars", "crumbs", "tv", "game", "room", "blanket",
             "dumpling", "tree", "lantern", "mooncake", "bow", "puff",
             "gift", "balloon", "book", "cake", "snowman", "cookie",
             "firecracker", "redpacket", "couplet", "zongzi", "dragonboat", "flag",
             "fireworks", "pumpkin", "hearts", "music", "think", "hug", "explore"]

def _base_pose() -> dict:
    return dict(dx=0, dy=0, sx=1.0, sy=1.0, eyes=None, mouth=None, hide_face=False,
                arm=False, zzz=False, stars=False, crumbs=False, tail_dx=0,
                foot_alt=False, eye_shift=0, puff=False, tv=False, game=False, room=False, blanket=False,
                dumpling=False, tree=False, lantern=False, mooncake=False, bow=False,
                gift=False, balloon=False, book=False, cake=False, snowman=False, cookie=False,
                firecracker=False, redpacket=False, couplet=False, zongzi=False, dragonboat=False,
                flag=False, fireworks=False, pumpkin=False, hearts=False, music=False, think=False, hug=False,
                explore=False)

def pose_from_recipe(recipe: dict, frame: int) -> dict:
    """LLM 编创的动作配方 → 姿势（参数空间内组合，保证可渲染）。"""
    p = _base_pose()
    dy = recipe.get("dy") or [0]
    dx = recipe.get("dx") or [0]
    sy = recipe.get("sy") or [1.0]
    n = max(len(dy), len(dx), len(sy))
    f = frame % n
    p["dy"] = dy[f % len(dy)]
    p["dx"] = dx[f % len(dx)]
    p["sy"] = sy[f % len(sy)]
    if recipe.get("eyes"):
        p["eyes"] = recipe["eyes"]
    if recipe.get("mouth"):
        p["mouth"] = recipe["mouth"]
    p["eye_shift"] = recipe.get("eye_shift", 0)
    p["tail_dx"] = recipe.get("tail_dx", 0)
    for prop in recipe.get("props", []):
        if prop in p:
            p[prop] = True
    return p

def pose_for(action: str, frame: int) -> dict:
    f = frame
    p = _base_pose()
    if action == "idle":
        p["dy"] = 1 if f % 2 else 0
    elif action == "blink":
        p["eyes"] = "closed"
    elif action == "hop":
        p["dy"] = [0, -3, -4, -1][f % 4]
        if f % 4 == 3:
            p["sy"] = 0.9
    elif action == "walk":
        p["dx"] = [-2, -1, 1, 2][f % 4]
        p["dy"] = 0 if f % 2 else 1
        p["foot_alt"] = True
    elif action == "sleep":
        p["dy"] = 2; p["sy"] = 0.85; p["eyes"] = "closed"; p["zzz"] = True
    elif action == "wave":
        p["arm"] = True; p["eyes"] = "happy"
    elif action == "wag":
        p["tail_dx"] = 2 if f % 2 else -1
    elif action == "turn":
        p["hide_face"] = True; p["puff"] = f % 2 == 1
    elif action == "eat":
        p["mouth"] = "o"; p["crumbs"] = True
    elif action == "look":
        p["eye_shift"] = 2 if f % 2 else -2
    elif action == "lie":
        p["sy"] = 0.7; p["dy"] = 3; p["eyes"] = "sleepy"
    elif action == "sparkle":
        p["dy"] = -2 if f % 2 else 0; p["stars"] = True; p["eyes"] = "happy"
    elif action == "stretch":
        p["sy"] = 1.15 if f % 2 else 0.92
    elif action == "rest":
        p["sy"] = 0.72; p["dy"] = 3; p["eyes"] = "closed"; p["blanket"] = True; p["zzz"] = True
    elif action == "tv":
        p["eye_shift"] = 2; p["eyes"] = "dot"; p["tv"] = True; p["dy"] = 1
    elif action == "game":
        p["eyes"] = "dot"; p["mouth"] = "o"; p["game"] = True; p["dy"] = 1
    elif action == "room":
        p["sy"] = 0.78; p["dy"] = 2; p["eyes"] = "closed"; p["room"] = True; p["zzz"] = True
    elif action == "dumpling":
        p["eyes"] = "happy"; p["mouth"] = "w"; p["dumpling"] = True
    elif action == "xmas_tree":
        p["eye_shift"] = 2; p["eyes"] = "dot"; p["tree"] = True
    elif action == "gift":
        p["eyes"] = "happy"; p["gift"] = True; p["dy"] = -1 if f % 2 else 0
    elif action == "balloon":
        p["eyes"] = "happy"; p["balloon"] = True
    elif action == "book":
        p["eyes"] = "dot"; p["eye_shift"] = 1; p["book"] = True; p["dy"] = 1
    elif action == "cake":
        p["eyes"] = "happy"; p["mouth"] = "w"; p["cake"] = True
    elif action == "snowman":
        p["eyes"] = "happy"; p["snowman"] = True
    elif action == "cookie":
        p["mouth"] = "o"; p["cookie"] = True; p["crumbs"] = True
    elif action == "firecracker":
        p["eyes"] = "happy"; p["firecracker"] = True; p["dy"] = -1 if f % 2 else 0
    elif action == "redpacket":
        p["eyes"] = "happy"; p["redpacket"] = True
    elif action == "couplet":
        p["eyes"] = "happy"; p["couplet"] = True
    elif action == "zongzi":
        p["eyes"] = "happy"; p["mouth"] = "w"; p["zongzi"] = True
    elif action == "dragonboat":
        p["eyes"] = "happy"; p["dragonboat"] = True
    elif action == "flag":
        p["eyes"] = "happy"; p["flag"] = True; p["arm"] = True
    elif action == "fireworks":
        p["eyes"] = "sparkle"; p["fireworks"] = True; p["dy"] = -1 if f % 2 else 0
    elif action == "pumpkin":
        p["eyes"] = "happy"; p["pumpkin"] = True
    elif action == "hearts":
        p["eyes"] = "happy"; p["hearts"] = True
    elif action == "music":
        p["eyes"] = "happy"; p["music"] = True; p["dy"] = 1 if f % 2 else 0
    elif action == "think":
        p["eyes"] = "dot"; p["eye_shift"] = 2; p["think"] = True
    elif action == "hug":
        p["eyes"] = "happy"; p["hug"] = True
    elif action == "explore":
        p["eyes"] = "happy"; p["eye_shift"] = 1; p["explore"] = True; p["dy"] = -1 if f % 2 else 0
    elif action == "lantern":
        p["eyes"] = "happy"; p["lantern"] = True
    elif action == "mooncake":
        p["eyes"] = "happy"; p["mooncake"] = True
    elif action == "bow":
        p["dy"] = 2; p["sy"] = 0.92; p["eyes"] = "closed"; p["bow"] = True
    return p

def render_pet(g: dict, stage: str, frame: int = 0, accessory: str = "none",
               egg_progress: float = 0.0, action: str = "idle", outfit: dict | None = None,
               view: str = "front") -> Grid:
    cv = Canvas()
    if stage == "egg":
        render_egg(cv, g, egg_progress, frame)
        return cv.g

    if view == "side":
        return render_side(g, stage, frame, accessory, action)
    s = STAGE_SIZE.get(stage, 1.0)
    from . import animation
    po = animation.sample(action, frame)
    if view == "back":
        po["hide_face"] = True
    b = po["dy"]
    base = g["base"]; accent = g["accent"]
    outline = shade(base, 0.55)
    belly = mix(base, "#ffffff", 0.55)
    dark = "#3a2e39"
    feats = set(g.get("features", []))

    cx, cy = 16 + po["dx"], 19 + b
    rx, ry = 10 * s * po["sx"], 9 * s * po["sy"]
    top = cy - ry

    # ---- tail (behind body) ----
    tail = g.get("tail", "stub")
    tx = cx + rx + 0.5 + po["tail_dx"]
    if po["hide_face"]:  # 背身时尾巴居中
        tx = cx
    if tail == "stub":
        cv.ellipse(tx + 1, cy + 3, 2.5, 2.5, outline); cv.ellipse(tx + 1, cy + 3, 1.8, 1.8, base)
    elif tail == "curl":
        cv.ellipse(tx + 1, cy + 1, 3, 3, outline); cv.ellipse(tx + 1, cy + 1, 2.3, 2.3, accent)
        cv.ellipse(tx + 1, cy + 1, 1.1, 1.1, belly)
    elif tail == "fluff":
        cv.ellipse(tx + 1, cy, 4.5, 4.5, outline); cv.ellipse(tx + 1, cy, 3.6, 3.6, mix(base, "#ffffff", 0.35))
        cv.px(tx, cy - 2, "#ffffff")

    # ---- ears (behind body top) ----
    ear = g.get("ear", "round")
    ey = top + 1
    if ear == "round":
        for ex in (cx - 6 * s, cx + 6 * s):
            cv.ellipse(ex, ey - 2, 3.2, 3.2, outline); cv.ellipse(ex, ey - 2, 2.4, 2.4, base)
            cv.ellipse(ex, ey - 2, 1.2, 1.2, accent)
    elif ear == "point":
        for ex, sgn in ((cx - 6 * s, -1), (cx + 6 * s, 1)):
            for i in range(6):
                w = i * 0.55
                cv.rect(ex - w, ey - 6 + i, ex + w, ey - 6 + i, outline if i < 1 else base)
            cv.px(ex, ey - 4, accent); cv.px(ex, ey - 3, accent)
    elif ear == "bunny":
        for ex in (cx - 4.5 * s, cx + 4.5 * s):
            cv.ellipse(ex, ey - 4, 2.6, 4.6, outline); cv.ellipse(ex, ey - 4, 1.9, 3.8, base)
            cv.ellipse(ex, ey - 4, 0.9, 2.6, mix(accent, "#ffffff", 0.3))
    elif ear == "droop":
        for ex in (cx - rx + 1, cx + rx - 1):
            cv.ellipse(ex, cy - 4, 3, 4.5, outline); cv.ellipse(ex, cy - 4, 2.2, 3.7, shade(base, 0.9))

    # ---- wings (behind body) ----
    wf = -1 if int(frame) % 2 else 0
    if "wings_angel" in feats:
        for wx, sgn in ((cx - rx - 1, -1), (cx + rx + 1, 1)):
            cv.ellipse(wx, cy - 4 + wf, 3.4, 5.2, "#d8d8e8")
            cv.ellipse(wx, cy - 4 + wf, 2.6, 4.4, "#ffffff")
            cv.px(wx + sgn, cy - 6 + wf, "#e8e8f5")
    elif "wings_small" in feats:
        for wx in (cx - rx - 0.5, cx + rx + 0.5):
            cv.ellipse(wx, cy - 3 + wf, 2.6, 2.2, "#d8d8e8")
            cv.ellipse(wx, cy - 3 + wf, 1.9, 1.6, "#ffffff")

    # ---- body ----
    cv.ellipse(cx, cy, rx + 1, ry + 1, outline)
    cv.ellipse(cx, cy, rx, ry, base)
    if not po["hide_face"]:
        cv.ellipse(cx, cy + ry * 0.45, rx * 0.62, ry * 0.5, belly)

    # ---- pattern ----
    pat = g.get("pattern", "none")
    pc = mix(accent, base, 0.25)
    if pat == "stripes":
        for yy in (top + 1.5, top + 3.5):
            for x in range(int(cx - 4), int(cx + 5)):
                if cv.inside_body(x, yy, cx, cy, rx - 0.5, ry - 0.5):
                    cv.px(x, yy, pc)
    elif pat == "spots":
        for sx, sy in ((cx - 6, cy + 3), (cx + 6, cy + 2), (cx + 3, cy + 6)):
            cv.ellipse(sx, sy, 1.4, 1.4, pc)
    elif pat == "star":
        _star(cv, cx, top + 2, mix(accent, "#ffffff", 0.2))

    # ---- feet ----
    fy = cy + ry - 0.5
    for j, fx in enumerate((cx - 4.5 * s, cx + 4.5 * s)):
        fy2 = fy - (1 if po["foot_alt"] and (frame % 2 == j) else 0)
        cv.ellipse(fx, fy2, 2.6, 1.8, outline); cv.ellipse(fx, fy2 - 0.3, 2, 1.3, shade(base, 0.92))

    # ---- face ----
    eye_y = cy - 3
    eye_dx = 4.2 * s
    eyes = po["eyes"] or g.get("eyes", "dot")
    blink = False
    for ex in (() if po["hide_face"] else (cx - eye_dx + po["eye_shift"], cx + eye_dx + po["eye_shift"])):
        if blink or eyes in ("sleepy", "closed"):
            cv.rect(ex - 1, eye_y, ex + 1, eye_y, dark)
        elif eyes == "happy":
            cv.px(ex - 1, eye_y, dark); cv.px(ex, eye_y - 1, dark); cv.px(ex + 1, eye_y, dark)
        elif eyes == "sparkle":
            cv.rect(ex - 1, eye_y - 1, ex + 1, eye_y + 1, dark)
            cv.px(ex - 1, eye_y - 1, "#ffffff"); cv.px(ex + 1, eye_y, "#ffffff")
            cv.px(ex, eye_y - 2, mix("#ffffff", base, 0.2))
        else:  # dot
            cv.rect(ex - 1, eye_y - 1, ex, eye_y + 1, dark)
            cv.px(ex - 1, eye_y - 1, "#ffffff")
    # cheeks
    if po["hide_face"]:
        eyes = None
    cheek = "#ff9eb5" if "blush_glow" not in feats else "#ff7fa8"
    cr = 1.6 if "blush_glow" not in feats else 2.2
    for chx in (() if po["hide_face"] else (cx - eye_dx - 3, cx + eye_dx + 3)):
        cv.ellipse(chx, eye_y + 3, cr, cr * 0.8, mix(cheek, base, 0.25), clip=(cx, cy, rx - 0.4, ry - 0.4))
        if "blush_glow" in feats:
            cv.px(chx - 1, eye_y + 2, "#ffffff")
    # mouth
    my = eye_y + 4
    mouth = po["mouth"] or g.get("mouth", "w")
    if po["hide_face"]:
        mouth = None
    if mouth is None:
        pass
    elif mouth == "w":
        for dx, dy in ((-2, -1), (-1, 0), (0, -1), (1, 0), (2, -1)):
            cv.px(cx + dx, my + dy, dark)
    elif mouth == "smile":
        cv.px(cx - 1, my, dark); cv.px(cx, my + 0.5, dark); cv.px(cx + 1, my, dark)
    else:
        cv.ellipse(cx, my, 1.2, 1.2, dark)

    # ---- front features ----
    if "star_mark" in feats:
        _star(cv, cx, top + 2, "#ffd166")
    if "horn" in feats:
        for i in range(5):
            w = max(0, (4 - i) * 0.45)
            cv.rect(cx - w, top - 5 + i, cx + w, top - 5 + i, "#ffd166" if i % 2 else "#ffb347")
        cv.px(cx, top - 5, "#fff3c4")
    if "halo" in feats:
        cv.ring(cx, 1.5 + wf * 0.5, 4.5, 1.4, "#ffd166")
        cv.px(cx - 3, 0.5 + wf * 0.5, "#fff3c4")
    if "antenna" in feats:
        cv.rect(cx, top - 5, cx, top - 1, shade(base, 0.7))
        cv.ellipse(cx, top - 6, 1.6, 1.6, accent)
        cv.px(cx - 0.5, top - 6.5, "#ffffff")

    # ---- extended mutation features ----
    if "flower" in feats:
        fx, fy = cx - 4, top - 1
        for dx, dy in ((-1,0),(1,0),(0,-1),(0,1)):
            cv.px(fx+dx, fy+dy, "#ff8fab")
        cv.px(fx, fy, "#ffd166")
    if "whiskers" in feats:
        for sgn in (-1, 1):
            wx = cx + sgn * (eye_dx + 4)
            for dy in (-1, 1):
                cv.px(wx, eye_y + 2 + dy, shade(base, 0.6))
                cv.px(wx + sgn, eye_y + 2 + dy, shade(base, 0.6))
    if "belly_heart" in feats:
        hx, hy = cx, cy + int(ry * 0.45)
        cv.px(hx-1, hy-1, "#ff8fab"); cv.px(hx+1, hy-1, "#ff8fab")
        cv.rect(hx-1, hy, hx+1, hy, "#ff8fab"); cv.px(hx, hy+1, "#ff8fab")
    if "paw_socks" in feats:
        for fx in (cx - 4.5 * s, cx + 4.5 * s):
            cv.ellipse(fx, cy + ry - 0.3, 1.8, 1.0, "#ffffff")
    if "freckles" in feats:
        for sgn in (-1, 1):
            chx = cx + sgn * (eye_dx + 3)
            for dx, dy in ((-1,0),(1,0),(0,1)):
                cv.px(chx+dx, eye_y+3+dy, shade(accent, 0.8))
    if "back_stripes" in feats:
        for yy in (top + 1, top + 3):
            for x in range(int(cx - 3), int(cx + 4)):
                if cv.inside_body(x, yy, cx, cy, rx - 0.5, ry - 0.5):
                    cv.px(x, yy, shade(accent, 0.85))
    if "ear_tuft" in feats:
        for ex in (cx - 6 * s, cx + 6 * s):
            cv.px(ex, top - 1, accent); cv.px(ex, top - 2, accent); cv.px(ex + 1, top - 1, accent)
    if "tail_star" in feats:
        _star(cv, cx + rx + 1, cy - 1, "#ffd166")
    if "bubbles" in feats:
        cv.ring(cx - rx - 2, top + 1, 1.6, 1.6, "#bfe3ff")
        cv.ring(cx + rx + 2, top - 1 + (frame % 2), 1.2, 1.2, "#bfe3ff")
        cv.px(cx - rx - 2, top, "#ffffff")
    if "crown_mini" in feats:
        for dx in (-2, 0, 2):
            cv.rect(cx + dx, top - 2, cx + dx, top, "#ffd166")
        cv.rect(cx - 2, top, cx + 2, top, "#ffb347")
        cv.px(cx, top - 3, "#ff8fab")
    if "third_eye" in feats:
        cv.rect(cx - 1, top + 2, cx, top + 3, dark)
        cv.px(cx - 1, top + 2, "#ffffff")
    if "scarf" in feats:
        ny = cy + int(ry * 0.55)
        cv.rect(cx - rx * 0.7, ny, cx + rx * 0.7, ny + 1, "#ff8fab")
        cv.rect(cx + rx * 0.4, ny + 2, cx + rx * 0.55, ny + 4, "#ff8fab")
        cv.px(cx - rx * 0.3, ny, "#ffd1e0")
    if "ear_bell" in feats:
        ex = cx + 6 * s
        cv.px(ex, top - 1, "#ffd166")
        cv.ellipse(ex, top, 1.2, 1.2, "#ffd166")
        cv.px(ex, top + 1, "#b8860b")
    if "tail_ribbon" in feats:
        tx, ty = cx + rx + 0.5, cy - 1
        cv.px(tx - 1, ty - 1, "#ff8fab"); cv.px(tx + 1, ty - 1, "#ff8fab")
        cv.px(tx, ty, "#ffb3c6")
        cv.px(tx - 1, ty + 1, "#ff8fab"); cv.px(tx + 1, ty + 1, "#ff8fab")
    if "cheek_star" in feats:
        _star(cv, cx + eye_dx + 3, eye_y + 2, "#ffd166")
    if "back_cape" in feats:
        cc = mix(accent, "#7f5af0", 0.5)
        cv.rect(cx - rx - 1, cy - 2, cx - rx + 1, cy + ry - 1, cc)
        cv.rect(cx + rx - 1, cy - 2, cx + rx + 1, cy + ry - 1, cc)
        cv.rect(cx - rx + 1, cy + ry - 1, cx + rx - 1, cy + ry, cc)
        cv.px(cx - rx - 1, cy - 2, "#ffd166"); cv.px(cx + rx + 1, cy - 2, "#ffd166")
    if "feet_boots" in feats:
        for fx in (cx - 4.5 * s, cx + 4.5 * s):
            cv.ellipse(fx, cy + ry - 0.2, 2.0, 1.2, "#ffb347")
            cv.px(fx, cy + ry - 1, "#fff3c4")
    if "nose_heart" in feats:
        ny = eye_y + 2
        cv.px(cx - 0.5, ny, "#ff8fab"); cv.px(cx + 0.5, ny, "#ff8fab")
        cv.px(cx, ny + 1, "#ff8fab")
    if "aura_hearts" in feats:
        hx, hy = cx - rx - 2, top + 2 - (frame % 2)
        cv.px(hx - 1, hy, "#ff8fab"); cv.px(hx + 1, hy, "#ff8fab")
        cv.rect(hx - 1, hy + 1, hx + 1, hy + 1, "#ff8fab")
        cv.px(hx, hy + 2, "#ff8fab")
        cv.px(cx + rx + 2, top + (frame % 2), "#ffb3c6")
    if "moon_mark" in feats:
        cv.ring(cx, top + 2, 1.6, 1.6, "#fff3c4")
        cv.rect(cx + 0.5, top + 1, cx + 2, top + 3, base)
    if "glasses" in feats:
        cv.ring(cx - eye_dx, eye_y, 2.4, 2.2, "#6b5b6e")
        cv.ring(cx + eye_dx, eye_y, 2.4, 2.2, "#6b5b6e")
        cv.rect(cx - eye_dx + 2, eye_y, cx + eye_dx - 2, eye_y, "#6b5b6e")

    # ---- action extras ----
    if po["arm"]:
        ax, ay = cx + rx - 2, cy - 4 - (1 if frame % 2 else 0)
        cv.ellipse(ax, ay, 2.2, 2.6, outline); cv.ellipse(ax, ay, 1.5, 1.9, base)
    if po["zzz"]:
        zc = "#9aa0c0"
        zx, zy = cx + rx - 1, top - 3 - (1 if frame % 2 else 0)
        for dx, dy in ((0, 0), (1, 0), (2, 0), (1, 1), (0, 2), (1, 2), (2, 2)):
            cv.px(zx + dx, zy + dy, zc)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            cv.px(zx + 4, zy - 3 + dy, zc) if False else None
        cv.px(zx + 4, zy - 3, zc); cv.px(zx + 5, zy - 3, zc)
        cv.px(zx + 4, zy - 2, zc); cv.px(zx + 5, zy - 2, zc)
    if po["stars"]:
        import math
        star_pos = [(cx-rx-3, top+3),(cx+rx+3, top+1),(cx-rx-1, top-2),(cx+rx+2, top-3),
                    (cx, top-4),(cx-rx-4, cy-2),(cx+rx+4, cy)]
        for i,(sx,sy) in enumerate(star_pos):
            tw = 0.5 + 0.5*math.sin(frame*3 + i*1.5)   # 闪烁
            if tw < 0.3:
                continue
            _star(cv, sx, sy, mix("#ffd166", "#ffffff", tw*0.7))
    if po["crumbs"] and frame % 2:
        cv.px(cx + 4, my + 2, shade(accent, 0.8)); cv.px(cx + 5, my + 3, shade(accent, 0.8))
    if po["puff"]:
        cv.px(cx - rx - 1, top + 1, "#ffffff"); cv.px(cx - rx - 2, top + 2, "#e8e8f0")
        cv.px(cx - rx - 1, top + 3, "#ffffff")
    if po["blanket"]:
        cv.rect(cx - rx + 1, cy + 1, cx + rx - 1, cy + ry - 1, mix(accent, "#ffffff", 0.35))
        cv.rect(cx - rx + 1, cy + 1, cx + rx - 1, cy + 2, accent)
    if po["tv"]:
        tvx, tvy = cx + rx - 1, cy - 5
        cv.rect(tvx, tvy, tvx + 5, tvy + 6, "#4a3b45")
        scr = "#bfe3ff" if frame % 2 else "#dff1ff"
        cv.rect(tvx + 1, tvy + 1, tvx + 4, tvy + 4, scr)
        cv.px(tvx + 2, tvy + 2, "#ffffff")
        cv.px(tvx + 1, tvy - 1, "#4a3b45"); cv.px(tvx + 4, tvy - 1, "#4a3b45")
    if po["game"]:
        gx, gy = cx - 4, cy + ry - 2
        cv.rect(gx, gy, gx + 8, gy + 2, "#4a3b45")
        cv.px(gx + 1, gy + 1, "#ffffff"); cv.px(gx + 2, gy + 1, "#ffffff")
        btn = "#ff8fab" if frame % 2 else "#ffd166"
        cv.px(gx + 6, gy + 1, btn); cv.px(gx + 7, gy + 1, btn)
    if po["room"]:
        cv.rect(cx - rx - 1, cy + ry - 3, cx + rx + 1, cy + ry, mix(accent, "#ffffff", 0.4))
        cv.rect(cx - rx - 1, cy + ry - 3, cx + rx + 1, cy + ry - 2, accent)
        cv.ellipse(cx - rx + 1, cy + ry - 4, 2.5, 1.6, "#ffffff")
    if po["dumpling"]:
        px, py = cx, cy + ry - 1
        cv.ellipse(px, py + 1, 5, 1.6, "#ffffff")               # 盘子
        for dx in (-3, 0, 3):                                    # 饺子
            cv.ellipse(px + dx, py - 1, 1.8, 1.3, "#fff8e7")
            cv.px(px + dx - 1, py - 2, "#e8dcc0"); cv.px(px + dx, py - 2, "#e8dcc0"); cv.px(px + dx + 1, py - 2, "#e8dcc0")
        if frame % 2:                                            # 热气
            cv.px(px - 1, py - 4, "#e8e8f0"); cv.px(px + 2, py - 5, "#e8e8f0")
    if po["tree"]:
        tx = cx + rx + 1
        cv.rect(tx, cy + 2, tx + 1, cy + 4, "#8b5a2b")           # 树干
        for i, w in enumerate((4, 3, 2)):                        # 三层树冠
            yy = cy + 1 - i * 3
            cv.rect(tx - w + 1, yy - 2, tx + w + 1, yy, "#3a9d5d")
        _star(cv, tx + 1, cy - 8, "#ffd166")                     # 树顶星
        cv.px(tx - 1, cy - 1, "#e63946"); cv.px(tx + 3, cy - 3, "#ffd166")
    if po["lantern"]:
        lx, ly = cx + rx * 0.6, cy - 2
        cv.rect(lx - 1, ly - 4, lx + 1, ly - 4, "#ffd166")
        cv.ellipse(lx, ly, 3, 3.5, "#e63946")
        cv.rect(lx - 2, ly - 3, lx + 2, ly - 3, "#ffd166"); cv.rect(lx - 2, ly + 3, lx + 2, ly + 3, "#ffd166")
        cv.px(lx, ly, "#ffd166"); cv.rect(lx, ly + 4, lx, ly + 6, "#ffd166")
    if po["mooncake"]:
        mx, my = cx + rx * 0.6, cy + ry * 0.4
        cv.ellipse(mx, my, 3, 2.6, "#e0a96d")
        cv.ellipse(mx, my, 2, 1.7, "#f0c088")
        cv.px(mx - 1, my, "#c8884a"); cv.px(mx + 1, my, "#c8884a"); cv.px(mx, my - 1, "#c8884a")

    if po["gift"]:
        gx, gy = cx, cy + ry - 2
        cv.rect(gx - 4, gy, gx + 4, gy + 4, "#e63946")
        cv.rect(gx - 4, gy, gx + 4, gy + 1, "#c1121f")
        cv.rect(gx - 1, gy, gx + 1, gy + 4, "#ffd166")
        cv.rect(gx - 4, gy + 2, gx + 4, gy + 2, "#ffd166")
        ly = gy - 3 - (frame % 2)
        cv.rect(gx - 5, ly, gx + 5, ly + 1, "#e63946")
        cv.px(gx - 1, ly - 1, "#ffd166"); cv.px(gx + 1, ly - 1, "#ffd166"); cv.px(gx, ly - 1, "#fff3c4")
        _star(cv, gx - 6, gy - 4, "#ffd166"); _star(cv, gx + 6, gy - 5, "#fff3c4")
    if po["balloon"]:
        bx, by = cx + rx - 2, top - 6 - (frame % 2)
        cv.ellipse(bx, by, 3, 3.5, "#ff8fab")
        cv.px(bx - 1, by - 1, "#ffffff")
        cv.px(bx, by + 3, "#ff8fab")
        for i in range(1, 5):
            cv.px(bx + (i % 2), by + 3 + i, "#9aa0c0")
    if po["book"]:
        bx, by = cx, cy + ry - 3
        cv.rect(bx - 5, by, bx + 5, by + 3, "#7fb5ff")
        cv.rect(bx - 4, by + 1, bx - 1, by + 2, "#ffffff")
        cv.rect(bx + 1, by + 1, bx + 4, by + 2, "#ffffff")
        cv.px(bx, by, "#4a3b45"); cv.px(bx, by + 1, "#4a3b45"); cv.px(bx, by + 2, "#4a3b45")
        cv.px(bx - 3, by + 1, "#9aa0c0"); cv.px(bx + 2, by + 1, "#9aa0c0")
    if po["cake"]:
        kx, ky = cx, cy + ry - 2
        cv.rect(kx - 4, ky, kx + 4, ky + 3, "#ff8fab")
        cv.rect(kx - 4, ky, kx + 4, ky + 1, "#fff3c4")
        cv.rect(kx - 1, ky - 3, kx + 1, ky, "#7fb5ff")
        flame = "#ffd166" if frame % 2 else "#ff9e6d"
        cv.ellipse(kx, ky - 4, 1, 1.5, flame); cv.px(kx, ky - 5, "#fff3c4")
    if po["snowman"]:
        sx, sy = cx + rx + 2, cy + 2
        cv.ellipse(sx, sy + 2, 3, 3, "#ffffff")
        cv.ellipse(sx, sy - 2, 2, 2, "#ffffff")
        cv.px(sx - 1, sy - 2, "#3a2e39"); cv.px(sx + 1, sy - 2, "#3a2e39")
        cv.px(sx, sy - 1, "#ff9e6d")
        cv.rect(sx - 2, sy - 4, sx + 2, sy - 4, "#4a3b45")
        cv.rect(sx - 1, sy - 6, sx + 1, sy - 4, "#4a3b45")
        cv.px(sx - 3, sy + 1, "#8b5a2b"); cv.px(sx + 3, sy + 1, "#8b5a2b")
    if po["cookie"]:
        kx, ky = cx + rx * 0.5, cy + ry * 0.3
        cv.ellipse(kx, ky, 3, 2.6, "#e0a96d")
        for dx, dy in ((-1, -1), (1, 0), (0, 1), (-1, 1)):
            cv.px(kx + dx, ky + dy, "#8b5a2b")
        if frame % 2:
            cv.px(kx + 3, ky + 2, "#e0a96d"); cv.px(kx + 4, ky + 3, "#c8884a")

    if po["firecracker"]:
        fx, fy = cx - rx - 2, top
        cv.rect(fx, fy - 2, fx, fy + 8, "#ffd166")
        for i in range(4):
            yy = fy + i * 2
            cv.rect(fx - 1, yy, fx + 1, yy + 1, "#e63946"); cv.px(fx, yy, "#ffd166")
        if frame % 2:
            _star(cv, fx, fy + 9, "#ffd166"); cv.px(fx - 2, fy + 8, "#ff9e6d")
    if po["redpacket"]:
        ex, ey2 = cx + rx * 0.5, cy + ry * 0.4
        cv.rect(ex - 3, ey2 - 4, ex + 3, ey2 + 3, "#e63946")
        cv.rect(ex - 3, ey2 - 4, ex + 3, ey2 - 3, "#c1121f")
        cv.ellipse(ex, ey2 - 1, 1.5, 1.5, "#ffd166"); cv.px(ex, ey2 - 1, "#fff3c4")
    if po["couplet"]:
        for sgn in (-1, 1):
            sx = cx + sgn * (rx + 2)
            cv.rect(sx - 1, top, sx + 1, top + 10, "#e63946")
            cv.rect(sx - 1, top, sx + 1, top + 1, "#ffd166")
            cv.rect(sx - 1, top + 9, sx + 1, top + 10, "#ffd166")
            for yy in (top + 3, top + 5, top + 7):
                cv.px(sx, yy, "#ffd166")
    if po["zongzi"]:
        zx, zy = cx, cy + ry - 2
        for i, w in enumerate((4, 3, 2, 1)):
            cv.rect(zx - w, zy - i, zx + w, zy - i, "#6b8e5a" if i % 2 else "#5a7d4a")
        cv.px(zx, zy - 4, "#fff8e7"); cv.rect(zx - 2, zy - 1, zx + 2, zy - 1, "#ffd166")
    if po["dragonboat"]:
        bx, by = cx + rx + 1, cy + ry - 2
        cv.rect(bx - 4, by, bx + 4, by + 1, "#8b5a2b")
        cv.px(bx - 5, by - 1, "#8b5a2b"); cv.px(bx + 5, by - 1, "#8b5a2b")
        cv.rect(bx - 4, by - 1, bx - 3, by - 1, "#e63946"); cv.px(bx - 5, by - 2, "#ffd166")
        cv.rect(bx, by - 3, bx, by - 1, "#a0673a"); cv.rect(bx + 1, by - 3, bx + 3, by - 2, "#e63946")
        if frame % 2:
            cv.px(bx - 2, by + 2, "#bfe3ff"); cv.px(bx + 2, by + 2, "#bfe3ff")
    if po["flag"]:
        fx, fy = cx + rx - 1, top - 2
        cv.rect(fx, fy, fx, fy + 8, "#8b5a2b")
        cv.rect(fx + 1, fy, fx + 5, fy + 3, "#e63946")
        cv.px(fx + 5, fy + 1 + (frame % 2), "#e63946"); cv.px(fx + 2, fy + 1, "#ffd166")
    if po["fireworks"]:
        for i, (fx, fy) in enumerate(((cx - 5, top - 3), (cx + 5, top - 5), (cx, top - 7))):
            if (frame + i) % 3:
                c = ("#ffd166", "#ff8fab", "#7fb5ff")[i]
                for dx, dy in ((0,-2),(0,2),(-2,0),(2,0),(-1,-1),(1,-1),(-1,1),(1,1)):
                    cv.px(fx + dx, fy + dy, c)
                cv.px(fx, fy, "#ffffff")
    if po["pumpkin"]:
        px2, py2 = cx + rx + 1, cy + ry - 3
        cv.ellipse(px2, py2, 3.5, 3, "#ff9e6d")
        cv.rect(px2, py2 - 4, px2, py2 - 3, "#6b8e5a")
        cv.px(px2 - 1, py2 - 1, "#3a2e39"); cv.px(px2 + 1, py2 - 1, "#3a2e39")
        for dx in (-1, 0, 1):
            cv.px(px2 + dx, py2 + 1, "#3a2e39")
        if frame % 2:
            cv.px(px2, py2, "#ffd166")
    if po["hearts"]:
        for i, (hx, hy) in enumerate(((cx-rx-2, top+2), (cx+rx+2, top), (cx, top-4), (cx-rx-3, cy-2))):
            yy = hy - (frame % 2); c = "#ff8fab" if i % 2 else "#e63946"
            cv.px(hx - 1, yy, c); cv.px(hx + 1, yy, c)
            cv.rect(hx - 1, yy + 1, hx + 1, yy + 1, c); cv.px(hx, yy + 2, c)
    if po["music"]:
        for i, (nx, ny) in enumerate(((cx+rx+1, top+1), (cx+rx+3, top-2), (cx-rx-2, top+3))):
            yy = ny - (frame % 2); c = "#7fb5ff" if i % 2 else "#b28fff"
            cv.ellipse(nx, yy + 2, 1.2, 1, c)
            cv.rect(nx + 1, yy - 2, nx + 1, yy + 2, c); cv.px(nx + 2, yy - 2, c)
    if po["think"]:
        bx, by = cx + rx - 1, top - 4
        cv.ellipse(bx, by, 3.5, 2.5, "#ffffff")
        cv.px(bx - 2, by + 3, "#ffffff"); cv.px(bx - 3, by + 4, "#ffffff")
        cv.px(bx - 1, by - 1, "#9aa0c0"); cv.px(bx, by - 1, "#9aa0c0"); cv.px(bx + 1, by - 1, "#9aa0c0")
        cv.px(bx, by, "#9aa0c0"); cv.px(bx, by + 1, "#9aa0c0")
    if po["hug"]:
        for sgn in (-1, 1):
            ax = cx + sgn * (rx - 1)
            cv.ellipse(ax, cy - 2, 2.5, 3, outline); cv.ellipse(ax, cy - 2, 1.8, 2.3, base)
        cv.px(cx - 1, cy - ry - 2, "#ff8fab"); cv.px(cx + 1, cy - ry - 2, "#ff8fab")
        cv.rect(cx - 1, cy - ry - 1, cx + 1, cy - ry - 1, "#ff8fab"); cv.px(cx, cy - ry, "#ff8fab")

    if po["explore"]:
        cv.rect(cx - rx - 1, cy - 2, cx - rx + 2, cy + 4, "#c86b4a")   # 小背包
        cv.rect(cx - rx - 1, cy - 2, cx - rx + 2, cy - 1, "#a0522d")
        cv.px(cx - rx, cy + 1, "#ffd166")
        mx, my = cx + rx * 0.4, cy + ry * 0.4                        # 藏宝图
        cv.rect(mx - 3, my - 2, mx + 3, my + 2, "#fff3c4")
        cv.px(mx - 1, my - 1, "#e63946"); cv.px(mx + 1, my, "#7fb5ff")
        cv.rect(mx - 2, my + 1, mx + 2, my + 1, "#9aa0c0")
        cv.px(mx + 2, my - 1, "#3a9d5d")

    # ---- accessory ----
    if accessory == "scarf":
        sc = "#ff6b6b"
        for x in range(int(cx - rx), int(cx + rx) + 1):
            for yy in (cy + 4, cy + 5):
                if cv.inside_body(x, yy, cx, cy, rx, ry):
                    cv.px(x, yy, sc if yy == cy + 4 else shade(sc, 0.85))
        cv.rect(cx + 4, cy + 6, cx + 5, cy + 8, sc)
    elif accessory == "bow":
        bx, by = cx - 6 * s, top
        for dx in (-2, -1, 1, 2):
            cv.rect(bx + dx, by - 1, bx + dx, by + 1, "#ff8fab")
        cv.px(bx, by, "#e05780")
    elif accessory == "hat":
        cv.ellipse(cx, top - 1, 6, 3, "#5f9ea0")
        cv.rect(cx - 7, top + 1, cx + 7, top + 1, "#4a7c7e")
        cv.ellipse(cx, top - 4, 1.4, 1.4, "#ffffff")
    elif accessory == "glasses":
        for ex in (cx - eye_dx, cx + eye_dx):
            cv.ring(ex, eye_y, 2.6, 2.4, "#5a4a42")
        cv.rect(cx - 1, eye_y, cx + 1, eye_y, "#5a4a42")
    elif accessory == "crown":
        for i, dx in enumerate((-3, -1.5, 0, 1.5, 3)):
            cv.rect(cx + dx, top - 3, cx + dx, top, "#ffd166")
            if i % 2 == 0:
                cv.px(cx + dx, top - 4, "#ff8fab")
        cv.rect(cx - 3, top, cx + 3, top, "#ffb347")

    if view == "back":
        wf = -1 if frame else 0
        if "wings_angel" in feats:
            for wx in (cx - rx * 0.55, cx + rx * 0.55):
                cv.ellipse(wx, cy - 3 + wf, 4.2, 6.0, "#d8d8e8")
                cv.ellipse(wx, cy - 3 + wf, 3.3, 5.0, "#ffffff")
                cv.px(wx, cy - 6 + wf, "#e8e8f5")
        elif "wings_small" in feats:
            for wx in (cx - rx * 0.6, cx + rx * 0.6):
                cv.ellipse(wx, cy - 2 + wf, 3.2, 2.8, "#d8d8e8")
                cv.ellipse(wx, cy - 2 + wf, 2.4, 2.1, "#ffffff")
        # 背部中线
        for yy in range(int(top + 2), int(cy + ry - 2)):
            cv.px(cx, yy, shade(base, 0.88))
    draw_outfit(cv, cx, cy, rx, ry, top, s, base, accent, dark, outfit, frame)
    return cv.g

def rgba_bytes(grid: Grid) -> bytes:
    out = bytearray()
    for row in grid:
        for c in row:
            if c is None:
                out += b"\x00\x00\x00\x00"
            else:
                r, g, b = _rgb(c)
                out += bytes((r, g, b, 255))
    return bytes(out)

def render_closeup(g: dict, part: str = "face", frame: int = 0) -> Grid:
    """像素风特写大图（64×64）：局部放大 + 细节。part=face/wings/eyes。"""
    cv = Canvas(64, 64)
    base = g["base"]; accent = g["accent"]; dark = "#3a2e39"
    outline = shade(base, 0.55); belly = mix(base, "#ffffff", 0.55)
    feats = set(g.get("features", []))
    cv.rect(0, 0, 64, 64, mix(base, "#ffffff", 0.82))      # 柔和背景
    if part == "wings":
        # 身体局部
        cv.ellipse(32, 50, 16, 14, outline); cv.ellipse(32, 50, 15, 13, base)
        for sgn in (-1, 1):
            wx = 32 + sgn * 20
            for i, (rw, rh, col) in enumerate(((13, 20, "#d8d8e8"), (11, 18, "#ffffff"), (8, 14, "#f5f5fa"))):
                cv.ellipse(wx + sgn * i * 2, 30 - i * 2, rw, rh, col)
            for fy in range(14, 46, 4):                    # 羽毛纹理
                cv.px(wx + sgn * 4, fy, "#e0e0ec"); cv.px(wx + sgn * 8, fy + 2, "#e0e0ec")
            _star(cv, wx + sgn * 10, 16, "#ffd166")
        if "wings_angel" in feats:
            cv.px(20, 12, "#ffffff"); cv.px(44, 12, "#ffffff")
        return cv.g
    # face / eyes 特写
    cv.ellipse(32, 36, 26, 24, outline)
    cv.ellipse(32, 36, 25, 23, base)
    cv.ellipse(32, 46, 16, 12, belly)
    # 耳朵
    ear = g.get("ear", "round")
    if ear == "bunny":
        for ex in (20, 44):
            cv.ellipse(ex, 10, 5, 12, outline); cv.ellipse(ex, 10, 4, 11, base)
            cv.ellipse(ex, 11, 2, 8, mix(accent, "#ffffff", 0.3))
    elif ear == "point":
        for ex in (18, 46):
            for i in range(10):
                w = i * 0.6
                cv.rect(ex - w, 4 + i, ex + w, 4 + i, base)
    elif ear == "round":
        for ex in (16, 48):
            cv.ellipse(ex, 16, 7, 7, outline); cv.ellipse(ex, 16, 6, 6, base)
            cv.ellipse(ex, 16, 3, 3, accent)
    elif ear == "droop":
        for ex in (8, 56):
            cv.ellipse(ex, 34, 6, 12, outline); cv.ellipse(ex, 34, 5, 11, shade(base, 0.9))
    # 大眼睛（细节）
    eye_y = 32 if part != "eyes" else 34
    for ex in (22, 42):
        cv.ellipse(ex, eye_y, 6, 7, "#ffffff")             # 眼白
        cv.ellipse(ex, eye_y + 1, 4.5, 5.5, dark)          # 瞳
        cv.ellipse(ex, eye_y + 2, 3, 3.5, mix(accent, dark, 0.5))
        cv.px(ex - 2, eye_y - 2, "#ffffff"); cv.px(ex - 1, eye_y - 2, "#ffffff")  # 高光
        cv.px(ex + 2, eye_y + 2, "#ffffff")
        cv.px(ex - 3, eye_y - 4, dark); cv.px(ex + 3, eye_y - 4, dark)            # 睫毛
        if "sparkle_eyes" in feats:
            _star(cv, ex + 1, eye_y - 1, "#ffffff")
    # 腮红（渐变）
    for chx in (12, 52):
        cv.ellipse(chx, 42, 5, 3.5, mix("#ff9eb5", base, 0.3))
        cv.ellipse(chx, 42, 3, 2, "#ff9eb5")
        cv.px(chx - 2, 41, "#ffffff")
    # 嘴
    my = 46
    for dx, dy in ((-3, -1), (-2, 0), (-1, -1), (0, 0), (1, -1), (2, 0), (3, -1)):
        cv.px(32 + dx, my + dy, dark)
    if "star_mark" in feats:
        _star(cv, 32, 18, "#ffd166")
    if "blush_glow" in feats:
        cv.px(10, 40, "#ffffff"); cv.px(54, 40, "#ffffff")
    # 细节点缀
    _star(cv, 8, 10, mix(accent, "#ffffff", 0.4))
    _star(cv, 56, 14, mix(accent, "#ffffff", 0.4))
    return cv.g

def save_png(grid, path, scale=1):
    """纯 Python 写 PNG（最近邻缩放），无 PIL 依赖。"""
    import zlib, struct
    h = len(grid); w = len(grid[0])
    W, H = w * scale, h * scale
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        gy = y // scale
        row = grid[gy]
        for x in range(W):
            c = row[x // scale]
            if c is None:
                raw += b"\x00\x00\x00\x00"
            else:
                r, g, b = _rgb(c)
                raw += bytes((r, g, b, 255))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
