"""从基因程序化构建真 3D 体素宠物（非 2D 挤出）：身体椭球/耳/眼/腮红/翅/尾/脚等独立 3D 部件。"""
from __future__ import annotations
import math
from .sprites import shade, mix

STAGE_SIZE = {"egg": 0.8, "baby": 0.78, "child": 0.9, "teen": 1.0, "adult": 1.08}

def build_pet_voxels(g, stage="adult", accessory="none", pose=None, t=0.0):
    pose = pose or {}
    s = STAGE_SIZE.get(stage, 1.0)
    pdx = int(round(pose.get("dx", 0))); pdy = -int(round(pose.get("dy", 0)))
    psy = float(pose.get("sy", 1.0))
    hide_face = pose.get("hide_face", False)
    base = g["base"]; accent = g["accent"]
    outline = shade(base, 0.55); belly = mix(base, "#ffffff", 0.55)
    dark = "#3a2e39"; feats = set(g.get("features", []))
    solid = {}
    C = 16  # 中心
    def ell(cx, cy, cz, rx, ry, rz, c):
        for x in range(int(cx-rx)-1, int(cx+rx)+2):
            for y in range(int(cy-ry)-1, int(cy+ry)+2):
                for z in range(int(cz-rz)-1, int(cz+rz)+2):
                    if ((x-cx)/rx)**2 + ((y-cy)/ry)**2 + ((z-cz)/rz)**2 <= 1.0:
                        solid[(x, y, z)] = c
    def box(x0,y0,z0,x1,y1,z1,c):
        for x in range(x0,x1+1):
            for y in range(y0,y1+1):
                for z in range(z0,z1+1):
                    solid[(x,y,z)] = c

    cx0 = C + pdx
    cy = C + pdy
    rx, ry, rz = 9*s, 8*s*psy, 7*s
    # 身体（椭球）+ 肚皮
    ell(cx0, cy, C, rx, ry, rz, base)
    ell(cx0, cy-ry*0.35, C+rz*0.55, rx*0.6, ry*0.5, rz*0.45, belly)
    # 耳朵（3D 竖起）
    ear = g.get("ear", "round"); top = cy + ry
    if ear == "bunny":
        for ex in (C-5*s, C+5*s):
            ell(ex, top+4*s, C, 2.2*s, 5*s, 2*s, base)
            ell(ex, top+4*s, C+1, 1.1*s, 3.6*s, 1*s, mix(accent,"#ffffff",0.3))
    elif ear == "point":
        for ex in (C-6*s, C+6*s):
            for i in range(int(5*s)):
                r = max(0.6, (5*s-i)*0.5)
                ell(ex, top+i, C, r, 1, r, base)
    elif ear == "round":
        for ex in (C-6*s, C+6*s):
            ell(ex, top+1, C, 3*s, 3*s, 2.5*s, base)
            ell(ex, top+1, C+1.5, 1.5*s, 1.5*s, 1*s, accent)
    elif ear == "droop":
        for ex in (C-rx+1, C+rx-1):
            ell(ex, cy+2, C, 2.5*s, 4.5*s, 2*s, shade(base,0.9))
    # 眼睛（前脸 +z，随动作表情）
    fz = C + rz
    ey = cy + 2
    estyle = pose.get("eyes") or g.get("eyes", "dot")
    if not hide_face:
        for ex in (cx0-4*s, cx0+4*s):
            if estyle in ("closed", "sleepy"):
                box(int(ex)-1, int(ey), int(fz)-1, int(ex)+1, int(ey), int(fz)-1, dark)
            elif estyle == "happy":
                solid[(int(ex)-1,int(ey),int(fz)-1)] = dark
                solid[(int(ex),int(ey)+1,int(fz)-1)] = dark
                solid[(int(ex)+1,int(ey),int(fz)-1)] = dark
            else:
                ell(ex, ey, fz-0.5, 1.6, 2, 1, dark)
                solid[(int(ex)-1, int(ey)+1, int(fz))] = "#ffffff"
                if estyle == "sparkle":
                    solid[(int(ex)+1, int(ey)-1, int(fz))] = "#ffffff"
        # 腮红
        for chx in (cx0-7*s, cx0+7*s):
            ell(chx, ey-3, fz-1, 1.8, 1.3, 1, mix("#ff9eb5", base, 0.25))
        # 嘴
        mstyle = pose.get("mouth") or g.get("mouth", "w")
        if mstyle == "o":
            ell(cx0, ey-4, fz-1, 1.2, 1.2, 1, dark)
        else:
            box(int(cx0)-1, int(ey)-4, int(fz)-1, int(cx0)+1, int(ey)-4, int(fz)-1, dark)
    # 挥手（举手臂）
    if pose.get("arm"):
        ell(cx0+rx-1, cy+4, C+2, 1.8, 2.6, 1.8, base)
    # 星星特效（闪烁：多颗相位错开，明暗/大小变化，时隐时现）
    if pose.get("stars"):
        star_pos = [(cx0-rx-3,cy+5,C+2),(cx0+rx+3,cy+6,C+1),(cx0-rx-1,cy+ry+2,C),
                    (cx0+rx+2,cy+ry+3,C+2),(cx0,cy+ry+5,C+3),(cx0-rx-4,cy+1,C+3),
                    (cx0+rx+4,cy+2,C+2),(cx0-rx-2,cy+ry+4,C+1)]
        for i,(sx,sy2,sz) in enumerate(star_pos):
            tw = 0.5 + 0.5*math.sin(t*5 + i*1.7)      # 闪烁相位
            if tw < 0.3:
                continue                               # 时隐
            col = mix("#ffd166", "#ffffff", tw*0.7)    # 明暗
            ix,iy,iz = int(sx),int(sy2),int(sz)
            solid[(ix,iy,iz)] = col
            if tw > 0.65:                              # 亮时展开十字星芒
                for dx,dy,dz in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0)):
                    solid[(ix+dx,iy+dy,iz+dz)] = mix(col,"#ffffff",0.3)
    # 脚
    for fx in (C-4*s, C+4*s):
        ell(fx, cy-ry+1, C+1, 2.5*s, 1.6*s, 2.5*s, shade(base,0.92))
    # 尾巴（向后 -z）
    tail = g.get("tail", "stub"); tz = C - rz
    tdx = int(round(pose.get("tail_dx", 0)))
    if tail == "fluff":
        ell(cx0+tdx, cy, tz-2, 3.5, 3.5, 3, mix(base,"#ffffff",0.35))
    elif tail == "curl":
        ell(cx0+2+tdx, cy+1, tz-1, 2.5, 2.5, 2, accent)
    elif tail == "stub":
        ell(cx0+tdx, cy-1, tz-1, 2, 2, 2, base)
    # 翅膀（向后伸展）
    if "wings_angel" in feats or "wings_small" in feats:
        big = "wings_angel" in feats
        for wx in (C-rx-1, C+rx+1):
            ell(wx, cy+2, C-rz*0.4, 2.5, (5 if big else 3), (4 if big else 2.5), "#ffffff")
            ell(wx, cy+2, C-rz*0.4, 1.8, (4 if big else 2.2), (3 if big else 1.8), "#f0f0fa")
    # 变异
    if "horn" in feats:
        for i in range(5):
            r = max(0.5, (5-i)*0.4)
            ell(C, top+2+i, C, r, 1, r, "#ffd166" if i%2 else "#ffb347")
    if "halo" in feats:
        for a in range(0, 360, 20):
            hx = C + 5*math.cos(math.radians(a)); hz = C + 5*math.sin(math.radians(a))
            solid[(int(hx), int(top)+6, int(hz))] = "#ffd166"
    if "antenna" in feats:
        box(C, int(top)+1, C, C, int(top)+5, C, shade(base,0.7))
        ell(C, top+6, C, 1.5, 1.5, 1.5, accent)
    if "star_mark" in feats:
        solid[(C, int(top)-1, int(fz))] = "#ffd166"
    if "back_stripes" in feats:
        for yy in (int(top)-2, int(top)-4):
            for xx in range(int(C)-3, int(C)+4):
                solid[(xx, yy, int(C)-int(rz)+1)] = shade(accent,0.85)
    # 装扮
    if accessory == "scarf":
        for a in range(0, 360, 15):
            sx = C + (rx*0.9)*math.cos(math.radians(a)); sz = C + (rz*0.9)*math.sin(math.radians(a))
            solid[(int(sx), int(cy-ry*0.3), int(sz))] = "#ff6b6b"
    elif accessory == "hat":
        ell(C, top+1, C, rx*0.7, 2.5, rz*0.7, "#5f9ea0")
        ell(C, top+3, C, 1.3, 1.3, 1.3, "#ffffff")
    elif accessory == "crown":
        for dx in (-3,0,3):
            box(C+dx, int(top)+1, C, C+dx, int(top)+3, C, "#ffd166")
    # 表面体素
    voxels = []
    for (x,y,z), c in solid.items():
        for dx,dy2,dz in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)):
            if (x+dx,y+dy2,z+dz) not in solid:
                voxels.append((x,y,z,c)); break
    xs=[v[0] for v in voxels]; ys=[v[1] for v in voxels]; zs=[v[2] for v in voxels]
    dims = (max(xs)-min(xs)+1, max(ys)-min(ys)+1, max(zs)-min(zs)+1)
    # 平移到正坐标
    ox,oy,oz = min(xs),min(ys),min(zs)
    voxels = [(x-ox,y-oy,z-oz,c) for (x,y,z,c) in voxels]
    solid = {(x-ox,y-oy,z-oz) for (x,y,z) in solid}
    return voxels, dims, solid
