# 像素朋友 Windows 打包

## 产物
- `dist/PixelFriends/`：便携版（onedir），双击 `pf-desktop.exe` 即用
- `dist/PixelFriends-<版本>-Setup.exe`：安装器（per-user，无需管理员；可选桌面快捷方式/开机自启/加 PATH）

## 本地构建步骤
```powershell
python -m venv .venv ; .venv\Scripts\Activate.ps1
pip install -e ".[desktop]" pyinstaller pillow
python packaging\windows\make_icon.py          # 从 logo 程序化渲染生成 .ico
pyinstaller --noconfirm packaging\windows\pixel_friends.spec
# 安装器（需 Inno Setup 6：choco install innosetup）
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" packaging\windows\installer.iss
```

## 设计
- 三个 exe 共享一个 onedir：`pf.exe`(CLI) / `pf-desktop.exe`(桌面，无控制台) / `pf-chat.exe`(聊天)，
  入口按 exe 文件名分派（`entry.py`）。
- 冻结后子进程（守护/3D 预览）走 exe 隐藏子命令 `daemon-run` / `voxel`（`console_pet/__main__.py`）。
- 依赖仅 PySide6-Essentials（QtCore/Gui/Widgets/Test），安装器约 34MB。
- 卸载前 taskkill 宠物进程（单实例互斥体会挡删除），并显式清理 PATH 残留。
