"""体素 3D（我的世界风格）：把 2D 像素基因挤出成 voxel，软件渲染可旋转预览。

日常仍用 2D；此为特殊 3D 预览。纯 Python 投影 + QPainter 绘制立方体三面，无需 OpenGL。
"""
from __future__ import annotations
import math
from .sprites import _rgb, shade, mix

def build_voxels(grid, depth=6):
    """像素挤出成圆润立体：深度随距中心距离衰减（椭球体），非平面卡片。y 翻转向上。"""
    import math
    h = len(grid); w = len(grid[0])
    cx, cy = w / 2, h * 0.58
    maxr = math.hypot(w / 2, h / 2)
    solid = {}
    for y in range(h):
        for x in range(w):
            c = grid[y][x]
            if c:
                d = math.hypot(x - cx, (h - 1 - y) - cy) / maxr
                dz = max(1, int(round(depth * math.sqrt(max(0.0, 1 - d * d)))))
                z0 = -(dz // 2)
                for z in range(z0, z0 + dz):
                    solid[(x, h - 1 - y, z)] = c
    voxels = []
    for (x, y, z), c in solid.items():
        exposed = False
        for dx, dy, dz in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)):
            if (x+dx, y+dy, z+dz) not in solid:
                exposed = True
                break
        if exposed:
            voxels.append((x, y, z, c))
    return voxels, (w, h, depth), set(solid.keys())

# 立方体六面：法线 + 四角偏移
FACES = [
    ((0, 1, 0),  [(0,1,0),(1,1,0),(1,1,1),(0,1,1)], 1.25),   # top
    ((0, -1, 0), [(0,0,0),(1,0,0),(1,0,1),(0,0,1)], 0.5),    # bottom
    ((0, 0, 1),  [(0,0,1),(1,0,1),(1,1,1),(0,1,1)], 1.0),    # front
    ((0, 0, -1), [(0,0,0),(1,0,0),(1,1,0),(0,1,0)], 0.7),    # back
    ((1, 0, 0),  [(1,0,0),(1,0,1),(1,1,1),(1,1,0)], 0.82),   # right
    ((-1, 0, 0), [(0,0,0),(0,0,1),(0,1,1),(0,1,0)], 0.66),   # left
]

def _rot(x, y, z, cy, cx):
    x1 = x * cy - z * cx[1] if False else x * math.cos(cy) - z * math.sin(cy)
    z1 = x * math.sin(cy) + z * math.cos(cy)
    y2 = y * math.cos(cx) - z1 * math.sin(cx)
    z2 = y * math.sin(cx) + z1 * math.cos(cx)
    return x1, y2, z2

def render_voxels(voxels, dims, angle_y=0.6, angle_x=0.5, px=8, bg=None, solid=None):
    """软件渲染体素 → RGBA bytes (w,h)。painter 算法 + 面剔除。"""
    w, h, d = dims
    cx = (w - 1) / 2; cz = (d - 1) / 2; cyh = (h - 1) / 2
    cosY, sinY = math.cos(angle_y), math.sin(angle_y)
    cosX, sinX = math.cos(angle_x), math.sin(angle_x)
    def proj(x, y, z):
        x -= cx; y -= cyh; z -= cz
        x1 = x * cosY - z * sinY
        z1 = x * sinY + z * cosY
        y2 = y * cosX + z1 * sinX      # 正 angle_x = 从斜上方俯视
        z2 = -y * sinX + z1 * cosX
        return x1, y2, z2
    # 画布尺寸（投影范围估算）
    span = int((max(w, h) + d) * px * 1.5) + px * 2
    ox = oy = span / 2
    faces_draw = []
    for (x, y, z, c) in voxels:
        _, _, cz2 = proj(x + 0.5, y + 0.5, z + 0.5)
        for normal, corners, light in FACES:
            nx, ny, nz = normal
            # 旋转法线判断朝向（朝向观察者 nz2<0 可见）
            nx1 = nx * cosY - nz * sinY
            nz1 = nx * sinY + nz * cosY
            nz2 = -ny * sinX + nz1 * cosX
            if nz2 >= 0:
                continue
            pts = []
            for dx, dy, dz in corners:
                sx, sy, _ = proj(x + dx, y + dy, z + dz)
                pts.append((ox + sx * px, oy - sy * px))
            col = shade(c, light) if light <= 1 else mix(c, "#ffffff", (light - 1))
            if solid is not None:                       # 环境光遮蔽：邻接体素越多越暗
                nx, ny, nz = normal
                occ = 0
                for sx, sy, sz in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)):
                    if (sx,sy,sz)==(nx,ny,nz) or (sx,sy,sz)==(-nx,-ny,-nz):
                        continue
                    if (x+nx+sx, y+ny+sy, z+nz+sz) in solid:
                        occ += 1
                if occ:
                    col = shade(col, max(0.62, 1 - occ * 0.09))
            faces_draw.append((cz2, pts, col))
    faces_draw.sort(key=lambda t: t[0], reverse=True)   # 远→近
    # 输出网格
    grid = [[bg] * span for _ in range(span)]
    def fill_poly(pts, col):
        ys = [p[1] for p in pts]; xs = [p[0] for p in pts]
        y0, y1 = max(0, int(min(ys))), min(span - 1, int(max(ys)))
        for yy in range(y0, y1 + 1):
            xints = []
            n = len(pts)
            for i in range(n):
                x_a, y_a = pts[i]; x_b, y_b = pts[(i + 1) % n]
                if (y_a <= yy < y_b) or (y_b <= yy < y_a):
                    xints.append(x_a + (yy - y_a) * (x_b - x_a) / (y_b - y_a))
            xints.sort()
            for k in range(0, len(xints) - 1, 2):
                xa, xb = int(xints[k]), int(xints[k + 1])
                for xx in range(max(0, xa), min(span - 1, xb) + 1):
                    grid[yy][xx] = col
    for _, pts, col in faces_draw:
        fill_poly(pts, col)
    return grid
