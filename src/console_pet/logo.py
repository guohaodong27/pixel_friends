"""Console Pet 软件图标（像素爪印徽章）+ 终端欢迎页。"""
from __future__ import annotations
from .sprites import Canvas, shade, mix, _star

def render_logo(n: int = 32):
    """像素爪印徽章图标，n×n。"""
    cv = Canvas(n, n)
    s = n / 32.0
    def E(x, y, rx, ry, c):
        cv.ellipse(x * s, y * s, rx * s, ry * s, c)
    # 圆角徽章背景
    bg = "#ff8fab"; border = "#e05780"
    cv.rect(2 * s, 4 * s, 30 * s, 28 * s, border)
    cv.rect(4 * s, 2 * s, 28 * s, 30 * s, border)
    cv.rect(3 * s, 3 * s, 29 * s, 29 * s, bg)
    cv.rect(2 * s, 5 * s, 30 * s, 27 * s, bg)
    cv.rect(5 * s, 2 * s, 27 * s, 30 * s, bg)
    # 高光
    cv.rect(5 * s, 4 * s, 12 * s, 5 * s, mix(bg, "#ffffff", 0.4))
    # 爪印（白）
    pad = "#fff7fa"
    E(16, 21, 7, 6, pad)                       # 主掌垫
    E(16, 22, 5, 4, mix(bg, "#ffffff", 0.7))
    for tx, ty in ((8, 12), (13, 8), (19, 8), (24, 12)):   # 四趾
        E(tx, ty, 2.6, 3.2, pad)
    _star(cv, 25 * s, 6 * s, "#ffd166")        # 小星点缀
    return cv.g

def install_icons():
    """生成多尺寸 PNG 图标并安装到图标主题 + .desktop。"""
    import os
    from pathlib import Path
    from .sprites import save_png
    home = Path.home()
    grid = render_logo(32)
    for sz in [16, 32, 48, 64, 128, 256]:
        d = home / f".local/share/icons/hicolor/{sz}x{sz}/apps"
        d.mkdir(parents=True, exist_ok=True)
        save_png(grid, d / "console-pet.png", scale=max(1, sz // 32))
    appdir = home / ".local/share/console_pet"
    appdir.mkdir(parents=True, exist_ok=True)
    save_png(grid, appdir / "icon.png", scale=8)
    # .desktop 图标引用
    desk = home / ".local/share/applications/pet-desktop.desktop"
    if desk.exists():
        txt = desk.read_text(encoding="utf-8")
        if "Icon=" not in txt:
            txt += "Icon=console-pet\n"
            desk.write_text(txt, encoding="utf-8")
    os.system("gtk-update-icon-cache -f -t ~/.local/share/icons/hicolor 2>/dev/null")
    return str(appdir / "icon.png")
