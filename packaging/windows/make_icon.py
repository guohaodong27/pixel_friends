# -*- coding: utf-8 -*-
"""从仓库 logo 程序化渲染生成多尺寸 .ico（不依赖用户数据）。"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))
from console_pet.logo import render_logo
from console_pet.sprites import rgba_bytes
from PIL import Image
sizes = [16, 24, 32, 48, 64, 128, 256]
imgs = [Image.frombytes("RGBA", (n, n), rgba_bytes(render_logo(n))) for n in sizes]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pixel_friends.ico")
imgs[-1].save(out, format="ICO", sizes=[(s, s) for s in sizes], append_images=imgs[:-1])
print("ico written:", out, os.path.getsize(out), "bytes")
