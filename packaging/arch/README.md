# 像素朋友 Arch Linux 包

```bash
cd packaging/arch
makepkg -si        # 安装依赖并构建安装（需 KDE Wayland 获得完整体验）
pf-desktop         # 或应用菜单"像素朋友"
```

- 依赖系统 `python-pyside6` + `layershellqt`，打包时编译 `libpethelper.so`（与系统 Qt ABI 匹配）。
- 非 KDE Wayland / X11 自动回退普通置顶窗（`compositor.detect()`）。
- AUR 发布：把本目录 PKGBUILD + .desktop + png 推到 AUR 仓库即可（需 AUR 账号 SSH key）。
